"""Đợt "Đăng ký GVHD trước" (Khoa bật theo đợt): SV xin tối đa 3 GV, GV Đồng ý / Từ chối (có lý do).
GV đồng ý thì SV mới chọn đề tài / đề xuất đề tài với GV đó; phân công cuối đợt vẫn chạy ILP như cũ."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.notify import notify

from .models import AdvisorRequest, AuditLog, Lecturer
from .services import int_param
from .views import _current_open_period, _lecturer, _open_period, _student

ACCEPTED, PENDING, REJECTED = "ACCEPTED", "PENDING", "REJECTED"


@login_required
def student_advisors(request):
    st = _student(request)
    period = _open_period()
    if period is None or not period.advisor_first:
        return render(request, "catalog/student_advisors.html", {"period": period, "off": True})
    blocked = period.unmet_conditions(st)
    reqs = list(
        AdvisorRequest.objects.filter(student=st, period=period).select_related("lecturer__user").order_by("rank")
    )
    if request.method == "POST" and not blocked:
        if request.POST.get("action") == "rut":
            r = get_object_or_404(
                AdvisorRequest, pk=int_param(request.POST.get("id")) or 0, student=st, period=period, status=PENDING
            )
            r.delete()
            messages.success(request, f"Đã rút đăng ký với {r.lecturer}.")
            return redirect("student_advisors")
        lec = Lecturer.objects.select_related("user").filter(pk=int_param(request.POST.get("lecturer")) or 0).first()
        free = [r for r in (1, 2, 3) if r not in {q.rank for q in reqs}]
        if lec is None or not free:
            messages.error(request, "Chọn một giảng viên (tối đa 3 giảng viên mỗi đợt).")
            return redirect("student_advisors")
        try:
            with transaction.atomic():  # trùng GV → chỉ huỷ điểm lưu này, không hỏng cả yêu cầu
                r = AdvisorRequest.objects.create(
                    student=st,
                    lecturer=lec,
                    period=period,
                    rank=free[0],
                    message=request.POST.get("message", "")[:1000],
                )
        except IntegrityError:  # đã đăng ký GV này
            messages.error(request, f"Bạn đã đăng ký {lec} rồi.")
            return redirect("student_advisors")
        AuditLog.objects.create(
            user=request.user, action="xin_gvhd", entity="AdvisorRequest", entity_id=r.pk, detail={"gv": lec.pk}
        )
        notify(
            lec.user,
            f"SV {st.user.get_full_name()} xin thầy/cô hướng dẫn (NV{r.rank})",
            f"Sinh viên {st} xin thầy/cô hướng dẫn đồ án đợt {period}.\n"
            + (f"Lời nhắn: {r.message}\n" if r.message else "")
            + "Thầy/cô vào mục SV xin hướng dẫn để Đồng ý / Từ chối.",
        )
        messages.success(request, f"Đã gửi đăng ký tới {lec} (NV{r.rank}), chờ giảng viên đồng ý.")
        return redirect("student_advisors")
    taken = {q.lecturer_id for q in reqs}
    lecturers = (
        Lecturer.objects.exclude(pk__in=taken)
        .select_related("user")
        .prefetch_related("fields")
        .annotate(
            nhan=Count("advisor_requests", filter=Q(advisor_requests__period=period, advisor_requests__status=ACCEPTED))
        )
        .order_by("user__first_name", "user__last_name")
    )
    ctx = {
        "period": period,
        "blocked": blocked,
        "reqs": reqs,
        "lecturers": lecturers,
        "can_add": len(reqs) < 3 and not blocked,
        "accepted": [q for q in reqs if q.status == ACCEPTED],
    }
    return render(request, "catalog/student_advisors.html", ctx)


@login_required
def lecturer_advisor_requests(request):
    lec = _lecturer(request)
    period = _current_open_period()
    qs = (
        AdvisorRequest.objects.filter(lecturer=lec, period=period)
        .select_related("student__user", "student__major")
        .order_by("created_at")
        if period
        else AdvisorRequest.objects.none()
    )
    if request.method == "POST" and period:
        r = get_object_or_404(qs, pk=int_param(request.POST.get("id")) or 0, status=PENDING)
        accept = request.POST.get("action") == "dong_y"
        reason = request.POST.get("reason", "").strip()
        if not accept and not reason:
            messages.error(request, "Từ chối cần ghi lý do để sinh viên biết và đăng ký giảng viên khác.")
            return redirect("lecturer_advisor_requests")
        r.status, r.reject_reason, r.decided_at = (ACCEPTED if accept else REJECTED), reason, timezone.now()
        r.save(update_fields=["status", "reject_reason", "decided_at"])
        AuditLog.objects.create(
            user=request.user, action="duyet_gvhd", entity="AdvisorRequest", entity_id=r.pk, detail={"status": r.status}
        )
        if accept:
            notify(
                r.student.user,
                f"{lec} đồng ý hướng dẫn bạn",
                f"{lec} đã đồng ý hướng dẫn đồ án của bạn.\n"
                "Giờ bạn chọn nguyện vọng trong các đề tài của thầy/cô (mục Nguyện vọng) hoặc đề xuất đề tài riêng.",
            )
        else:
            notify(
                r.student.user,
                f"{lec} chưa nhận hướng dẫn bạn",
                f"Lý do: {reason}\nBạn có thể đăng ký giảng viên khác ở mục Đăng ký GVHD.",
            )
        messages.success(request, f"Đã {'đồng ý' if accept else 'từ chối'} {r.student}.")
        return redirect("lecturer_advisor_requests")
    rows = list(qs)
    ctx = {
        "period": period,
        "pending": [r for r in rows if r.status == PENDING],
        "decided": [r for r in rows if r.status != PENDING],
        "accepted_n": sum(r.status == ACCEPTED for r in rows),
        "lecturer": lec,
    }
    return render(request, "catalog/lecturer_advisor_requests.html", ctx)
