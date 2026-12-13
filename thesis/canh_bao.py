"""Cảnh báo sớm sinh viên có nguy cơ trễ đồ án — báo TRƯỚC khi trễ, không đợi quá hạn mới nhắc.

Mô hình giải thích được (chưa có dữ liệu trễ/đúng hạn của khoá trước để huấn luyện mô hình học máy):
  1. Dự báo ngày xong: hồi quy tuyến tính % hoàn thành theo thời gian trên các báo cáo của chính SV
     → tốc độ (%/ngày) → ngày chạm 100%; so với hạn nộp báo cáo của đợt.
  2. Lệch kế hoạch: % kỳ vọng = thời gian đã trôi / tổng thời gian làm đồ án; so với % SV tự báo gần nhất.
  3. Tín hiệu khác: mốc quá hạn chưa báo cáo, báo cáo bị yêu cầu bổ sung, lâu không báo cáo, bài nộp trùng cao.
Mỗi tín hiệu cộng điểm nguy cơ (0–100) kèm một câu lý do. Từ 50: Cao; từ 25: Trung bình.
ponytail: trọng số đặt tay theo kinh nghiệm GVHD; có dữ liệu vài khoá thì thay bằng hồi quy logistic học từ dữ liệu.
"""

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from accounts.notify import notify
from allocate.models import Allocation
from catalog.models import AuditLog

LEVELS = {"cao": "Nguy cơ cao", "tb": "Cần theo dõi", "thap": "Đúng kế hoạch"}
STALE_DAYS = 21  # lâu không báo cáo


def forecast(reports, now):
    """(ngày dự kiến xong 100%, tốc độ %/ngày) từ các báo cáo [(thời điểm, %)]. Chưa đủ 2 thời điểm → (None, None).
    Tốc độ <= 0 (không tiến triển) → (None, 0)."""
    pts = [(r.created_at, r.percent) for r in reports]
    if len({t.date() for t, _ in pts}) < 2:
        return None, None
    t0 = pts[0][0]
    xs = [(t - t0).total_seconds() / 86400 for t, _ in pts]
    ys = [p for _, p in pts]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / den if den else 0
    if slope <= 0:
        return None, 0
    last_t, last_p = pts[-1]
    return max(last_t, now) + timedelta(days=(100 - last_p) / slope), slope


def assess(allocation, rows, reports, now=None, latest_sub=None):
    """{level, score, reasons, forecast, expected, actual}. rows = milestone_rows(...), reports theo thời gian."""
    now = now or timezone.now()
    period = allocation.period
    deadline = period.submit_deadline or max((r["m"].due_at for r in rows), default=None)
    start = period.end_at  # hết đăng ký → bắt đầu làm đồ án
    score, reasons = 0, []
    actual = reports[-1].percent if reports else 0
    expected = None
    if deadline and deadline > start:
        expected = round(100 * min(max((now - start) / (deadline - start), 0), 1))
        gap = expected - actual
        if gap >= 20:
            score += min(30, gap)
            reasons.append(f"Mới {actual}% trong khi theo kế hoạch đã phải khoảng {expected}%")
    late = [r for r in rows if r["state"] == "tre"]
    if late:
        score += min(60, 30 * len(late))
        reasons.append(f"Quá hạn {len(late)} mốc chưa báo cáo: " + ", ".join(r["m"].title for r in late))
    if any(r["state"] == "sua" for r in rows):
        score += 15
        reasons.append("Có báo cáo GVHD yêu cầu bổ sung chưa nộp lại")
    eta, speed = forecast(reports, now)
    if speed == 0:
        score += 25
        reasons.append("Các lần báo cáo gần đây không tăng % hoàn thành")
    elif eta and deadline and eta > deadline and actual < 100:
        score += 25
        reasons.append(f"Theo tốc độ hiện tại sẽ xong khoảng {timezone.localtime(eta):%d/%m/%Y}, sau hạn nộp")
    if not reports and expected is not None and expected >= 15:
        score += 20
        reasons.append("Chưa gửi báo cáo tiến độ nào")
    elif reports and (now - reports[-1].created_at).days > STALE_DAYS and actual < 100:
        score += 15
        reasons.append(f"{(now - reports[-1].created_at).days} ngày chưa báo cáo tiến độ")
    if latest_sub is not None and (latest_sub.similarity or 0) >= settings.PLAGIARISM_WARN:
        score += 10
        reasons.append("Bài nộp gần nhất có tỉ lệ trùng cao")
    score = min(score, 100)
    level = "cao" if score >= 50 else "tb" if score >= 25 else "thap"
    return {
        "level": level,
        "label": LEVELS[level],
        "score": score,
        "reasons": reasons,
        "forecast": eta,
        "expected": expected,
        "actual": actual,
    }


def assess_allocation(allocation, now=None):
    """Một SV (trang tiến độ, hồ sơ đồ án)."""
    from .services import latest, milestone_rows

    reports = list(allocation.progress.order_by("created_at"))
    return assess(allocation, milestone_rows(allocation, now), reports, now, latest(allocation))


def assess_many(allocs, now=None):
    """{allocation_id: kết quả} cho nhiều SV — gom truy vấn theo lô (trang GV, trang Khoa)."""
    from .models import Milestone, ProgressReport, Submission
    from .services import milestone_rows

    now = now or timezone.now()
    allocs = list(allocs)
    reps, subs, ms = {}, {}, {}
    for r in ProgressReport.objects.filter(allocation__in=allocs).order_by("created_at"):
        reps.setdefault(r.allocation_id, []).append(r)
    for s in Submission.objects.filter(allocation__in=allocs).order_by("version"):
        subs[s.allocation_id] = s
    for m in Milestone.objects.filter(period__in={a.period_id for a in allocs}):
        ms.setdefault(m.period_id, []).append(m)
    out = {}
    for a in allocs:
        rs = reps.get(a.pk, [])
        by_m = {r.milestone_id: r for r in rs if r.milestone_id}
        rows = milestone_rows(a, now, ms.get(a.period_id, []), by_m)
        out[a.pk] = assess(a, rows, rs, now, subs.get(a.pk))
    return out


def warn_high_risk(now=None, every_days=7):
    """Chạy hằng ngày (lệnh nhac_tien_do): SV nguy cơ cao → báo GVHD và SV, mỗi SV tối đa 1 lần / every_days ngày."""
    now = now or timezone.now()
    allocs = list(
        Allocation.objects.filter(status=Allocation.Status.OFFICIAL, topic__isnull=False, deferral__isnull=True)
        .filter(period__submit_deadline__gte=now)
        .select_related("period", "student__user", "topic__lecturer__user")
    )
    sent = 0
    results = assess_many(allocs, now)
    recent = set(
        AuditLog.objects.filter(action="canh_bao_som", at__gte=now - timedelta(days=every_days)).values_list(
            "entity_id", flat=True
        )
    )
    for a in allocs:
        res = results[a.pk]
        if res["level"] != "cao" or str(a.pk) in recent:
            continue
        why = "\n".join(f"- {r}" for r in res["reasons"])
        notify(
            a.topic.lecturer.user,
            f"Cảnh báo sớm: SV {a.student.user.get_full_name()} có nguy cơ trễ đồ án",
            f"{why}\nThầy/cô xem hồ sơ đồ án của sinh viên ở mục Hướng dẫn đồ án.",
        )
        notify(
            a.student.user,
            "Cảnh báo sớm: đồ án của bạn có nguy cơ trễ hạn",
            f"{why}\nCập nhật tiến độ ở mục Tiến độ đồ án hoặc trao đổi với GVHD.",
        )
        AuditLog.objects.create(action="canh_bao_som", entity="Allocation", entity_id=str(a.pk), detail=res["reasons"])
        sent += 2
    return sent
