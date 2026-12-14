"""Màn hình nộp bài (SV), hướng dẫn và hội đồng (GV), quản lý bài nộp và hội đồng (Khoa)."""

from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from accounts.perms import can, require
from allocate.models import Allocation
from catalog.models import AuditLog, RegistrationPeriod
from catalog.services import int_param
from reports.excel import xlsx_response

from . import services as sv
from .canh_bao import assess_many
from .cham_so_bo import suggested_comment
from .forms import CouncilForm, SubmissionForm
from .models import Council, CouncilMember, Defense, Deferral, Submission


def _published_periods():
    return list(RegistrationPeriod.objects.filter(status=RegistrationPeriod.Status.PUBLISHED).order_by("-start_at"))


def _pick_period(request):
    periods = _published_periods()
    pid = int_param(request.GET.get("dot") or request.POST.get("dot"))
    period = next((p for p in periods if p.pk == pid), periods[0] if periods else None)
    return periods, period


# ---------------------------------------------------------------- sinh viên
@login_required
def student_thesis(request):
    st = getattr(request.user, "student", None)
    if not request.user.is_student or st is None:
        raise PermissionDenied
    alloc = sv.current_allocation(st)
    blocked = sv.submit_block_reason(alloc)
    form = SubmissionForm(request.POST or None, request.FILES or None) if not blocked else None
    if request.method == "POST" and form is not None and form.is_valid():
        d = form.cleaned_data
        sub = sv.create_submission(alloc, request.user, d, d.get("source_url", ""), d.get("note", ""))
        messages.success(request, f"Đã nộp báo cáo lần {sub.version}. Hệ thống đang kiểm tra trùng nội dung.")
        return redirect("student_thesis")
    subs = list(alloc.submissions.order_by("-version")) if alloc else []
    defense = Defense.objects.filter(allocation=alloc).select_related("council").first() if alloc else None
    return render(
        request,
        "thesis/student.html",
        {"alloc": alloc, "blocked": blocked, "form": form, "subs": subs, "defense": defense},
    )


# ---------------------------------------------------------------- bài nộp (dùng chung)
def _submission_or_403(request, pk):
    sub = get_object_or_404(
        Submission.objects.select_related(
            "allocation__student__user", "allocation__topic__lecturer__user", "allocation__period"
        ),
        pk=pk,
    )
    if not sv.can_view_submission(request.user, sub):
        raise PermissionDenied
    return sub


def _score(raw):
    """Ô điểm 0–10 (nhận dấu phẩy): None nếu trống, "sai" nếu không hợp lệ."""
    raw = (raw or "").strip().replace(",", ".")
    if not raw:
        return None
    try:
        v = Decimal(raw).quantize(Decimal("0.1"))
    except InvalidOperation:
        return "sai"
    return v if 0 <= v <= 10 else "sai"


def _is_advisor(user, sub):
    lec = getattr(user, "lecturer", None)
    return bool(lec and sub.allocation.topic and sub.allocation.topic.lecturer_id == lec.pk)


def _ai_stale(sub):
    """Đang chấm quá 5 phút (máy chủ khởi động lại giữa chừng) → cho bấm chấm lại."""
    from datetime import datetime

    started = sub.ai_review.get("running")
    return bool(started) and (timezone.now() - datetime.fromisoformat(started)).total_seconds() > 300


def _review_action(request, sub, advisor, approve):
    if not advisor:
        raise PermissionDenied("Chỉ giảng viên hướng dẫn duyệt bài.")
    comment = (request.POST.get("comment") or "").strip()[:2000]
    score = _score(request.POST.get("diem"))
    if score == "sai":
        messages.error(request, "Điểm hướng dẫn phải là số từ 0 đến 10.")
        return
    why = sv.review_block_reason(sub, approve, comment, score)
    if why:
        messages.error(request, why)
    else:
        sv.review(sub, request.user, approve, comment, score)
        messages.success(request, "Đã duyệt bài." if approve else "Đã gửi yêu cầu sửa cho sinh viên.")


def _submission_action(request, sub, advisor):
    """POST ở trang bài nộp: kiểm tra lại, duyệt / yêu cầu sửa, AI chấm lại, đưa vào tài liệu tham khảo."""
    action = request.POST.get("action")
    if action == "kiem-tra-lai":
        if sub.check_status == Submission.Check.RUNNING and not sv.check_is_stale(sub):
            messages.info(request, "Đang kiểm tra, đợi kết quả.")
        else:
            sv.start_check(sub)
            messages.success(request, "Đã chạy lại kiểm tra trùng.")
    elif action in ("duyet", "yeu-cau-sua"):
        _review_action(request, sub, advisor, action == "duyet")
    elif action == "ai-cham":
        if request.user.is_student:
            raise PermissionDenied
        sv.start_ai_review(sub)
        messages.success(request, "AI đang chấm sơ bộ, kết quả hiện sau khoảng một phút.")
    elif action == "dua-vao-tai-lieu":
        if not can(request.user, "tai_lieu") or sub.status != Submission.Status.APPROVED:
            raise PermissionDenied("Chỉ Khoa đưa bài đã duyệt vào tài liệu tham khảo.")
        ref = sv.submission_to_reference(sub, request.user)
        messages.success(request, f'Đã thêm "{ref.title}" vào tài liệu tham khảo.')
    return redirect("submission_detail", pk=sub.pk)


@login_required
def submission_detail(request, pk):
    sub = _submission_or_403(request, pk)
    advisor = _is_advisor(request.user, sub)
    if request.method == "POST":
        return _submission_action(request, sub, advisor)
    sub.refresh_from_db()
    versions = sub.allocation.submissions.order_by("-version")
    return render(
        request,
        "thesis/submission.html",
        {
            "sub": sub,
            "versions": versions,
            "advisor": advisor,
            "stale": sv.check_is_stale(sub),
            "is_latest": not versions.filter(version__gt=sub.version).exists(),
            "weight": sub.allocation.period.advisor_weight,
            "in_refs": sv.reference_of(sub),
            "ai": sub.ai_review if not request.user.is_student else None,
            "ai_comment": suggested_comment(sub.ai_review),
            "ai_running": bool(sub.ai_review.get("running")) and not _ai_stale(sub),
        },
    )


@login_required
def submission_file(request, pk, kind):
    sub = _submission_or_403(request, pk)
    f = {"bao-cao": sub.report, "slide": sub.slides, "ma-nguon": sub.source}.get(kind)
    if not f:
        raise Http404
    ext = f.name.rsplit(".", 1)[-1]
    name = f"{sub.allocation.student.student_code}_lan{sub.version}_{kind}.{ext}"
    return FileResponse(f.open("rb"), as_attachment=kind != "bao-cao", filename=name)


# ---------------------------------------------------------------- giảng viên
def _lecturer(request):
    lec = getattr(request.user, "lecturer", None)
    if not request.user.is_lecturer or lec is None:
        raise PermissionDenied
    return lec


def _rows(allocs):
    rows = []
    for a in allocs:
        subs = sorted(a.submissions.all(), key=lambda s: -s.version)
        rows.append({"alloc": a, "last": subs[0] if subs else None, "n": len(subs)})
    return rows


@login_required
def lecturer_advisees(request):
    lec = _lecturer(request)
    allocs = (
        Allocation.objects.filter(topic__lecturer=lec, status=Allocation.Status.OFFICIAL)
        .select_related("student__user", "topic", "period")
        .prefetch_related("submissions")
        .order_by("-period__start_at", "student__student_code")
    )
    rows = _rows(allocs)
    risks = assess_many([r["alloc"] for r in rows])
    for r in rows:
        r["progress"] = r["alloc"].progress.order_by("-created_at").first()
        r["late"] = sum(1 for m in sv.milestone_rows(r["alloc"]) if m["state"] == "tre")
        r["deferred"] = sv.is_deferred(r["alloc"])
        r["risk"] = None if r["deferred"] else risks[r["alloc"].pk]
    waiting = sum(1 for r in rows if r["last"] and r["last"].status == Submission.Status.PENDING)
    if request.GET.get("xuat") == "xlsx":
        return xlsx_response(
            "sinh-vien-huong-dan.xlsx",
            [
                (
                    "Sinh viên hướng dẫn",
                    [
                        "MSSV",
                        "Họ tên",
                        "Đề tài",
                        "Đợt",
                        "% tiến độ",
                        "Mốc quá hạn",
                        "Cảnh báo sớm",
                        "Số lần nộp",
                        "Trạng thái bài",
                        "Trùng nguyên văn (%)",
                        "Điểm hướng dẫn",
                        "Bảo lưu",
                    ],
                    [
                        [
                            r["alloc"].student.student_code,
                            r["alloc"].student.user.get_full_name(),
                            r["alloc"].topic.title,
                            r["alloc"].period.name,
                            r["progress"].percent if r["progress"] else None,
                            r["late"],
                            "; ".join([r["risk"]["label"], *r["risk"]["reasons"]]) if r["risk"] else "",
                            r["n"],
                            r["last"].get_status_display() if r["last"] else "Chưa nộp",
                            r["last"].similarity if r["last"] else None,
                            r["last"].advisor_score if r["last"] else None,
                            "Có" if r["deferred"] else "",
                        ]
                        for r in rows
                    ],
                )
            ],
        )
    return render(request, "thesis/advisees.html", {"rows": rows, "waiting": waiting})


@login_required
def my_councils(request):
    lec = _lecturer(request)
    roles = CouncilMember.objects.filter(lecturer=lec).select_related("council__period").order_by("-council__date")
    return render(request, "thesis/my_councils.html", {"roles": roles})


def _save_grades(request, council, me, defenses):
    errors, saved = [], 0
    for d in defenses:
        raw = request.POST.get(f"diem-{d.pk}")
        if not (raw or "").strip() or not sv.can_grade(me, d):
            continue
        score = _score(raw)
        if score in (None, "sai"):
            errors.append(f"{d.allocation.student}: điểm phải từ 0 đến 10.")
            continue
        sv.save_grade(me, d, score, (request.POST.get(f"nx-{d.pk}") or "").strip()[:2000])
        saved += 1
    for e in errors:
        messages.error(request, e)
    if saved:
        AuditLog.objects.create(
            user=request.user, action="grade", entity="Council", entity_id=council.pk, detail={"n": saved}
        )
        messages.success(request, f"Đã lưu điểm {saved} sinh viên.")


@login_required
def council_grade(request, pk):
    lec = _lecturer(request)
    council = get_object_or_404(Council, pk=pk)
    me = get_object_or_404(CouncilMember, council=council, lecturer=lec)
    defenses = list(
        council.defenses.select_related(
            "allocation__student__user", "allocation__topic__lecturer__user"
        ).prefetch_related(
            "grades", Prefetch("allocation__submissions", queryset=Submission.objects.order_by("-version"))
        )
    )
    editable = bool(council.published_at) and not council.locked_at
    if request.method == "POST":
        if not editable:
            messages.error(request, "Chỉ chấm sau khi Khoa gửi lịch và trước khi chốt điểm.")
        else:
            _save_grades(request, council, me, defenses)
        return redirect("council_grade", pk=pk)
    if request.GET.get("xuat") == "xlsx":
        return xlsx_response(
            f"hoi-dong-{council.pk}.xlsx",
            [
                (
                    council.name,
                    ["TT", "Giờ", "MSSV", "Họ tên", "Đề tài", "GVHD", "Điểm của tôi", "Nhận xét"],
                    [
                        [
                            d.order,
                            d.start.strftime("%H:%M"),
                            d.allocation.student.student_code,
                            d.allocation.student.user.get_full_name(),
                            d.allocation.topic.title,
                            str(d.allocation.topic.lecturer),
                            *next(((g.score, g.comment) for g in d.grades.all() if g.member_id == me.pk), (None, "")),
                        ]
                        for d in defenses
                    ],
                )
            ],
        )
    rows = []
    for d in defenses:
        mine = next((g for g in d.grades.all() if g.member_id == me.pk), None)
        subs = list(d.allocation.submissions.all())
        rows.append({"d": d, "mine": mine, "can": sv.can_grade(me, d), "sub": subs[0] if subs else None})
    return render(
        request, "thesis/council_grade.html", {"council": council, "me": me, "rows": rows, "editable": editable}
    )


# ---------------------------------------------------------------- Khoa: bài nộp
@require("bai_nop")
def faculty_submissions(request):
    periods, period = _pick_period(request)
    allocs = (
        Allocation.objects.filter(period=period, status=Allocation.Status.OFFICIAL, topic__isnull=False)
        .select_related("student__user", "topic__lecturer__user")
        .prefetch_related("submissions")
        .order_by("student__student_code")
        if period
        else Allocation.objects.none()
    )
    rows = _rows(allocs)
    deferred = set(Deferral.objects.filter(allocation__period=period).values_list("allocation_id", flat=True))
    for r in rows:
        r["deferred"] = r["alloc"].pk in deferred
    tt = request.GET.get("tt") or ""
    if tt == "bao-luu":
        rows = [r for r in rows if r["deferred"]]
    elif tt == "chua-nop":
        rows = [r for r in rows if not r["last"]]
    elif tt in Submission.Status.values:
        rows = [r for r in rows if r["last"] and r["last"].status == tt]
    elif tt == "canh-bao":
        warn = settings.PLAGIARISM_WARN
        rows = [r for r in rows if r["last"] and max(r["last"].similarity or 0, r["last"].paraphrase or 0) >= warn]
    if request.GET.get("xuat") == "xlsx":
        return xlsx_response(
            "bai-nop.xlsx",
            [
                (
                    "Bài nộp",
                    [
                        "MSSV",
                        "Họ tên",
                        "Đề tài",
                        "GVHD",
                        "Số lần nộp",
                        "Lần mới nhất",
                        "Trạng thái",
                        "Trùng nguyên văn (%)",
                        "Diễn đạt lại (%)",
                        "Nhận xét GVHD",
                    ],
                    [
                        [
                            r["alloc"].student.student_code,
                            r["alloc"].student.user.get_full_name(),
                            r["alloc"].topic.title,
                            str(r["alloc"].topic.lecturer),
                            r["n"],
                            r["last"].created_at if r["last"] else None,
                            r["last"].get_status_display() if r["last"] else "Chưa nộp",
                            r["last"].similarity if r["last"] else None,
                            r["last"].paraphrase if r["last"] else None,
                            r["last"].lecturer_comment if r["last"] else "",
                        ]
                        for r in rows
                    ],
                )
            ],
        )
    return render(
        request,
        "thesis/faculty_submissions.html",
        {"periods": periods, "period": period, "rows": rows, "tt": tt, "warn": settings.PLAGIARISM_WARN},
    )


# ---------------------------------------------------------------- Khoa: hội đồng
COUNCIL_FILTERS = {"chua-gui": "Hội đồng chưa gửi lịch", "thieu-diem": "Hội đồng thiếu điểm"}


@require("hoi_dong")
def council_list(request):
    periods, period = _pick_period(request)
    if request.method == "POST" and request.POST.get("action") == "tu-xep" and period:
        placed, failed = sv.auto_assign(period)
        AuditLog.objects.create(
            user=request.user,
            action="auto_assign_council",
            entity="RegistrationPeriod",
            entity_id=period.pk,
            detail={"placed": placed, "failed": len(failed)},
        )
        if placed:
            messages.success(request, f"Đã xếp {placed} sinh viên vào hội đồng.")
        for a in failed:
            messages.warning(request, f"Chưa xếp được {a.student}: GVHD có mặt ở mọi hội đồng.")
        if not placed and not failed:
            messages.info(request, "Không còn sinh viên đủ điều kiện nào chưa có hội đồng.")
        return redirect(f"{reverse('council_list')}?dot={period.pk}")
    councils = (
        Council.objects.filter(period=period).prefetch_related("members__lecturer__user", "defenses") if period else []
    )
    if period and request.GET.get("xuat") == "xlsx":
        return _schedule_xlsx(period)
    loc = request.GET.get("loc") if period and request.GET.get("loc") in COUNCIL_FILTERS else ""
    if loc == "chua-gui":  # lọc từ khối Cần xử lý ở trang chủ Khoa
        shown = [c for c in councils if not c.published_at]
    elif loc == "thieu-diem":
        shown = sv.councils_missing_grades(period)
    else:
        shown = councils
    eligible = sv.eligible_allocations(period) if period else []
    placed_ids = set(Defense.objects.filter(allocation__period=period).values_list("allocation_id", flat=True))
    waiting = [a for a in eligible if a.pk not in placed_ids]
    return render(
        request,
        "thesis/council_list.html",
        {
            "periods": periods,
            "period": period,
            "councils": councils,
            "shown": shown,
            "loc": COUNCIL_FILTERS.get(loc, ""),
            "eligible": eligible,
            "waiting": waiting,
        },
    )


def _schedule_xlsx(period):
    """Lịch bảo vệ cả đợt (in dán bảng tin): mỗi dòng một SV, kèm điểm nếu hội đồng đã chốt."""
    rows = []
    for c in Council.objects.filter(period=period).prefetch_related("members__lecturer__user"):
        members = "; ".join(f"{m.get_role_display()}: {m.lecturer}" for m in c.members.all())
        for d in c.defenses.select_related("allocation__student__user", "allocation__topic__lecturer__user"):
            rows.append(
                [
                    c.name,
                    c.room,
                    c.date,
                    d.start.strftime("%H:%M"),
                    d.order,
                    d.allocation.student.student_code,
                    d.allocation.student.user.get_full_name(),
                    d.allocation.topic.title,
                    str(d.allocation.topic.lecturer),
                    members,
                    d.final_score,
                    d.total_score,
                ]
            )
    headers = [
        "Hội đồng",
        "Phòng",
        "Ngày",
        "Giờ",
        "TT",
        "MSSV",
        "Họ tên",
        "Đề tài",
        "GVHD",
        "Thành phần hội đồng",
        "Điểm hội đồng",
        "Điểm tổng kết",
    ]
    return xlsx_response("lich-bao-ve.xlsx", [("Lịch bảo vệ", headers, rows)])


@require("hoi_dong")
def council_edit(request, pk=None):
    council = get_object_or_404(Council, pk=pk) if pk else None
    periods, period = _pick_period(request)
    if council is None and period is None:
        messages.error(request, "Chưa có đợt nào công bố phân công — chưa lập hội đồng được.")
        return redirect("council_list")
    if council and council.locked_at:
        messages.error(request, "Hội đồng đã chốt điểm, không sửa được.")
        return redirect("council_detail", pk=council.pk)
    n = Council.objects.filter(period=period).count() + 1 if not council else 0
    form = CouncilForm(
        request.POST or None,
        instance=council,
        initial=None if council else {"name": f"Hội đồng {n}", "minutes_per_student": 30},
    )
    if request.method == "POST" and form.is_valid():
        c = form.save(commit=False)
        if not council:
            c.period = period
        c.save()
        form.save_members(c)
        AuditLog.objects.create(
            user=request.user,
            action="update_council" if council else "create_council",
            entity="Council",
            entity_id=c.pk,
        )
        messages.success(request, f"Đã lưu {c.name}.")
        return redirect("council_detail", pk=c.pk)
    return render(request, "thesis/council_form.html", {"form": form, "council": council, "period": period})


@require("hoi_dong")
def council_detail(request, pk):
    council = get_object_or_404(Council.objects.select_related("period"), pk=pk)
    if request.method == "POST":
        return _council_action(request, council)
    members = list(council.members.select_related("lecturer__user").order_by("role"))
    order = {CouncilMember.Role.CHAIR: 0, CouncilMember.Role.SECRETARY: 1, CouncilMember.Role.REVIEWER: 2}
    members.sort(key=lambda m: order.get(m.role, 3))
    defenses = list(
        council.defenses.select_related(
            "allocation__student__user", "allocation__topic__lecturer__user"
        ).prefetch_related(
            "grades__member", Prefetch("allocation__submissions", queryset=Submission.objects.order_by("-version"))
        )
    )
    rows = []
    for d in defenses:
        grades = {g.member_id: g for g in d.grades.all()}
        subs = list(d.allocation.submissions.all())
        rows.append(
            {
                "d": d,
                "cells": [(m, grades.get(m.pk), sv.can_grade(m, d)) for m in members],
                "avg": d.final_score if council.locked_at else sv.final_score(d, members),
                "sub": subs[0] if subs else None,
            }
        )
    placed = set(Defense.objects.filter(allocation__period=council.period).values_list("allocation_id", flat=True))
    candidates = [a for a in sv.eligible_allocations(council.period) if a.pk not in placed]
    if request.GET.get("xuat") == "xlsx":
        return xlsx_response(
            f"bang-diem-{council.pk}.xlsx",
            [
                (
                    "Bảng điểm",
                    [
                        "TT",
                        "Giờ",
                        "MSSV",
                        "Họ tên",
                        "Đề tài",
                        "GVHD",
                        *[f"{m.get_role_display()} {m.lecturer}" for m in members],
                        "Điểm hội đồng",
                    ],
                    [
                        [
                            r["d"].order,
                            r["d"].start.strftime("%H:%M"),
                            r["d"].allocation.student.student_code,
                            r["d"].allocation.student.user.get_full_name(),
                            r["d"].allocation.topic.title,
                            str(r["d"].allocation.topic.lecturer),
                            *[(g.score if g else ("GVHD" if not ok else None)) for _, g, ok in r["cells"]],
                            r["avg"],
                        ]
                        for r in rows
                    ],
                )
            ],
        )
    return render(
        request,
        "thesis/council_detail.html",
        {
            "council": council,
            "members": members,
            "rows": rows,
            "candidates": candidates,
            "publish_why": sv.publish_block_reasons(council) if not council.published_at else [],
            "lock_why": sv.lock_block_reasons(council) if council.published_at and not council.locked_at else [],
        },
    )


def _add_student(request, council):
    a = get_object_or_404(Allocation, pk=int_param(request.POST.get("allocation_id")) or 0, period=council.period)
    why = sv.assign_block_reason(council, a)
    if why:
        messages.error(request, why)
    else:
        sv.add_defense(council, a)
        messages.success(request, f"Đã thêm {a.student}.")


def _remove_student(request, council):
    d = get_object_or_404(Defense, pk=int_param(request.POST.get("defense_id")) or 0, council=council)
    if d.grades.exists():
        messages.error(request, "Sinh viên đã có điểm — không bỏ khỏi hội đồng được.")
    else:
        sv.remove_defense(d)
        messages.success(request, f"Đã bỏ {d.allocation.student} khỏi hội đồng.")


def _publish(request, council):
    why = sv.publish_block_reasons(council)
    for w in why:
        messages.error(request, w)
    if not why:
        sv.publish_schedule(council, request.user)
        messages.success(request, "Đã gửi lịch bảo vệ cho sinh viên và thành viên hội đồng.")


def _lock(request, council):
    why = sv.lock_block_reasons(council)
    for w in why[:8]:
        messages.error(request, w)
    if not why:
        sv.lock_council(council, request.user)
        messages.success(request, "Đã chốt điểm và báo điểm cho sinh viên.")


def _delete(request, council):
    if council.defenses.exists():
        messages.error(request, "Bỏ hết sinh viên khỏi hội đồng trước khi xoá.")
        return None
    AuditLog.objects.create(user=request.user, action="delete_council", entity="Council", entity_id=council.pk)
    pid = council.period_id
    council.delete()
    messages.success(request, "Đã xoá hội đồng.")
    return redirect(f"{reverse('council_list')}?dot={pid}")


COUNCIL_ACTIONS = {
    "them-sv": _add_student,
    "bo-sv": _remove_student,
    "gui-lich": _publish,
    "chot-diem": _lock,
    "xoa": _delete,
}


def _council_action(request, council):
    if council.locked_at:
        messages.error(request, "Hội đồng đã chốt điểm.")
    elif request.POST.get("action") in COUNCIL_ACTIONS:
        resp = COUNCIL_ACTIONS[request.POST["action"]](request, council)
        if resp:
            return resp
    return redirect("council_detail", pk=council.pk)
