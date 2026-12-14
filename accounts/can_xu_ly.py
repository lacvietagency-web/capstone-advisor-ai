"""Khối "Cần xử lý" ở trang chủ Khoa (phần 2): mỗi dòng một con số và đường dẫn tới trang đã lọc.
Dòng có số 0 bị bỏ. Mỗi dòng đếm đúng như bộ lọc của trang đích, để bấm vào thấy đúng số đó."""

from django.urls import reverse

from allocate.models import Allocation
from allocate.services import default_period
from catalog.models import Preference, RegistrationPeriod, Student
from thesis import services as sv
from thesis.canh_bao import assess_many
from thesis.models import Council, Deferral, Submission


def _row(label, period, n, url):
    return {"label": label, "period": period, "n": n, "url": url}


def items():
    rows = []
    open_p = RegistrationPeriod.objects.filter(status=RegistrationPeriod.Status.OPEN).order_by("-start_at").first()
    if open_p:
        has_pref = Preference.objects.filter(period=open_p, submitted=True).values("student_id")
        n = Student.objects.filter(user__is_active=True).exclude(pk__in=has_pref).count()
        url = f"{reverse('period_detail', args=[open_p.pk])}?tab=sv&loc=chua-nv"
        rows.append(_row("Sinh viên chưa có nguyện vọng", open_p, n, url))
    alloc_p = default_period()
    if alloc_p:
        n = Allocation.objects.filter(period=alloc_p, topic__isnull=True).count()
        url = f"{reverse('allocation_dashboard')}?period_id={alloc_p.pk}&status=unassigned"
        rows.append(_row("Sinh viên chưa được xếp đề tài", alloc_p, n, url))
    pub = (
        RegistrationPeriod.objects.filter(status=RegistrationPeriod.Status.PUBLISHED).order_by("-start_at").first()
    )  # trang Bài nộp, Tiến độ, Hội đồng mặc định mở đợt đã công bố mới nhất
    if pub:
        allocs = list(
            Allocation.objects.filter(
                period=pub, status=Allocation.Status.OFFICIAL, topic__isnull=False
            ).select_related("period", "student__user", "topic__lecturer__user")
        )
        last = dict(
            Submission.objects.filter(allocation__in=allocs)
            .order_by("allocation_id", "version")
            .values_list("allocation_id", "status")
        )  # dict giữ giá trị sau cùng = lần nộp mới nhất
        n = sum(1 for st in last.values() if st == Submission.Status.PENDING)
        rows.append(_row("Bài nộp chờ duyệt", pub, n, f"{reverse('faculty_submissions')}?dot={pub.pk}&tt=PENDING"))
        deferred = set(Deferral.objects.filter(allocation__period=pub).values_list("allocation_id", flat=True))
        risks = assess_many([a for a in allocs if a.pk not in deferred])
        n = sum(1 for r in risks.values() if r and r["level"] == "cao")
        rows.append(_row("Sinh viên nguy cơ cao", pub, n, f"{reverse('faculty_progress')}?dot={pub.pk}&nguy_co=cao"))
        base = f"{reverse('council_list')}?dot={pub.pk}"
        n = Council.objects.filter(period=pub, published_at__isnull=True).count()
        rows.append(_row("Hội đồng chưa gửi lịch", pub, n, f"{base}&loc=chua-gui"))
        rows.append(_row("Hội đồng thiếu điểm", pub, len(sv.councils_missing_grades(pub)), f"{base}&loc=thieu-diem"))
    return [r for r in rows if r["n"]]
