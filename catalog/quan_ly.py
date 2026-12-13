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
