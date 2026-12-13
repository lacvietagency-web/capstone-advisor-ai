"""Views phục vụ báo cáo thống kê dành cho Khoa (UC17, UC21).

Bao gồm:
- faculty_statistics: Xem tổng hợp số liệu đăng ký, phân bố đề tài/lĩnh vực, tải GV và so sánh thuật toán.
"""

import json
import textwrap
from urllib.parse import urlparse

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Max
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from accounts.perms import can
from allocate.models import Allocation
from catalog.models import AuditLog, Preference, RegistrationPeriod, Topic
from catalog.services import int_param
from reports.excel import xlsx_response
from thesis.services import thesis_stats

from .models import GopY, SusResponse
from .services import (
    compare_algorithms,
    get_field_distribution,
    get_lecturer_load,
    get_registration_stats,
    get_topic_nv1_distribution,
)
from .sus import SUS_QUESTIONS, SUS_SCALE, parse_answers, save_response


def _wrap_label(title, width=18, max_lines=3):
    """Nhãn trục biểu đồ: xuống dòng theo từ (Chart.js nhận mảng dòng); quá dài thì dòng cuối thêm "…"."""
    lines = textwrap.wrap(title, width) or [title]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(" ,.;") + "…"
    return lines


def _check_faculty_admin(user):
    """Kiểm tra quyền truy cập: chỉ tài khoản Khoa hoặc Superuser mới được xem báo cáo."""
    if not can(user, "thong_ke"):  # Khoa, hoặc người được cấp quyền Thống kê
        raise PermissionDenied("Chỉ tài khoản Khoa mới có quyền truy cập trang thống kê này.")


def _get_selected_period(request):
    """Lấy đợt đăng ký theo tham số GET hoặc mặc định đợt đang mở / mới nhất."""
    period_id = int_param(request.GET.get("period_id"))
    if period_id:
        return get_object_or_404(RegistrationPeriod, pk=period_id)

    period = (
        RegistrationPeriod.objects.filter(
            status__in=[
                RegistrationPeriod.Status.OPEN,
                RegistrationPeriod.Status.CLOSED,
                RegistrationPeriod.Status.OPTIMIZED,
            ]
        )
        .order_by("-start_at")
        .first()
    )
    return period or RegistrationPeriod.objects.order_by("-start_at").first()


def _prepare_chart_data(reg_stats, topic_nv1_list, field_list, comparison, lecturer_load):
    """Đóng gói dữ liệu biểu đồ dưới dạng dict cấu trúc để render qua Chart.js."""
    top_topics = topic_nv1_list[:8]
    active_fields = [f for f in field_list if f["count"] > 0][:8] or field_list[:6]
    top_lecs = lecturer_load[:10]

    return {
        "registration": {
            "labels": ["Đã đăng ký", "Chưa đăng ký"],
            "data": [reg_stats["registered_students"], reg_stats["unregistered_students"]],
        },
        "topics": {
            "labels": [_wrap_label(t["title"]) for t in top_topics],
            "full_titles": [t["title"] for t in top_topics],
            "counts": [t["nv1_count"] for t in top_topics],
            "capacities": [t["capacity"] for t in top_topics],
        },
        "fields": {
            "labels": [f["field_name"] for f in active_fields],
            "counts": [f["count"] for f in active_fields],
            "percentages": [f["percentage"] for f in active_fields],
        },
        "comparison": {
            "categories": ["Đạt NV1 (%)", "Đạt Top 3 (%)", "Được xếp (%)"],
            "ilp": [
                comparison["ilp"]["nv1_pct"],
                comparison["ilp"]["top3_pct"],
                comparison["ilp"]["assigned_pct"],
            ],
            "greedy": [
                comparison["greedy"]["nv1_pct"],
                comparison["greedy"]["top3_pct"],
                comparison["greedy"]["assigned_pct"],
            ],
            "unassigned_count": {
                "ilp": comparison["ilp"]["unassigned_count"],
                "greedy": comparison["greedy"]["unassigned_count"],
            },
            "unassigned_rate": {
                "ilp": comparison["ilp"]["unassigned_rate"],
                "greedy": comparison["greedy"]["unassigned_rate"],
            },
        },
        "lecturers": {
            "labels": [l["name"] for l in top_lecs],
            "assigned": [l["assigned_count"] for l in top_lecs],
            "capacity": [l["capacity"] for l in top_lecs],
            "load_rate": [l["load_rate"] for l in top_lecs],
        },
    }


def _cached_comparison(period):
    """compare_algorithms chạy cả ILP lẫn Greedy (~2 s ở 1.000 SV) — trước đây chạy lại mỗi lần mở trang, nhiều người
    cùng mở là dồn hàng (đo tải 20/10: trung bình 26 s). Lưu tạm theo dấu dữ liệu: mọi thao tác làm đổi kết quả
    (nộp/duyệt NV, sửa đề tài, phân công) đều ghi AuditLog hoặc đổi số NV, nên khoá tự đổi khi dữ liệu đổi."""
    if period is None:
        return compare_algorithms(period)
    prefs = Preference.objects.filter(period=period).aggregate(n=Count("id"), m=Max("id"))
    key = f"cmp:{period.pk}:{AuditLog.objects.aggregate(m=Max('id'))['m']}:{prefs['n']}:{prefs['m']}"
    return cache.get_or_set(key, lambda: compare_algorithms(period), 600)


@login_required
def faculty_statistics(request):
    """Màn hình báo cáo thống kê dành riêng cho Giáo vụ Khoa (UC17, UC21)."""
    _check_faculty_admin(request.user)

    periods = list(RegistrationPeriod.objects.order_by("-start_at"))
    period = _get_selected_period(request)

    reg_stats = get_registration_stats(period)
    topic_nv1_list = get_topic_nv1_distribution(period, limit=10)
    field_list = get_field_distribution(period)
    comparison = _cached_comparison(period)

    has_saved_allocations = (
        period is not None and Allocation.objects.filter(period=period, topic__isnull=False).exists()
    )
    if has_saved_allocations:
        lecturer_load = get_lecturer_load(period, assign=None)
        load_source = "Thực tế (từ kết quả phân công đã lưu)"
    else:
        lecturer_load = get_lecturer_load(period, assign=comparison["assign_ilp"])
        load_source = "Mô phỏng (thuật toán ILP)"

    thesis = thesis_stats(period)
    if request.GET.get("xuat") == "xlsx":
        return _statistics_xlsx(period, reg_stats, topic_nv1_list, field_list, lecturer_load, comparison, thesis)
    chart_data = _prepare_chart_data(reg_stats, topic_nv1_list, field_list, comparison, lecturer_load)

    context = {
        "periods": periods,
        "period": period,
        "reg_stats": reg_stats,
        "topic_nv1_list": topic_nv1_list,
        "n_topics": Topic.objects.count(),  # như Bảng điều khiển; trước đây đếm danh sách top 10 nên tối đa 10
        "field_list": field_list,
        "lecturer_load": lecturer_load,
        "load_source": load_source,
        "comparison": comparison,
        "chart_data": chart_data,
        "thesis": thesis,
    }
    return render(request, "reports/statistics.html", context)


def _statistics_xlsx(period, reg, nv1, fields, load, cmp, thesis=None):
    """Báo cáo thống kê dạng Excel: tổng quan, đề tài hot, lĩnh vực, tải GV, so sánh ILP – Greedy."""
    name = period.name if period else "Chưa có đợt"
    metric_rows = [
        ("Tỉ lệ SV được xếp (%)", "assigned_pct"),
        ("Đạt NV1 (%)", "nv1_pct"),
        ("Đạt NV1–NV3 (%)", "top3_pct"),
        ("Số SV chưa xếp", "unassigned_count"),
        ("Điểm phù hợp trung bình", "avg_match"),
        ("Vi phạm chỉ tiêu GV", "quota_violations"),
        ("Thời gian chạy (giây)", "elapsed_time"),
    ]
    return xlsx_response(
        "thong-ke.xlsx",
        [
            (
                "Tổng quan",
                ["Chỉ số", "Giá trị"],
                [
                    ["Đợt", name],
                    ["Tổng số sinh viên", reg["total_students"]],
                    ["Đã đăng ký nguyện vọng", reg["registered_students"]],
                    ["Chưa đăng ký", reg["unregistered_students"]],
                    ["Tỉ lệ đã đăng ký (%)", reg["registered_rate"]],
                    ["Tổng số đề tài", Topic.objects.count()],
                ],
            ),
            (
                "Đề tài nhiều NV1",
                ["Đề tài", "Giảng viên", "Số NV1", "Sức chứa", "Tỉ lệ cạnh tranh", "% NV1"],
                [
                    [
                        t["title"],
                        t["lecturer_name"],
                        t["nv1_count"],
                        t["capacity"],
                        t["competition_rate"],
                        t["percentage"],
                    ]
                    for t in nv1
                ],
            ),
            ("Lĩnh vực", ["Lĩnh vực", "Số NV1", "%"], [[f["field_name"], f["count"], f["percentage"]] for f in fields]),
            (
                "Tải giảng viên",
                ["Giảng viên", "Bộ môn", "Số SV", "Chỉ tiêu", "Tỉ lệ tải (%)", "Tình trạng"],
                [
                    [x["name"], x["department"], x["assigned_count"], x["capacity"], x["load_rate"], x["status"]]
                    for x in load
                ],
            ),
            (
                "ILP và Greedy",
                ["Chỉ số", "ILP", "Greedy"],
                [[label, cmp["ilp"].get(k), cmp["greedy"].get(k)] for label, k in metric_rows],
            ),
            *_thesis_sheets(thesis),
        ],
    )


def _thesis_sheets(t):
    if not t:
        return []
    c = t["count"]
    return [
        (
            "Sau phân công",
            ["Chỉ số", "Giá trị"],
            [
                ["SV có đề tài chính thức", t["n"]],
                ["Chưa nộp bài", c["none"]],
                ["Chờ GVHD duyệt", c["PENDING"]],
                ["Yêu cầu sửa", c["REJECTED"]],
                ["Đã duyệt", c["APPROVED"]],
                ["Bảo lưu", t["deferred"]],
                ["Trùng nguyên văn trung bình (%)", t["avg_sim"]],
                ["Số bài trùng từ ngưỡng cảnh báo", t["high_sim"]],
                ["Điểm tổng kết trung bình", t["avg_score"]],
                *[[f"Xếp loại: {label}", n] for label, n in t["bands"]],
            ],
        ),
        (
            "GVHD duyệt bài",
            ["Giảng viên", "SV hướng dẫn", "Chưa nộp", "Chờ duyệt", "Yêu cầu sửa", "Đã duyệt"],
            [[r["name"], r["n"], r["none"], r["PENDING"], r["REJECTED"], r["APPROVED"]] for r in t["per_lecturer"]],
        ),
    ]


def trinh_bay(request):
    """Trang trình bày dự án cho GVHD (công khai, không cần đăng nhập): sơ đồ, ảnh màn hình, tiến độ, form góp ý."""
    return render(request, "trinh_bay.html")


GOP_Y_KEYS = ("danh_gia", "quyet_dinh", "gop_y")
GOP_Y_MAX_BYTES = 20_000
GOP_Y_PER_HOUR = 20


@csrf_exempt  # trang công khai không gắn phiên đăng nhập → chặn khác nguồn bằng Origin, giới hạn kích thước và tần suất
@require_POST
def gop_y(request):
    """Nhận góp ý từ trang /trinh-bay/ (JSON) và lưu GopY; bot thông báo đọc bảng này để báo chủ dự án."""
    origin = request.headers.get("Origin")
    if origin and urlparse(origin).netloc != request.get_host():
        return JsonResponse({"loi": "Nguồn gửi không hợp lệ."}, status=403)
    if len(request.body) > GOP_Y_MAX_BYTES:
        return JsonResponse({"loi": "Nội dung quá dài, thầy rút gọn giúp em."}, status=413)
    # sau proxy (Tailscale Funnel), IP thật là phần tử CUỐI do proxy thêm vào; phần đầu người gửi tự đặt được
    ip = (request.headers.get("X-Forwarded-For") or request.META.get("REMOTE_ADDR", "")).split(",")[-1].strip()
    key = f"gop-y-rate:{ip}"
    if cache.get(key, 0) >= GOP_Y_PER_HOUR:
        return JsonResponse({"loi": "Gửi quá nhiều lần, thầy thử lại sau ít phút."}, status=429)
    try:
        data = json.loads(request.body)
    except ValueError:
        return JsonResponse({"loi": "Dữ liệu không hợp lệ."}, status=400)
    if not isinstance(data, dict) or not any(data.get(k) for k in GOP_Y_KEYS):
        return JsonResponse({"loi": "Thầy chưa chọn hay ghi nội dung nào."}, status=400)
    cache.set(key, cache.get(key, 0) + 1, 3600)
    g = GopY.objects.create(ten=str(data.get("ten") or "")[:120], noi_dung={k: data.get(k) for k in GOP_Y_KEYS})
    return JsonResponse({"ok": True, "so": g.pk, "luc": timezone.localtime(g.created_at).strftime("%H:%M %d/%m/%Y")})


@login_required
def backups(request):
    """Khoa: xem / tải bản sao lưu, sao lưu ngay. Chỉ tài khoản Khoa (bản sao có mật khẩu đã băm của mọi người)."""
    from django.contrib import messages
    from django.http import FileResponse, Http404
    from django.shortcuts import redirect

    from . import sao_luu

    if not request.user.is_faculty_admin:
        raise PermissionDenied("Chỉ tài khoản Khoa xem được bản sao lưu.")
    files = sao_luu.list_backups()
    name = request.GET.get("tai")
    if name:
        if name not in {f["name"] for f in files}:  # chỉ tên có trong thư mục sao lưu, không nhận đường dẫn
            raise Http404
        AuditLog.objects.create(user=request.user, action="tai_sao_luu", entity="CSDL", entity_id=name)
        return FileResponse(open(sao_luu.backup_dir() / name, "rb"), as_attachment=True, filename=name)
    if request.method == "POST":
        made = [sao_luu.backup_db()] + ([sao_luu.backup_media()] if request.POST.get("tep") else [])
        sao_luu.prune()
        AuditLog.objects.create(
            user=request.user, action="sao_luu", entity="CSDL", entity_id="*", detail=[p.name for p in made]
        )
        messages.success(request, "Đã sao lưu: " + ", ".join(p.name for p in made))
        return redirect("backups")
    last_auto = AuditLog.objects.filter(action="sao_luu", user__isnull=True).order_by("-at").first()
    return render(request, "reports/backups.html", {"files": files, "keep": sao_luu.GIU, "last_auto": last_auto})


@login_required
def sus_survey(request):
    """Phiếu SUS 10 câu cho mọi tài khoản (SV, GV, Khoa). Mỗi người một phiếu, gửi lại thì ghi đè."""
    existing = SusResponse.objects.filter(user=request.user).first()
    answers = existing.answers if existing else []
    error = None
    if request.method == "POST":
        parsed = parse_answers(request.POST)
        if parsed is None:
            error = "Bạn trả lời giúp đủ 10 câu (mỗi câu chọn một số từ 1 đến 5)."
            answers = [request.POST.get(f"cau_{i}", "") for i in range(1, len(SUS_QUESTIONS) + 1)]
        else:
            save_response(request.user, parsed, (request.POST.get("gop_y") or "").strip())
            messages.success(request, "Đã ghi phiếu khảo sát. Cảm ơn bạn đã dành thời gian.")
            return redirect("sus_survey")
    rows = [
        {"no": i, "text": q, "value": str(answers[i - 1]) if i <= len(answers) else ""}
        for i, q in enumerate(SUS_QUESTIONS, start=1)
    ]
    context = {"rows": rows, "scale": SUS_SCALE, "existing": existing, "error": error}
    return render(request, "reports/sus.html", context)
