"""Quyền chức năng (khai báo ở User.Meta.permissions). Khoa có mọi quyền; người khác có quyền qua Nhóm quyền.
Quản trị hệ thống (kể cả superuser) không có quyền chuyên môn nào: trang của họ ở /he-thong/ (require_system_admin)."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import User

CODES = dict(User._meta.permissions)  # mã → tên hiển thị


def _no_faculty_perms(user):
    # superuser có mọi quyền Django (has_perm) → chặn riêng để Quản trị hệ thống không lọt vào phần chuyên môn
    return user.is_system_admin or user.is_superuser


def can(user, code):
    if not user or not user.is_authenticated:
        return False
    if user.is_faculty_admin:
        return True
    return not _no_faculty_perms(user) and user.has_perm(f"accounts.{code}")


def user_codes(user):
    """Tập mã quyền của người dùng — dùng cho menu và template (biến `quyen`)."""
    if not user or not user.is_authenticated:
        return set()
    if user.is_faculty_admin:
        return set(CODES)
    if _no_faculty_perms(user):
        return set()
    return {c for p in user.get_all_permissions() if p.startswith("accounts.") and (c := p[9:]) in CODES}


def require(code):
    """@require("hoi_dong"): đăng nhập + có quyền, không thì 403."""

    def deco(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not can(request.user, code):
                raise PermissionDenied(f"Bạn chưa được cấp quyền: {CODES[code]}.")
            return view(request, *args, **kwargs)

        return wrapper

    return deco


def require_system_admin(view):
    """Trang /he-thong/: chỉ Quản trị hệ thống, vai khác 403."""

    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_system_admin:
            raise PermissionDenied("Chỉ tài khoản Quản trị hệ thống mở được trang này.")
        return view(request, *args, **kwargs)

    return wrapper


def context(request):
    """Context processor: {{ quyen }} = mã quyền của người đang đăng nhập."""
    return {"quyen": user_codes(getattr(request, "user", None))}
