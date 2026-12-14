"""Tài liệu tham khảo (mọi người xem; Khoa/GV quản lý) và danh mục dùng chung (Khoa quản lý)."""

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from accounts.perms import can, require
from config.atlas_forms import AtlasForm
from reports.excel import xlsx_response

from .forms import ReferenceForm
from .models import AuditLog, Course, Field, Major, Reference, Skill


# ---------------------------------------------------------------- tài liệu tham khảo
def _qs_without_page(request):
    q = request.GET.copy()
    q.pop("page", None)
    return q.urlencode()


def _can_edit_ref(user, ref=None):
    """Khoa / quyền tai_lieu: mọi tài liệu. GV: thêm mới và sửa tài liệu mình thêm."""
    if can(user, "tai_lieu"):
        return True
    return user.is_lecturer and (ref is None or ref.created_by_id == user.pk)


@login_required
def reference_list(request):
    qs = Reference.objects.select_related("created_by").prefetch_related("fields")
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(authors__icontains=q) | Q(note__icontains=q))
    field = request.GET.get("linh-vuc") or ""
    if field.isdigit():
        qs = qs.filter(fields=int(field))
    kind = request.GET.get("loai") or ""
    if kind in Reference.Kind.values:
        qs = qs.filter(kind=kind)
    page = Paginator(qs.distinct(), 20).get_page(request.GET.get("page"))
    return render(
        request,
        "catalog/references.html",
        {
            "page_obj": page,
            "q": q,
            "field": field,
            "kind": kind,
            "fields": Field.objects.order_by("name"),
            "kinds": Reference.Kind.choices,
            "can_add": _can_edit_ref(request.user),
            "querystring": _qs_without_page(request),
        },
    )


@login_required
def reference_edit(request, pk=None):
    ref = get_object_or_404(Reference, pk=pk) if pk else None
    if not _can_edit_ref(request.user, ref):
        raise PermissionDenied("Chỉ Khoa và giảng viên thêm tài liệu thì mới sửa được.")
    if request.method == "POST" and request.POST.get("action") == "xoa" and ref:
        AuditLog.objects.create(
            user=request.user,
            action="delete_reference",
            entity="Reference",
            entity_id=ref.pk,
            detail={"title": ref.title},
        )
        ref.file.delete(save=False)
        ref.delete()
        messages.success(request, f'Đã xoá "{ref.title}".')
        return redirect("reference_list")
    form = ReferenceForm(request.POST or None, request.FILES or None, instance=ref)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if not ref:
            obj.created_by = request.user
        obj.save()
        form.save_m2m()
        AuditLog.objects.create(
            user=request.user,
            action="update_reference" if ref else "add_reference",
            entity="Reference",
            entity_id=obj.pk,
            detail={"title": obj.title},
        )
        messages.success(request, f'Đã lưu "{obj.title}".')
        return redirect("reference_list")
    return render(request, "catalog/reference_form.html", {"form": form, "ref": ref})


@login_required
def reference_file(request, pk):
    ref = get_object_or_404(Reference, pk=pk)
    if not ref.file:
        raise Http404
    return FileResponse(ref.file.open("rb"), as_attachment=True, filename=ref.file.name.rsplit("/", 1)[-1])


def related_references(topic, limit=5):
    """Tài liệu cùng lĩnh vực với đề tài — hiện ở trang chi tiết đề tài."""
    return list(Reference.objects.filter(fields__in=topic.fields.all()).distinct()[:limit])


# ---------------------------------------------------------------- danh mục
CATALOGS = {
    "linh-vuc": (Field, ["name"], "Lĩnh vực"),
    "ky-nang": (Skill, ["name", "field"], "Kỹ năng"),
    "chuyen-nganh": (Major, ["name"], "Chuyên ngành"),
    "mon-hoc": (Course, ["code", "name", "field"], "Môn học"),
}


def usage(obj):
    """Số bản ghi đang dùng mục danh mục này (đề tài, SV, GV, kỹ năng, môn…) — mọi quan hệ ngược, kể cả nhiều-nhiều.
    Dùng để chặn xoá: lĩnh vực là quan hệ nhiều-nhiều, xoá sẽ âm thầm gỡ khỏi đề tài chứ không báo lỗi."""
    total = 0
    for rel in obj._meta.related_objects:
        total += getattr(obj, rel.get_accessor_name()).count() if not rel.one_to_one else 0
    return total


def _catalog_form(model, fields):
    meta = type("Meta", (), {"model": model, "fields": fields})
    return type(f"{model.__name__}CatalogForm", (AtlasForm, forms.ModelForm), {"Meta": meta})


@require("danh_muc")
def catalog_manage(request):
    key = request.GET.get("loai") if request.GET.get("loai") in CATALOGS else "linh-vuc"
    model, fields, label = CATALOGS[key]
    form_cls = _catalog_form(model, fields)
    here = f"{reverse('catalog_manage')}?loai={key}"
    edit = get_object_or_404(model, pk=request.GET["sua"]) if (request.GET.get("sua") or "").isdigit() else None
    if request.method == "POST" and request.POST.get("action") == "xoa":
        obj = get_object_or_404(model, pk=request.POST.get("pk") or 0)
        n = usage(obj)
        if n:
            messages.error(request, f'Không xoá được "{obj}": đang được dùng ở {n} nơi. Đổi tên thay vì xoá.')
        else:
            AuditLog.objects.create(
                user=request.user,
                action="delete_catalog",
                entity=model.__name__,
                entity_id=obj.pk,
                detail={"name": str(obj)},
            )
            obj.delete()
            messages.success(request, f'Đã xoá "{obj}".')
        return redirect(here)
    form = form_cls(request.POST or None, instance=edit, prefix="dm")
    for f in form.fields.values():
        if isinstance(f, forms.ModelChoiceField):
            f.empty_label = "Không chọn"
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        AuditLog.objects.create(
            user=request.user,
            action="update_catalog" if edit else "add_catalog",
            entity=model.__name__,
            entity_id=obj.pk,
            detail={"name": str(obj)},
        )
        messages.success(request, f'Đã lưu "{obj}".')
        return redirect(here)
    q = (request.GET.get("q") or "").strip()
    items = model.objects.all().order_by(*(["code"] if model is Course else ["name"]))
    if q:
        items = items.filter(name__icontains=q)
    page = Paginator(items, 30).get_page(request.GET.get("page"))
    rows = [(o, [getattr(o, f) or "" for f in fields], usage(o)) for o in page]
    return render(
        request,
        "catalog/catalog_manage.html",
        {
            "key": key,
            "label": label,
            "tabs": [(k, v[2], v[0].objects.count()) for k, v in CATALOGS.items()],
            "form": form,
            "edit": edit,
            "rows": rows,
            "page_obj": page,
            "q": q,
            "cols": [model._meta.get_field(f).verbose_name for f in fields],
            "fields": fields,
            "querystring": _qs_without_page(request),
        },
    )


# ---------------------------------------------------------------- chi tiết đợt
def _period_students(period, prefs, allocs, chua_nv=False):
    from thesis.models import Deferral, Submission

    from .models import Student

    n_pref = {}
    for sid in prefs.values_list("student_id", flat=True):
        n_pref[sid] = n_pref.get(sid, 0) + 1
    last_sub = {s.allocation_id: s for s in Submission.objects.filter(allocation__period=period).order_by("version")}
    deferred = set(Deferral.objects.filter(allocation__period=period).values_list("allocation_id", flat=True))
    rows = []
    for st in Student.objects.select_related("user", "major").order_by("student_code"):
        a = allocs.get(st.pk)
        if chua_nv:  # lọc "chưa có nguyện vọng" (khối Cần xử lý ở trang chủ Khoa): SV đang hoạt động, chưa nộp NV nào
            if n_pref.get(st.pk) or not st.user.is_active:
                continue
        elif not (n_pref.get(st.pk) or a):
            continue
        topic = a.topic if a else None
        if a and a.pk in deferred:
            thesis = "Bảo lưu"
        elif a and a.pk in last_sub:
            thesis = last_sub[a.pk].get_status_display()
        else:
            thesis = "Chưa nộp" if topic else ""
        placed = topic.title if topic else ("Chưa xếp" if a else "")
        rows.append(
            [
                st.student_code,
                st.user.get_full_name(),
                str(st.major),
                st.gpa,
                n_pref.get(st.pk, 0),
                "; ".join(period.unmet_conditions(st)) or "Đủ",
                placed,
                str(topic.lecturer) if topic else "",
                thesis,
            ]
        )
    return rows


def _period_lecturers(prefs, allocs):
    from .models import Lecturer, Preference, Topic

    by_lec, n_alloc = {}, {}
    for lec_id, st in prefs.values_list("topic__lecturer_id", "status"):
        d = by_lec.setdefault(lec_id, [0, 0])
        d[0] += 1
        d[1] += st == Preference.Status.ACCEPTED
    for a in allocs.values():
        if a.topic:
            n_alloc[a.topic.lecturer_id] = n_alloc.get(a.topic.lecturer_id, 0) + 1
    rows = []
    for lec in Lecturer.objects.select_related("user").order_by("user__first_name"):
        n_open = lec.topics.filter(status=Topic.Status.OPEN).count()
        if lec.pk in by_lec or lec.pk in n_alloc or n_open:
            nv, ok = by_lec.get(lec.pk, [0, 0])
            rows.append([str(lec), lec.department, n_open, nv, ok, n_alloc.get(lec.pk, 0), lec.max_students])
    return rows


def _period_topics(prefs, allocs):
    from .models import Topic

    nv1, nv_all, placed = {}, {}, {}
    for tid, rank in prefs.values_list("topic_id", "rank"):
        nv_all[tid] = nv_all.get(tid, 0) + 1
        nv1[tid] = nv1.get(tid, 0) + (rank == 1)
    for a in allocs.values():
        if a.topic_id:
            placed[a.topic_id] = placed.get(a.topic_id, 0) + 1
    qs = Topic.objects.filter(Q(pk__in=set(nv_all) | set(placed)) | Q(status=Topic.Status.OPEN))
    return [
        [t.code, t.title, str(t.lecturer), t.capacity, nv1.get(t.pk, 0), nv_all.get(t.pk, 0), placed.get(t.pk, 0)]
        for t in qs.select_related("lecturer__user").order_by("lecturer__user__first_name", "title")
    ]


def _period_rows(period):
    """(SV, GV, đề tài) của một đợt — mỗi dòng là list giá trị theo thứ tự cột của PERIOD_COLS."""
    from allocate.models import Allocation

    from .models import Preference

    prefs = Preference.objects.filter(period=period, submitted=True)
    allocs = {a.student_id: a for a in Allocation.objects.filter(period=period).select_related("topic__lecturer__user")}
    return _period_students(period, prefs, allocs), _period_lecturers(prefs, allocs), _period_topics(prefs, allocs)


PERIOD_COLS = (
    ["MSSV", "Họ tên", "Chuyên ngành", "GPA", "Số NV đã nộp", "Điều kiện", "Đề tài được xếp", "GVHD", "Bài nộp"],
    ["Giảng viên", "Bộ môn", "Đề tài đang mở", "NV nhận được", "Đã đồng ý", "SV được xếp", "Chỉ tiêu"],
    ["Mã", "Đề tài", "Giảng viên", "Sức chứa", "Số NV1", "Tổng NV", "SV được xếp"],
)


@login_required
def period_detail(request, pk):
    if not (can(request.user, "nhap_lieu") or can(request.user, "thong_ke")):
        raise PermissionDenied
    from .models import Preference, RegistrationPeriod

    period = get_object_or_404(RegistrationPeriod, pk=pk)
    sv, gv, dt = _period_rows(period)
    if request.GET.get("xuat") == "xlsx":
        return xlsx_response(
            f"dot-{period.pk}.xlsx",
            [("Sinh viên", PERIOD_COLS[0], sv), ("Giảng viên", PERIOD_COLS[1], gv), ("Đề tài", PERIOD_COLS[2], dt)],
        )
    tab = request.GET.get("tab") if request.GET.get("tab") in ("sv", "gv", "dt") else "sv"
    rows = {"sv": sv, "gv": gv, "dt": dt}[tab]
    chua_nv = tab == "sv" and request.GET.get("loc") == "chua-nv"
    if chua_nv:
        rows = _period_students(period, Preference.objects.filter(period=period, submitted=True), {}, chua_nv=True)
    cols = PERIOD_COLS[("sv", "gv", "dt").index(tab)]
    return render(
        request,
        "catalog/period_detail.html",
        {
            "period": period,
            "tab": tab,
            "rows": [
                list(zip(cols, r, strict=False)) for r in rows
            ],  # (tên cột, giá trị): data-label cho bảng thẻ trên điện thoại
            "cols": cols,
            "counts": (len(sv), len(gv), len(dt)),
            "chua_nv": chua_nv,
        },
    )


@login_required
def period_list_xlsx(request):
    """Danh sách mọi đợt kèm số liệu chính — như "xuất danh sách đợt đồ án" của hệ thống khoá trước."""
    if not (can(request.user, "nhap_lieu") or can(request.user, "thong_ke")):
        raise PermissionDenied
    from allocate.models import Allocation
    from thesis.models import Submission

    from .models import Preference, RegistrationPeriod

    rows = []
    for p in RegistrationPeriod.objects.order_by("-start_at"):
        rows.append(
            [
                p.name,
                p.get_status_display(),
                p.start_at,
                p.end_at,
                p.submit_deadline,
                p.advisor_weight,
                Preference.objects.filter(period=p, submitted=True).values("student").distinct().count(),
                Allocation.objects.filter(period=p, topic__isnull=False).count(),
                Submission.objects.filter(allocation__period=p, status=Submission.Status.APPROVED)
                .values("allocation")
                .distinct()
                .count(),
                p.councils.count(),
            ]
        )
    headers = [
        "Đợt",
        "Trạng thái",
        "Bắt đầu",
        "Kết thúc",
        "Hạn nộp báo cáo",
        "Trọng số GVHD (%)",
        "SV nộp nguyện vọng",
        "SV được xếp",
        "Bài đã duyệt",
        "Hội đồng",
    ]
    return xlsx_response("danh-sach-dot.xlsx", [("Các đợt", headers, rows)])
