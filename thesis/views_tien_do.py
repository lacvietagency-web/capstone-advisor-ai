"""Tiến độ đồ án (SV báo cáo theo mốc, GVHD nhận xét, Khoa đặt mốc), hồ sơ đồ án từng SV, bảo lưu."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from accounts.notify import notify
from accounts.perms import can, require
from allocate.models import Allocation
from catalog.models import AuditLog
from catalog.services import int_param
from reports.excel import xlsx_response

from . import services as sv
from .canh_bao import assess_allocation, assess_many
from .forms import MilestoneForm, ProgressForm
from .models import Defense, Deferral, Milestone, ProgressReport
from .views import _pick_period

STATE_LABEL = {"ok": "Đạt", "cho": "Chờ nhận xét", "sua": "Cần bổ sung", "tre": "Quá hạn", "sap": "Chưa đến hạn"}


def can_view_allocation(user, a):
    if can(user, "bai_nop"):
        return True
    st = getattr(user, "student", None)
    if st and a.student_id == st.pk:
        return True
    lec = getattr(user, "lecturer", None)
    if not lec:
        return False
    if a.topic and a.topic.lecturer_id == lec.pk:
        return True
    d = Defense.objects.filter(allocation=a).first()
    return bool(d and d.council.members.filter(lecturer=lec).exists())


# ---------------------------------------------------------------- sinh viên
@login_required
def student_progress(request):
    st = getattr(request.user, "student", None)
    if not request.user.is_student or st is None:
        raise PermissionDenied
    alloc = sv.current_allocation(st)
    blocked = sv.progress_block_reason(alloc)
    form = None
    if alloc and not blocked:
        form = ProgressForm(request.POST or None, request.FILES or None, period=alloc.period)
        if request.method == "POST" and form.is_valid():
            sv.add_progress(alloc, request.user, form.cleaned_data, form.cleaned_data.get("file"))
            messages.success(request, "Đã gửi báo cáo tiến độ cho giảng viên hướng dẫn.")
            return redirect("student_progress")
    return render(
        request,
        "thesis/progress_student.html",
        {
            "alloc": alloc,
            "blocked": blocked,
            "form": form,
            "milestones": sv.milestone_rows(alloc) if alloc else [],
            "reports": alloc.progress.select_related("milestone") if alloc else [],
            "labels": STATE_LABEL,
            "risk": assess_allocation(alloc) if alloc and not sv.is_deferred(alloc) else None,
        },
    )


@login_required
def progress_file(request, pk):
    rep = get_object_or_404(ProgressReport.objects.select_related("allocation__topic"), pk=pk)
    if not can_view_allocation(request.user, rep.allocation) or not rep.file:
        raise Http404
    return FileResponse(rep.file.open("rb"), as_attachment=True, filename=rep.file.name.rsplit("/", 1)[-1])


# ---------------------------------------------------------------- hồ sơ đồ án một SV (GVHD, hội đồng, Khoa)
@login_required
def thesis_overview(request, pk):
    a = get_object_or_404(
        Allocation.objects.select_related("student__user", "student__major", "topic__lecturer__user", "period"),
        pk=pk,
        status=Allocation.Status.OFFICIAL,
        topic__isnull=False,
    )
    if not can_view_allocation(request.user, a):
        raise PermissionDenied
    lec = getattr(request.user, "lecturer", None)
    is_advisor = bool(lec and a.topic.lecturer_id == lec.pk)
    is_khoa = can(request.user, "bai_nop")
    if request.method == "POST":
        action = request.POST.get("action")
        if action in ("dat", "bo-sung") and is_advisor:
            rep = get_object_or_404(ProgressReport, pk=int_param(request.POST.get("report_id")) or 0, allocation=a)
            comment = (request.POST.get("comment") or "").strip()[:2000]
            if action == "bo-sung" and len(comment) < 5:
                messages.error(request, "Yêu cầu bổ sung cần ghi nhận xét để sinh viên biết làm gì.")
            else:
                sv.review_progress(rep, request.user, action == "dat", comment)
                messages.success(request, "Đã gửi nhận xét cho sinh viên.")
        elif action == "bao-luu" and is_khoa:
            reason = (request.POST.get("reason") or "").strip()[:1000]
            if len(reason) < 5:
                messages.error(request, "Ghi lý do bảo lưu (ít nhất 5 ký tự).")
            elif Defense.objects.filter(allocation=a).exists():
                messages.error(request, "Sinh viên đã có trong hội đồng — bỏ khỏi hội đồng trước khi bảo lưu.")
            else:
                Deferral.objects.update_or_create(allocation=a, defaults={"reason": reason})
                AuditLog.objects.create(
                    user=request.user,
                    action="defer_thesis",
                    entity="Allocation",
                    entity_id=a.pk,
                    detail={"reason": reason},
                )
                notify(
                    a.student.user, "Đồ án của bạn được bảo lưu", f"Lý do: {reason}\nLiên hệ Khoa khi muốn học tiếp."
                )
                messages.success(request, f"Đã bảo lưu đồ án của {a.student}.")
        elif action == "huy-bao-luu" and is_khoa:
            Deferral.objects.filter(allocation=a).delete()
            AuditLog.objects.create(user=request.user, action="undefer_thesis", entity="Allocation", entity_id=a.pk)
            messages.success(request, f"Đã huỷ bảo lưu, {a.student} tiếp tục làm đồ án.")
        else:
            raise PermissionDenied
        return redirect("thesis_overview", pk=a.pk)
    return render(
        request,
        "thesis/overview.html",
        {
            "a": a,
            "is_advisor": is_advisor,
            "is_khoa": is_khoa,
            "milestones": sv.milestone_rows(a),
            "reports": a.progress.select_related("milestone"),
            "subs": a.submissions.order_by("-version"),
            "defense": Defense.objects.filter(allocation=a).select_related("council").first(),
            "deferral": Deferral.objects.filter(allocation=a).first(),
            "labels": STATE_LABEL,
            "risk": None if sv.is_deferred(a) else assess_allocation(a),
        },
    )


# ---------------------------------------------------------------- Khoa: mốc tiến độ
@require("bai_nop")
def faculty_progress(request):
    periods, period = _pick_period(request)
    here = f"{reverse('faculty_progress')}?dot={period.pk}" if period else reverse("faculty_progress")
    edit = (
        get_object_or_404(Milestone, pk=request.GET["sua"], period=period)
        if (request.GET.get("sua") or "").isdigit()
        else None
    )
    if request.method == "POST" and period:
        action = request.POST.get("action")
        if action == "mau":
            n = sv.default_milestones(period)
            messages.success(request, f"Đã thêm {n} mốc mẫu." if n else "Đợt đã có đủ mốc mẫu.")
            return redirect(here)
        if action == "xoa":
            m = get_object_or_404(Milestone, pk=int_param(request.POST.get("pk")) or 0, period=period)
            if m.reports.exists():
                messages.error(request, f'Mốc "{m.title}" đã có báo cáo của sinh viên — sửa hạn thay vì xoá.')
            else:
                m.delete()
                messages.success(request, f'Đã xoá mốc "{m.title}".')
            return redirect(here)
    form = MilestoneForm(request.POST or None, instance=edit, prefix="moc") if period else None
    if request.method == "POST" and form is not None and form.is_valid():
        m = form.save(commit=False)
        m.period = period
        m.save()
        AuditLog.objects.create(
            user=request.user, action="save_milestone", entity="Milestone", entity_id=m.pk, detail={"title": m.title}
        )
        messages.success(request, f'Đã lưu mốc "{m.title}".')
        return redirect(here)
    milestones = list(Milestone.objects.filter(period=period)) if period else []
    allocs = (
        Allocation.objects.filter(period=period, status=Allocation.Status.OFFICIAL, topic__isnull=False)
        .select_related("student__user", "topic__lecturer__user")
        .order_by("student__student_code")
        if period
        else []
    )
    deferred = set(Deferral.objects.filter(allocation__period=period).values_list("allocation_id", flat=True))
    allocs = list(allocs)
    prog = sv.period_progress(period, allocs) if period else {}
    risks = assess_many([a for a in allocs if a.pk not in deferred])
    rows = [
        {"a": a, "cells": prog[a.pk][0], "last": prog[a.pk][1], "deferred": a.pk in deferred, "risk": risks.get(a.pk)}
        for a in allocs
    ]
    only = request.GET.get("nguy_co")
    if only in ("cao", "tb"):  # lọc: chỉ SV nguy cơ cao / từ mức cần theo dõi
        rows = [
            r
            for r in rows
            if r["risk"] and (r["risk"]["level"] == "cao" or only == "tb" and r["risk"]["level"] == "tb")
        ]
    if request.GET.get("xuat") == "xlsx" and period:
        return xlsx_response(
            "tien-do.xlsx",
            [
                (
                    "Tiến độ",
                    [
                        "MSSV",
                        "Họ tên",
                        "Đề tài",
                        "GVHD",
                        *[m.title for m in milestones],
                        "% gần nhất",
                        "Cập nhật gần nhất",
                        "Cảnh báo sớm",
                        "Bảo lưu",
                    ],
                    [
                        [
                            r["a"].student.student_code,
                            r["a"].student.user.get_full_name(),
                            r["a"].topic.title,
                            str(r["a"].topic.lecturer),
                            *[STATE_LABEL[c["state"]] for c in r["cells"]],
                            r["last"].percent if r["last"] else None,
                            r["last"].created_at if r["last"] else None,
                            "; ".join([r["risk"]["label"], *r["risk"]["reasons"]]) if r["risk"] else "",
                            "Có" if r["deferred"] else "",
                        ]
                        for r in rows
                    ],
                )
            ],
        )
    return render(
        request,
        "thesis/progress_faculty.html",
        {
            "periods": periods,
            "period": period,
            "form": form,
            "edit": edit,
            "milestones": milestones,
            "rows": rows,
            "labels": STATE_LABEL,
            "only": only,
            "n_high": sum(1 for r in rows if r["risk"] and r["risk"]["level"] == "cao"),
        },
    )
