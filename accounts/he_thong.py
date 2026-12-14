"""Trang của Quản trị hệ thống (/he-thong/): tổng quan, nhật ký hoạt động. Không có dữ liệu chuyên môn."""

from datetime import datetime, time, timedelta
from functools import cache

from django.apps import apps
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import render
from django.utils import timezone

from catalog.models import AuditLog
from reports import sao_luu
from reports.excel import xlsx_response

from .models import User
from .perms import require_system_admin

BACKUP_LATE = timedelta(hours=26)  # sao lưu tự động mỗi đêm; quá 26 giờ chưa có bản mới là có vấn đề

# mã việc trong AuditLog → chữ hiện cho người đọc; mã chưa có ở đây thì hiện nguyên mã
ACTIONS = {
    "accept_registration": "Đồng ý đơn đăng ký đề tài",
    "add_catalog": "Thêm danh mục",
    "add_reference": "Thêm tài liệu tham khảo",
    "approve_thesis": "Duyệt bài nộp",
    "auto_assign_council": "Tự xếp hội đồng",
    "canh_bao_som": "Gửi cảnh báo sớm",
    "create_council": "Tạo hội đồng",
    "create_group": "Tạo nhóm quyền",
    "create_user": "Tạo tài khoản",
    "defer_thesis": "Hoãn đồ án",
    "delete_catalog": "Xoá danh mục",
    "delete_council": "Xoá hội đồng",
    "delete_group": "Xoá nhóm quyền",
    "group_perm": "Đổi quyền của nhóm",
    "delete_period": "Xoá đợt đăng ký",
    "delete_reference": "Xoá tài liệu tham khảo",
    "delete_topic": "Xoá đề tài",
    "delete_user": "Xoá tài khoản",
    "duyet_gvhd": "Duyệt đơn xin GVHD",
    "grade": "Chấm điểm",
    "import_excel": "Nhập dữ liệu Excel",
    "lock_council": "Chốt điểm hội đồng",
    "manual_assign": "Xếp tay sinh viên",
    "nhac_moc": "Nhắc mốc tiến độ",
    "open_period": "Mở đợt đăng ký",
    "progress_report": "Nộp báo cáo tiến độ",
    "propose_topic": "Đề xuất đề tài",
    "publish_allocations": "Công bố phân công",
    "publish_council": "Gửi lịch hội đồng",
    "reject_registration": "Từ chối đơn đăng ký đề tài",
    "reject_thesis": "Trả lại bài nộp",
    "review_progress": "Nhận xét tiến độ",
    "run_allocation": "Chạy phân công",
    "save_milestone": "Lưu mốc tiến độ",
    "save_preferences_draft": "Lưu nháp nguyện vọng",
    "save_topic": "Lưu đề tài",
    "sao_luu": "Sao lưu",
    "submission_to_reference": "Đưa bài nộp vào tài liệu tham khảo",
    "submit_preferences": "Nộp nguyện vọng",
    "submit_thesis": "Nộp bài",
    "sua_menu": "Sửa menu",
    "tai_sao_luu": "Tải bản sao lưu",
    "undefer_thesis": "Bỏ hoãn đồ án",
    "update_catalog": "Sửa danh mục",
    "update_council": "Sửa hội đồng",
    "update_group": "Sửa nhóm quyền",
    "user_perm": "Đổi quyền riêng",
    "update_lecturer_profile": "Sửa hồ sơ giảng viên",
    "update_period": "Sửa đợt đăng ký",
    "update_profile": "Sửa hồ sơ năng lực",
    "update_reference": "Sửa tài liệu tham khảo",
    "update_user": "Sửa tài khoản",
    "user_dat-lai-mk": "Đặt lại mật khẩu",
    "user_khoa": "Khoá tài khoản",
    "user_mo-khoa": "Mở khoá tài khoản",
    "withdraw_preferences": "Rút nguyện vọng",
    "withdraw_proposal": "Rút đề xuất đề tài",
    "xin_gvhd": "Xin giảng viên hướng dẫn",
}


def action_label(code):
    return ACTIONS.get(code, code)


@cache
def _entity_names():
    """Tên model trong AuditLog.entity → tên tiếng Việt (verbose_name); tên không phải model thì giữ nguyên."""
    names = {m.__name__: str(m._meta.verbose_name) for m in apps.get_models()}
    names.update(User="Tài khoản", Catalog="Danh mục")
    return names


def entity_label(entity, entity_id):
    name = _entity_names().get(entity, entity)
    return f"{name} #{entity_id}" if entity_id not in ("", "*") else name


def _rows(logs):
    return [
        {
            "at": log.at,
            "who": (log.user.get_full_name() or log.user.username) if log.user else "Hệ thống",
            "action": action_label(log.action),
            "entity": entity_label(log.entity, log.entity_id),
        }
        for log in logs
    ]


def last_backup():
    files = sao_luu.list_backups()
    at = files[0]["at"] if files else None
    return {"at": at, "late": at is None or timezone.now() - at > BACKUP_LATE}


@require_system_admin
def overview(request):
    by_role = {
        r["role"]: r
        for r in User.objects.values("role").annotate(
            n=Count("id"),
            locked=Count("id", filter=Q(is_active=False)),
            never=Count("id", filter=Q(last_login__isnull=True)),
        )
    }
    roles = [
        {"label": label, **{k: by_role.get(v, {}).get(k, 0) for k in ("n", "locked", "never")}}
        for v, label in User.Role.choices
    ]
    totals = {k: sum(r[k] for r in roles) for k in ("n", "locked", "never")}
    logs = AuditLog.objects.select_related("user").order_by("-at")[:20]
    return render(
        request,
        "he_thong/overview.html",
        {"roles": roles, "totals": totals, "backup": last_backup(), "logs": _rows(logs)},
    )


def _day(value, end=False):
    try:
        d = datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None
    return timezone.make_aware(datetime.combine(d + timedelta(days=1) if end else d, time.min))


@require_system_admin
def audit_log(request):
    qs = AuditLog.objects.select_related("user").order_by("-at")
    f = {k: (request.GET.get(k) or "").strip() for k in ("nguoi", "viec", "tu", "den")}
    if f["nguoi"] == "he-thong":
        qs = qs.filter(user__isnull=True)
    elif f["nguoi"].isdigit():
        qs = qs.filter(user_id=int(f["nguoi"]))
    if f["viec"]:
        qs = qs.filter(action=f["viec"])
    start, end = _day(f["tu"]), _day(f["den"], end=True)
    if start:
        qs = qs.filter(at__gte=start)
    if end:
        qs = qs.filter(at__lt=end)
    if request.GET.get("xuat") == "xlsx":
        return xlsx_response(
            "nhat-ky.xlsx",
            [
                (
                    "Nhật ký",
                    ["Thời điểm", "Người làm", "Việc", "Đối tượng"],
                    [[r["at"], r["who"], r["action"], r["entity"]] for r in _rows(qs[:20000])],
                )
            ],
        )
    page = Paginator(qs, 50).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    people = User.objects.filter(pk__in=AuditLog.objects.values("user")).order_by("username")
    codes = AuditLog.objects.order_by("action").values_list("action", flat=True).distinct()
    return render(
        request,
        "he_thong/log.html",
        {
            "page_obj": page,
            "rows": _rows(page.object_list),
            "f": f,
            "people": people,
            "actions": [(c, action_label(c)) for c in codes],
            "querystring": params.urlencode(),
        },
    )
