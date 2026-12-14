"""Menu trái theo vai trò + quyền, Khoa tuỳ biến được (đổi tên, thứ tự, ẩn). Mỗi mục: khoá, tên url, tên mặc định,
biểu tượng, các trang làm sáng mục, "dành cho" (chữ cho trang tuỳ biến), điều kiện hiện."""

from typing import NamedTuple

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.functional import SimpleLazyObject

from catalog.models import AuditLog, RegistrationPeriod

from .models import MenuOverride
from .perms import CODES, user_codes
from .quan_ly import _khoa_only


class Item(NamedTuple):
    key: str
    url: str
    label: str
    icon: str
    names: str
    who: str
    cond: object


SV = ("Sinh viên", lambda u, q, p: u.is_student)
SV_GVHD = ("Sinh viên (đợt đăng ký GVHD trước)", lambda u, q, p: u.is_student and bool(p and p.advisor_first))
GV = ("Giảng viên", lambda u, q, p: u.is_lecturer)
GV_GVHD = ("Giảng viên (đợt đăng ký GVHD trước)", lambda u, q, p: u.is_lecturer and bool(p and p.advisor_first))
KHOA = ("Khoa", lambda u, q, p: u.is_faculty_admin)
ADMIN = ("Quản trị hệ thống", lambda u, q, p: u.is_system_admin)
ALL = ("Mọi người", lambda u, q, p: True)


def perm(code):
    return (f"Có quyền: {CODES[code]}", lambda u, q, p: code in q)


ITEMS = [
    Item("home", "home", "Tổng quan", "house", "home", *ALL),
    Item("student_profile", "student_profile", "Hồ sơ năng lực", "user-round", "student_profile", *SV),
    Item("topic_list", "topic_list", "Đề tài", "book-open", "topic_list topic_detail", *SV),
    Item("student_advisors", "student_advisors", "Đăng ký GVHD", "user-check", "student_advisors", *SV_GVHD),
    Item("student_preferences", "student_preferences", "Nguyện vọng", "bookmark", "student_preferences", *SV),
    Item("student_propose", "student_propose", "Đề xuất đề tài", "file-plus-2", "student_propose", *SV),
    Item("student_result", "student_allocation_result", "Kết quả", "file-check-2", "student_allocation_result", *SV),
    Item("student_progress", "student_progress", "Tiến độ đồ án", "list-checks", "student_progress", *SV),
    Item("student_thesis", "student_thesis", "Nộp bài, bảo vệ", "file-up", "student_thesis submission_detail", *SV),
    Item(
        "lecturer_topics",
        "lecturer_topics",
        "Đề tài của tôi",
        "book-open",
        "lecturer_topics lecturer_topic_new lecturer_topic_edit lecturer_registrations lecturer_topic_import",
        *GV,
    ),
    Item(
        "lecturer_advisor_requests",
        "lecturer_advisor_requests",
        "SV xin hướng dẫn",
        "user-check",
        "lecturer_advisor_requests",
        *GV_GVHD,
    ),
    Item(
        "lecturer_advisees",
        "lecturer_advisees",
        "Hướng dẫn đồ án",
        "file-check-2",
        "lecturer_advisees submission_detail thesis_overview",
        *GV,
    ),
    Item("my_councils", "my_councils", "Hội đồng của tôi", "clipboard-check", "my_councils council_grade", *GV),
    Item("lecturer_profile", "lecturer_profile", "Hồ sơ giảng viên", "user-round", "lecturer_profile", *GV),
    Item(
        "allocation",
        "allocation_dashboard",
        "Phân công",
        "route",
        "allocation_dashboard allocation_student_detail",
        *perm("phan_cong"),
    ),
    Item(
        "statistics",
        "faculty_statistics",
        "Thống kê",
        "chart-line",
        "faculty_statistics faculty_duplicates",
        *perm("thong_ke"),
    ),
    Item("faculty_progress", "faculty_progress", "Tiến độ đồ án", "list-checks", "faculty_progress", *perm("bai_nop")),
    Item("submissions", "faculty_submissions", "Bài nộp", "file-search", "faculty_submissions", *perm("bai_nop")),
    Item(
        "councils",
        "council_list",
        "Hội đồng bảo vệ",
        "users",
        "council_list council_new council_edit council_detail",
        *perm("hoi_dong"),
    ),
    Item(
        "import",
        "faculty_import",
        "Nhập Excel",
        "file-spreadsheet",
        "faculty_import faculty_period_new faculty_period_edit",
        *perm("nhap_lieu"),
    ),
    Item(
        "lecturers", "lecturer_profile", "Giảng viên", "users-round", "lecturer_profile lecturer_profile_detail", *KHOA
    ),
    Item("users", "user_list", "Người dùng", "user-check", "user_list user_new user_edit", *perm("nguoi_dung")),
    Item("groups", "group_list", "Phân quyền", "shield-check", "group_list group_new group_edit menu_manage", *KHOA),
    Item("catalog", "catalog_manage", "Danh mục", "tag", "catalog_manage", *perm("danh_muc")),
    Item(
        "references",
        "reference_list",
        "Tài liệu tham khảo",
        "archive",
        "reference_list reference_new reference_edit",
        *ALL,
    ),
]
LOCKED = {"home", "groups"}  # không cho ẩn: Tổng quan, và Phân quyền (đường vào chính trang tuỳ biến này)

# menu của Quản trị hệ thống: cố định, không nằm trong trang Tuỳ biến menu của Khoa
SYSTEM_ITEMS = [
    Item("sys_home", "system_overview", "Tổng quan hệ thống", "layout-dashboard", "system_overview", *ADMIN),
    Item(
        "sys_accounts",
        "system_accounts",
        "Tài khoản Khoa",
        "building-2",
        "system_accounts system_account_new system_account_edit",
        *ADMIN,
    ),
    Item("sys_log", "system_log", "Nhật ký hoạt động", "file-text", "system_log", *ADMIN),
    Item("backups", "backups", "Sao lưu", "database", "backups", *ADMIN),
    Item("admin", "/quan-tri/", "Quản trị kỹ thuật", "settings-2", "", *ADMIN),
]


def _default_order(i):
    return (i + 1) * 10


def _row(it, order, label=None):
    return {
        "label": label or it.label,
        "icon": it.icon,
        "href": it.url if it.url.startswith("/") else reverse(it.url),
        "names": "|" + "|".join(it.names.split()) + "|",
        "order": order,
    }


def build(user):
    if not user.is_authenticated:
        return []
    if user.is_system_admin:
        return [_row(it, _default_order(i)) for i, it in enumerate(SYSTEM_ITEMS)]
    q = user_codes(user)
    # mục "Đăng ký GVHD" theo đợt đang mở (đợt mới nhất có thể đã công bố)
    period = RegistrationPeriod.objects.filter(status=RegistrationPeriod.Status.OPEN).order_by("-start_at").first()
    over = {o.key: o for o in MenuOverride.objects.all()}
    rows = []
    for i, it in enumerate(ITEMS):
        o = over.get(it.key)
        if not it.cond(user, q, period) or (o and o.hidden and it.key not in LOCKED):
            continue
        rows.append(_row(it, o.order if o and o.order is not None else _default_order(i), o and o.label))
    return sorted(rows, key=lambda r: r["order"])


def context(request):
    """Context processor: {{ menu }} — tính một lần mỗi trang, chỉ khi template dùng tới."""
    return {"menu": SimpleLazyObject(lambda: build(request.user))}


@login_required
def menu_manage(request):
    _khoa_only(request)
    over = {o.key: o for o in MenuOverride.objects.all()}
    if request.method == "POST":
        if request.POST.get("action") == "mac_dinh":
            MenuOverride.objects.all().delete()
            messages.success(request, "Đã đưa menu về mặc định.")
            return redirect("menu_manage")
        for i, it in enumerate(ITEMS):
            label = request.POST.get(f"label-{it.key}", "").strip()[:60]
            label = "" if label == it.label else label
            try:
                order = int(request.POST.get(f"order-{it.key}", ""))
            except ValueError:
                order = None
            order = None if order == _default_order(i) else order
            hidden = f"an-{it.key}" in request.POST and it.key not in LOCKED
            if label or order is not None or hidden:
                MenuOverride.objects.update_or_create(
                    key=it.key, defaults={"label": label, "order": order, "hidden": hidden}
                )
            elif it.key in over:
                over[it.key].delete()
        AuditLog.objects.create(user=request.user, action="sua_menu", entity="MenuOverride", entity_id="*")
        messages.success(request, "Đã lưu menu. Mọi người thấy menu mới từ lần mở trang tiếp theo.")
        return redirect("menu_manage")
    rows = []
    for i, it in enumerate(ITEMS):
        o = over.get(it.key)
        rows.append(
            {
                "it": it,
                "label": (o and o.label) or it.label,
                "order": o.order if o and o.order is not None else _default_order(i),
                "hidden": bool(o and o.hidden),
                "locked": it.key in LOCKED,
                "changed": o is not None,
            }
        )
    return render(request, "accounts/menu.html", {"rows": rows})
