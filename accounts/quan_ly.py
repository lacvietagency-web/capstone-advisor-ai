"""Quản lý người dùng (thêm, sửa, khoá, đặt lại mật khẩu, xoá) và phân quyền theo Nhóm quyền."""

import json
import re
import secrets
from typing import NamedTuple

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from catalog.models import AuditLog, Lecturer, Major, Student
from config.atlas_forms import AtlasForm
from reports.excel import xlsx_response

from .models import User
from .perms import CODES, require, require_system_admin

# quyền chỉ Khoa giữ, không cấp qua nhóm (cấp được thì người nhận tự nâng quyền cho mình)
KHOA_ONLY = {"phan_quyen"}
ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"


def random_password(n=10):
    return "".join(secrets.choice(ALPHABET) for _ in range(n))


class Scope(NamedTuple):
    """Phạm vi một trang quản lý tài khoản: vai được xem / tạo / sửa và tên các đường dẫn."""

    roles: tuple
    list_url: str
    new_url: str
    edit_url: str
    title: str
    add_label: str
    xlsx: str
    faculty: bool  # trang của Khoa (có Nhóm quyền, Nhập Excel)


FACULTY_SCOPE = Scope(
    (User.Role.STUDENT, User.Role.LECTURER),
    "user_list",
    "user_new",
    "user_edit",
    "Người dùng",
    "Thêm người dùng",
    "nguoi-dung.xlsx",
    True,
)
SYSTEM_SCOPE = Scope(
    (User.Role.ADMIN, User.Role.SYSADMIN),
    "system_accounts",
    "system_account_new",
    "system_account_edit",
    "Tài khoản Khoa",
    "Thêm tài khoản",
    "tai-khoan-khoa.xlsx",
    False,
)


def _guard_target(scope, target):
    """Khoa (và người có quyền Người dùng) chỉ đụng tới Sinh viên, Giảng viên; tài khoản Khoa, Quản trị hệ thống do
    Quản trị hệ thống quản lý."""
    if target is None:
        return
    if target.role not in scope.roles or (target.is_superuser and User.Role.SYSADMIN not in scope.roles):
        raise PermissionDenied("Trang này không sửa được tài khoản Khoa hay Quản trị hệ thống.")


class UserForm(AtlasForm, forms.ModelForm):
    student_code = forms.CharField(label="Mã sinh viên", max_length=20, required=False)
    major = forms.ModelChoiceField(Major.objects.none(), label="Chuyên ngành", required=False)
    gpa = forms.DecimalField(label="GPA (thang 4)", min_value=0, max_value=4, decimal_places=2, required=False)
    department = forms.CharField(label="Bộ môn", max_length=120, required=False)
    academic_title = forms.CharField(label="Học hàm, học vị", max_length=60, required=False)
    max_students = forms.IntegerField(label="Chỉ tiêu hướng dẫn tối đa", min_value=0, max_value=50, required=False)
    password = forms.CharField(label="Mật khẩu (trống = tự tạo)", required=False, widget=forms.PasswordInput)
    groups = forms.ModelMultipleChoiceField(
        Group.objects.none(), label="Nhóm quyền", required=False, widget=forms.CheckboxSelectMultiple
    )
    own_perms = forms.ModelMultipleChoiceField(
        Permission.objects.none(), label="Quyền riêng (ngoài nhóm)", required=False, widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = User
        fields = ["role", "username", "last_name", "first_name", "email"]
        labels = {"last_name": "Họ và tên đệm", "first_name": "Tên", "username": "Tên đăng nhập"}

    def __init__(self, *args, editor, scope=FACULTY_SCOPE, **kwargs):
        super().__init__(*args, **kwargs)
        self.editor = editor
        self.scope = scope
        u = self.instance
        self.fields["major"].queryset = Major.objects.order_by("name")
        self.fields["groups"].queryset = Group.objects.order_by("name")
        self.fields["last_name"].required = self.fields["first_name"].required = True
        self.fields["own_perms"].queryset = _perm_objects().order_by("id")
        self.fields["own_perms"].label_from_instance = lambda p: CODES.get(p.codename, p.name)
        self.fields["role"].choices = [c for c in User.Role.choices if c[0] in scope.roles]
        if not (scope.faculty and editor.is_faculty_admin):  # chỉ Khoa cấp Nhóm quyền, không ai tự cấp quyền
            del self.fields["groups"]
            del self.fields["own_perms"]
        if u.pk:
            self.fields["role"].disabled = True  # đổi vai trò làm mồ côi hồ sơ SV/GV → không cho
            del self.fields["password"]
            if hasattr(u, "student"):
                st = u.student
                self.initial.update(student_code=st.student_code, major=st.major_id, gpa=st.gpa)
            if hasattr(u, "lecturer"):
                lec = u.lecturer
                self.initial.update(
                    department=lec.department, academic_title=lec.academic_title, max_students=lec.max_students
                )
            if "groups" in self.fields:
                self.initial["groups"] = list(u.groups.values_list("pk", flat=True))
                self.initial["own_perms"] = list(
                    u.user_permissions.filter(pk__in=_perm_objects()).values_list("pk", flat=True)
                )

    def clean(self):
        d = super().clean()
        role = d.get("role") or self.instance.role
        if role == User.Role.STUDENT:
            for f in ("student_code", "major", "gpa"):
                if d.get(f) in (None, ""):
                    self.add_error(f, "Bắt buộc với sinh viên.")
            code = d.get("student_code")
            other = Student.objects.filter(student_code=code).exclude(user=self.instance if self.instance.pk else None)
            if code and other.exists():
                self.add_error("student_code", "Mã sinh viên đã có.")
        return d

    @transaction.atomic
    def save(self, commit=True):
        u = super().save(commit=False)
        d = self.cleaned_data
        new_password = None
        if u.role in (User.Role.ADMIN, User.Role.SYSADMIN):  # chỉ Quản trị hệ thống vào trang Quản trị kỹ thuật
            u.is_staff = u.is_superuser = u.role == User.Role.SYSADMIN
        if not u.pk:
            new_password = d.get("password") or random_password()
            u.set_password(new_password)
        u.save()
        if u.role == User.Role.STUDENT:
            Student.objects.update_or_create(
                user=u, defaults={"student_code": d["student_code"], "major": d["major"], "gpa": d["gpa"]}
            )
        elif u.role == User.Role.LECTURER:
            Lecturer.objects.update_or_create(
                user=u,
                defaults={
                    "department": d.get("department") or "",
                    "academic_title": d.get("academic_title") or "",
                    "max_students": d.get("max_students") if d.get("max_students") is not None else 5,
                },
            )
        if "groups" in self.fields:
            u.groups.set(d.get("groups") or [])
            keep = u.user_permissions.exclude(pk__in=_perm_objects())  # quyền khác (nếu có) giữ nguyên
            u.user_permissions.set([*keep, *(d.get("own_perms") or [])])
        return u, new_password


@require("nguoi_dung")
def user_list(request):
    return _user_list(request, FACULTY_SCOPE)


@require_system_admin
def system_accounts(request):
    return _user_list(request, SYSTEM_SCOPE)


def _user_list(request, scope):
    qs = (
        User.objects.filter(role__in=scope.roles)
        .select_related("student", "lecturer")
        .prefetch_related("groups")
        .order_by("role", "username")
    )
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(email__icontains=q)
            | Q(student__student_code__icontains=q)
        )
    role = request.GET.get("vai-tro") or ""
    if role in scope.roles:
        qs = qs.filter(role=role)
    tt = request.GET.get("tt") or ""
    if tt == "khoa":
        qs = qs.filter(is_active=False)
    elif tt == "hoat-dong":
        qs = qs.filter(is_active=True)
    if request.GET.get("xuat") == "xlsx":
        return xlsx_response(
            scope.xlsx,
            [
                (
                    scope.title,
                    [
                        "Tên đăng nhập",
                        "Họ tên",
                        "Vai trò",
                        "Email",
                        "MSSV",
                        "Bộ môn",
                        "Nhóm quyền",
                        "Trạng thái",
                        "Đăng nhập gần nhất",
                    ],
                    [
                        [
                            u.username,
                            u.get_full_name(),
                            u.get_role_display(),
                            u.email,
                            getattr(getattr(u, "student", None), "student_code", ""),
                            getattr(getattr(u, "lecturer", None), "department", ""),
                            ", ".join(g.name for g in u.groups.all()),
                            "Đang hoạt động" if u.is_active else "Đã khoá",
                            u.last_login,
                        ]
                        for u in qs
                    ],
                )
            ],
        )
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    n_by_role = dict(User.objects.filter(role__in=scope.roles).values_list("role").annotate(n=Count("id")))
    roles = [(v, label) for v, label in User.Role.choices if v in scope.roles]
    counts = [(label, n_by_role.get(v, 0)) for v, label in roles]
    return render(
        request,
        "accounts/users.html",
        {
            "page_obj": page,
            "q": q,
            "role": role,
            "tt": tt,
            "roles": roles,
            "counts": counts,
            "querystring": params.urlencode(),
            "scope": scope,
        },
    )


@require("nguoi_dung")
def user_edit(request, pk=None):
    return _user_edit(request, pk, FACULTY_SCOPE)


@require_system_admin
def system_account_edit(request, pk=None):
    return _user_edit(request, pk, SYSTEM_SCOPE)


def _user_edit(request, pk, scope):
    target = get_object_or_404(User, pk=pk) if pk else None
    _guard_target(scope, target)
    if request.method == "POST" and target and request.POST.get("action"):
        return _user_action(request, target, scope)
    form = UserForm(request.POST or None, instance=target, editor=request.user, scope=scope)
    if request.method == "POST" and form.is_valid():
        u, pw = form.save()
        AuditLog.objects.create(
            user=request.user,
            action="update_user" if target else "create_user",
            entity="User",
            entity_id=u.pk,
            detail={"username": u.username, "role": u.role},
        )
        if pw:
            messages.success(request, f"Đã tạo tài khoản {u.username}. Mật khẩu ban đầu: {pw} (chỉ hiện một lần).")
        else:
            messages.success(request, f"Đã lưu tài khoản {u.username}.")
        return redirect(scope.edit_url, pk=u.pk)
    return render(request, "accounts/user_form.html", {"form": form, "target": target, "scope": scope})


def _has_data(u):
    if hasattr(u, "student"):
        st = u.student
        return st.preferences.exists() or st.allocation_set.exists()
    if hasattr(u, "lecturer"):
        return u.lecturer.topics.exists() or u.lecturer.council_roles.exists()
    return False


def _user_action(request, u, scope):
    action = request.POST["action"]
    back = redirect(scope.edit_url, pk=u.pk)
    if u == request.user and action in ("khoa", "xoa"):
        messages.error(request, "Không khoá hoặc xoá chính tài khoản đang đăng nhập.")
        return back
    if action in ("khoa", "mo-khoa"):
        u.is_active = action == "mo-khoa"
        u.save(update_fields=["is_active"])
        messages.success(request, f"Đã {'mở khoá' if u.is_active else 'khoá'} tài khoản {u.username}.")
    elif action == "dat-lai-mk":
        pw = random_password()
        u.set_password(pw)
        u.save(update_fields=["password"])
        messages.success(request, f"Mật khẩu mới của {u.username}: {pw} (chỉ hiện một lần, gửi riêng cho người dùng).")
    elif action == "xoa":
        if _has_data(u):
            messages.error(request, "Tài khoản đã có dữ liệu (nguyện vọng, phân công, đề tài, hội đồng) — hãy khoá.")
            return back
        AuditLog.objects.create(
            user=request.user, action="delete_user", entity="User", entity_id=u.pk, detail={"username": u.username}
        )
        u.delete()
        messages.success(request, f"Đã xoá tài khoản {u.username}.")
        return redirect(scope.list_url)
    else:
        return back
    AuditLog.objects.create(user=request.user, action=f"user_{action}", entity="User", entity_id=u.pk)
    return back


# ---------------------------------------------------------------- phân quyền
def _perm_objects():
    return Permission.objects.filter(content_type__app_label="accounts", codename__in=set(CODES) - KHOA_ONLY)


class GroupForm(AtlasForm, forms.ModelForm):
    perms = forms.ModelMultipleChoiceField(
        Permission.objects.none(), label="Quyền", required=False, widget=forms.CheckboxSelectMultiple
    )
    members = forms.ModelMultipleChoiceField(
        User.objects.none(),
        label="Thành viên (giảng viên, cán bộ)",
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = Group
        fields = ["name"]
        labels = {"name": "Tên nhóm quyền"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["perms"].queryset = _perm_objects().order_by("id")
        self.fields["perms"].label_from_instance = lambda p: CODES.get(p.codename, p.name)
        self.fields["members"].queryset = User.objects.filter(role=User.Role.LECTURER, is_superuser=False).order_by(
            "first_name"
        )
        self.fields["members"].label_from_instance = lambda u: f"{u.get_full_name() or u.username} ({u.username})"
        if self.instance.pk:
            self.initial["perms"] = list(self.instance.permissions.values_list("pk", flat=True))
            self.initial["members"] = list(self.instance.user_set.values_list("pk", flat=True))

    @transaction.atomic
    def save(self, commit=True):
        g = super().save()
        keep_other = g.permissions.exclude(pk__in=_perm_objects())  # quyền khác (nếu có) giữ nguyên
        g.permissions.set([*keep_other, *self.cleaned_data["perms"]])
        g.user_set.set(self.cleaned_data["members"])
        return g


def _khoa_only(request):
    if not (request.user.is_authenticated and request.user.is_faculty_admin):
        raise PermissionDenied("Chỉ tài khoản Khoa mới phân quyền được.")


MA_DOI_QUYEN = re.compile(r"^(nhom|nguoi):(\d+):([a-z_]+):([01])$")


def _fill(ma, ten, chi_tiet=""):
    """Giá trị data-at-fill cho nút mở hộp hỏi lại (atlas.js điền ô ẩn "ma" và hai dòng chữ)."""
    return json.dumps({"ma": ma, "ten": ten, "chi_tiet": chi_tiet}, ensure_ascii=False)


def _group_rows(groups, cols, group_codes):
    rows = []
    for g in groups:
        cells = []
        for code, label in cols:
            on = code in group_codes[g.pk]
            cell = {"label": label, "on": on, "locked": code in KHOA_ONLY}
            if not cell["locked"]:
                cell["fill"] = _fill(
                    f"nhom:{g.pk}:{code}:{0 if on else 1}",
                    f'{"Tắt" if on else "Bật"} quyền "{label}" cho nhóm "{g.name}"?',
                    f"Áp dụng ngay cho {len(g.user_set.all())} thành viên của nhóm.",
                )
            cells.append(cell)
        rows.append({"group": g, "cells": cells})
    return rows


def _person_rows(groups, cols, group_codes):
    """Người có quyền ngoài mặc định: ghi rõ quyền đến từ nhóm nào, quyền nào được cấp riêng."""
    people = (
        User.objects.filter(role__in=FACULTY_SCOPE.roles, is_superuser=False)
        .filter(
            Q(groups__permissions__content_type__app_label="accounts")
            | Q(user_permissions__content_type__app_label="accounts")
        )
        .distinct()
        .prefetch_related(
            "groups",
            Prefetch("user_permissions", queryset=Permission.objects.filter(content_type__app_label="accounts")),
        )
        .order_by("first_name", "last_name")
    )
    names = {g.pk: g.name for g in groups}
    rows = []
    for u in people:
        own = {p.codename for p in u.user_permissions.all()} & set(CODES)
        via = {}
        for g in u.groups.all():
            for code in group_codes.get(g.pk, ()):
                via.setdefault(code, []).append(names[g.pk])
        if not own and not via:
            continue
        name = u.get_full_name() or u.username
        cells = []
        for code, label in cols:
            on, via_names = code in own, ", ".join(via.get(code, []))
            cell = {"label": label, "on": on, "via": via_names, "locked": code in KHOA_ONLY}
            if not cell["locked"]:
                cell["fill"] = _fill(
                    f"nguoi:{u.pk}:{code}:{0 if on else 1}",
                    f'{"Tắt" if on else "Bật"} quyền riêng "{label}" cho {name}?',
                    f"Vẫn có quyền này qua nhóm {via_names}." if via_names and on else "",
                )
            cells.append(cell)
        rows.append({"user": u, "name": name, "cells": cells})
    return rows


def _matrix(groups):
    """Bảng phân quyền tổng: hàng theo vai trò (chỉ xem), theo nhóm, theo người có quyền ngoài mặc định."""
    cols = list(CODES.items())
    group_codes = {g.pk: {p.codename for p in g.permissions.all() if p.codename in CODES} for g in groups}
    roles = [  # quyền mặc định theo vai trò: chỉ Khoa có, SV và GV nhận thêm qua nhóm hoặc quyền riêng
        {"name": name, "cells": [{"label": label, "on": on} for _, label in cols]}
        for name, on in (("Sinh viên", False), ("Giảng viên", False), ("Khoa", True))
    ]
    group_rows = _group_rows(groups, cols, group_codes)
    people = _person_rows(groups, cols, group_codes)
    sections = [
        ("vai", "Theo vai trò", roles),
        ("nhom", "Theo nhóm quyền", group_rows),
        ("nguoi", "Theo người", people),
    ]
    return {"cols": cols, "sections": sections, "roles": roles, "groups": group_rows, "people": people}


def _toggle_perm(request):
    """Bật/tắt một quyền của nhóm hoặc quyền riêng của một người. Máy chủ kiểm lại mọi giá trị gửi lên."""
    m = MA_DOI_QUYEN.match(request.POST.get("ma") or "")
    if not m or m[3] not in CODES:
        messages.error(request, "Yêu cầu đổi quyền không hợp lệ.")
        return
    kind, pk, code, on = m[1], int(m[2]), m[3], m[4] == "1"
    if code in KHOA_ONLY:
        raise PermissionDenied("Quyền này chỉ tài khoản Khoa giữ.")
    perm = _perm_objects().get(codename=code)
    if kind == "nhom":
        target = get_object_or_404(Group, pk=pk)
        (target.permissions.add if on else target.permissions.remove)(perm)
        action, entity, who = "group_perm", "Group", f'nhóm "{target.name}"'
    else:
        target = get_object_or_404(User, pk=pk)
        if target.role not in FACULTY_SCOPE.roles or target.is_superuser:
            raise PermissionDenied("Chỉ cấp quyền riêng cho sinh viên hoặc giảng viên.")
        (target.user_permissions.add if on else target.user_permissions.remove)(perm)
        action, entity, who = "user_perm", "User", target.get_full_name() or target.username
    AuditLog.objects.create(
        user=request.user, action=action, entity=entity, entity_id=target.pk, detail={"quyen": code, "bat": on}
    )
    messages.success(request, f'Đã {"bật" if on else "tắt"} quyền "{CODES[code]}" cho {who}.')


@login_required
def group_list(request):
    _khoa_only(request)
    if request.method == "POST" and request.POST.get("action") == "doi-quyen":
        _toggle_perm(request)
        return redirect(f"{reverse('group_list')}#ma-tran")
    groups = list(Group.objects.prefetch_related("permissions", "user_set").order_by("name"))
    rows = [
        (g, [CODES.get(p.codename, p.name) for p in g.permissions.all() if p.codename in CODES], g.user_set.all())
        for g in groups
    ]
    return render(request, "accounts/groups.html", {"rows": rows, "codes": CODES, "matrix": _matrix(groups)})


@login_required
def group_edit(request, pk=None):
    _khoa_only(request)
    g = get_object_or_404(Group, pk=pk) if pk else None
    if request.method == "POST" and request.POST.get("action") == "xoa" and g:
        AuditLog.objects.create(
            user=request.user, action="delete_group", entity="Group", entity_id=g.pk, detail={"name": g.name}
        )
        g.delete()
        messages.success(request, f'Đã xoá nhóm quyền "{g.name}".')
        return redirect("group_list")
    form = GroupForm(request.POST or None, instance=g)
    if request.method == "POST" and form.is_valid():
        g2 = form.save()
        AuditLog.objects.create(
            user=request.user,
            action="update_group" if g else "create_group",
            entity="Group",
            entity_id=g2.pk,
            detail={
                "name": g2.name,
                "perms": sorted(p.codename for p in form.cleaned_data["perms"]),
                "members": len(form.cleaned_data["members"]),
            },
        )
        messages.success(request, f'Đã lưu nhóm quyền "{g2.name}".')
        return redirect("group_list")
    return render(request, "accounts/group_form.html", {"form": form, "group": g})
