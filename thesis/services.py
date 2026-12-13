"""Luật nghiệp vụ giai đoạn sau phân công: nộp bài, kiểm tra trùng, duyệt, hội đồng, chấm điểm."""

import gzip
import threading
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from django.conf import settings
from django.db import close_old_connections, transaction
from django.db.models import Max
from django.utils import timezone

from accounts.notify import notify
from accounts.perms import can
from allocate.models import Allocation
from catalog.models import AuditLog, RegistrationPeriod

from . import plagiarism
from .models import Council, CouncilMember, Defense, Grade, Submission

STALE_MINUTES = 15


def diem(x):
    """Decimal("8.5") → "8,5"."""
    return str(x).replace(".", ",")


def pct(x):
    """30.0 → "30%", 97.3 → "97,3%" (dấu phẩy thập phân kiểu Việt)."""
    return (
        f"{x:g}".replace(".", ",") + "%"
    )  # kiểm tra "đang chạy" quá lâu (máy chủ khởi động lại giữa chừng) → cho chạy lại


# ---------------------------------------------------------------- nộp bài
def current_allocation(student):
    """Phân công chính thức gần nhất CÓ đề tài của SV (đợt đã công bố), hoặc None."""
    return (
        Allocation.objects.filter(
            student=student,
            status=Allocation.Status.OFFICIAL,
            topic__isnull=False,
            period__status=RegistrationPeriod.Status.PUBLISHED,
        )
        .select_related("topic__lecturer__user", "period", "student__user")
        .order_by("-period__start_at", "-id")
        .first()
    )


def latest(allocation):
    return allocation.submissions.order_by("-version").first() if allocation else None


def submit_block_reason(allocation):
    """Lý do SV chưa nộp được (None = nộp được)."""
    if allocation is None:
        return "Bạn chưa có đề tài chính thức — chỉ nộp bài sau khi Khoa công bố kết quả phân công."
    dl = allocation.period.submit_deadline
    if dl and timezone.now() > dl:
        return f"Đã quá hạn nộp ({timezone.localtime(dl):%H:%M %d/%m/%Y}). Liên hệ Khoa nếu cần gia hạn."
    last = latest(allocation)
    if last and last.status == Submission.Status.APPROVED:
        return "Giảng viên hướng dẫn đã duyệt bài — không nộp thêm được."
    if hasattr(allocation, "defense") and allocation.defense.council.locked_at:
        return "Hội đồng đã chốt điểm."
    return None


def text_file(sub):
    return Path(sub.report.path).with_suffix(".txt.gz")


def read_text(sub):
    """Chữ của báo cáo (đã rút sẵn khi kiểm tra) — rỗng nếu chưa có."""
    f = text_file(sub)
    return gzip.decompress(f.read_bytes()).decode("utf-8") if f.exists() else ""


def create_submission(allocation, user, files, source_url="", note=""):
    with transaction.atomic():
        version = (allocation.submissions.aggregate(m=Max("version"))["m"] or 0) + 1
        sub = Submission(allocation=allocation, version=version, source_url=source_url, note=note)
        sub.report = files["report"]
        if files.get("slides"):
            sub.slides = files["slides"]
        if files.get("source"):
            sub.source = files["source"]
        sub.save()
        AuditLog.objects.create(
            user=user, action="submit_thesis", entity="Submission", entity_id=sub.pk, detail={"version": version}
        )
    adv = allocation.topic.lecturer
    notify(
        adv.user,
        f"SV {allocation.student.user.get_full_name()} nộp báo cáo đồ án (lần {version})",
        f'Đề tài: "{allocation.topic.title}". Thầy/cô vào mục Hướng dẫn đồ án để xem bài, '
        "kết quả kiểm tra trùng và duyệt.",
    )
    start_check(sub)
    return sub


def start_check(sub):
    """Kiểm tra trùng chạy nền (vài chục giây) — trang tự làm mới đến khi xong."""
    Submission.objects.filter(pk=sub.pk).update(check_status=Submission.Check.RUNNING, check_started_at=timezone.now())
    if getattr(settings, "THESIS_CHECK_BACKGROUND", True):
        # ponytail: luồng nền trong tiến trình web — đủ cho vài chục bài/ngày; nhiều hơn thì dùng hàng đợi (Celery)
        threading.Thread(target=_run_check_thread, args=(sub.pk,), daemon=True).start()
    else:
        run_check(sub.pk)


def _run_check_thread(pk):
    try:
        run_check(pk)
    finally:
        close_old_connections()


def check_is_stale(sub):
    return (
        sub.check_status == Submission.Check.RUNNING
        and sub.check_started_at
        and (timezone.now() - sub.check_started_at).total_seconds() > STALE_MINUTES * 60
    )


def run_check(pk):
    sub = Submission.objects.select_related("allocation__topic__lecturer__user", "allocation__student__user").get(pk=pk)
    try:
        text = plagiarism.extract_text(sub.report.path)
        text_file(sub).write_bytes(gzip.compress(text.encode("utf-8")))
        others = []
        for o in _latest_of_others(sub):
            t = read_text(o)
            if t:
                others.append(({"title": o.allocation.topic.title, "who": "Bài nộp cùng hệ thống"}, t))
        res = plagiarism.check(text, others=others, topic=sub.allocation.topic)
    except Exception as e:  # tệp hỏng, PDF ảnh scan, lỗi mô hình… — ghi lại để GV/SV biết, cho chạy lại
        Submission.objects.filter(pk=pk).update(
            check_status=Submission.Check.ERROR, check_report={"error": str(e)[:300] or type(e).__name__}
        )
        return None
    Submission.objects.filter(pk=pk).update(
        check_status=Submission.Check.DONE,
        similarity=res["similarity"],
        paraphrase=res["paraphrase"],
        check_report=res["report"],
    )
    warn = settings.PLAGIARISM_WARN
    if res["similarity"] >= warn or (res["paraphrase"] or 0) >= warn:
        notify(
            sub.advisor.user,
            f"Cảnh báo trùng nội dung: bài của SV {sub.student.user.get_full_name()} (lần {sub.version})",
            f"Trùng nguyên văn {pct(res['similarity'])}, diễn đạt lại {pct(res['paraphrase'] or 0)} "
            f"(ngưỡng cảnh báo {pct(warn)}). Thầy/cô xem chi tiết các đoạn trùng trước khi duyệt.",
        )
    return res


def _latest_of_others(sub):
    """Bài nộp mới nhất của từng SV khác (đã rút chữ) — so chéo bài trong hệ thống."""
    seen, out = set(), []
    qs = (
        Submission.objects.exclude(allocation=sub.allocation)
        .filter(check_status=Submission.Check.DONE)
        .select_related("allocation__topic")
        .order_by("allocation_id", "-version")
    )
    for o in qs:
        if o.allocation_id not in seen:
            seen.add(o.allocation_id)
            out.append(o)
    return out


def can_view_submission(user, sub):
    """SV chủ bài, GVHD, thành viên hội đồng của SV, người có quyền Bài nộp (Khoa)."""
    if can(user, "bai_nop"):
        return True
    st = getattr(user, "student", None)
    if st and sub.allocation.student_id == st.pk:
        return True
    lec = getattr(user, "lecturer", None)
    if not lec:
        return False
    if sub.allocation.topic and sub.allocation.topic.lecturer_id == lec.pk:
        return True
    d = Defense.objects.filter(allocation=sub.allocation).first()
    return bool(d and d.council.members.filter(lecturer=lec).exists())


def review_block_reason(sub, approve, comment):
    if sub.status != Submission.Status.PENDING:
        return "Bài này đã được duyệt hoặc đã yêu cầu sửa."
    if sub.allocation.submissions.filter(version__gt=sub.version).exists():
        return "Sinh viên đã nộp bản mới hơn — duyệt bản mới nhất."
    if not approve and not 5 <= len(comment) <= 2000:
        return "Yêu cầu sửa cần ghi nhận xét từ 5 đến 2.000 ký tự để sinh viên biết sửa gì."
    if approve and sub.check_status == Submission.Check.RUNNING and not check_is_stale(sub):
        return "Đang kiểm tra trùng nội dung — đợi kết quả rồi duyệt."
    high = max(sub.similarity or 0, sub.paraphrase or 0)
    if approve and high >= settings.PLAGIARISM_WARN and len(comment) < 5:
        return (
            f"Bài trùng {pct(high)} (từ {pct(settings.PLAGIARISM_WARN)} trở lên) — "
            "ghi nhận xét giải thích vì sao vẫn duyệt."
        )
    return None


def review(sub, user, approve, comment):
    with transaction.atomic():
        sub.status = Submission.Status.APPROVED if approve else Submission.Status.REJECTED
        sub.lecturer_comment = comment
        sub.reviewed_at = timezone.now()
        sub.save(update_fields=["status", "lecturer_comment", "reviewed_at"])
        AuditLog.objects.create(
            user=user,
            action="approve_thesis" if approve else "reject_thesis",
            entity="Submission",
            entity_id=sub.pk,
            detail={"version": sub.version, "comment": comment[:300]},
        )
    label = "đã DUYỆT" if approve else "YÊU CẦU SỬA"
    notify(
        sub.student.user,
        f"Giảng viên {label} báo cáo đồ án lần {sub.version}",
        (f"Nhận xét: {comment}\n" if comment else "")
        + ("Bạn đủ điều kiện ra hội đồng bảo vệ." if approve else "Sửa theo nhận xét rồi nộp lại ở mục Nộp bài."),
    )


# ---------------------------------------------------------------- hội đồng
def eligible_allocations(period):
    """SV đủ điều kiện bảo vệ: bài mới nhất đã được GVHD duyệt."""
    out = []
    qs = (
        Allocation.objects.filter(period=period, status=Allocation.Status.OFFICIAL, topic__isnull=False)
        .select_related("student__user", "topic__lecturer__user")
        .prefetch_related("submissions")
        .order_by("student__student_code")
    )
    for a in qs:
        last = max(a.submissions.all(), key=lambda s: s.version, default=None)
        if last and last.status == Submission.Status.APPROVED:
            out.append(a)
    return out


def assign_block_reason(council, allocation):
    if council.locked_at:
        return "Hội đồng đã chốt điểm."
    if Defense.objects.filter(allocation=allocation).exists():
        return f"{allocation.student} đã có trong một hội đồng."
    if allocation not in eligible_allocations(council.period):
        return f"Bài của {allocation.student} chưa được GVHD duyệt."
    if council.members.filter(lecturer_id=allocation.topic.lecturer_id).exists():
        return f"GVHD của {allocation.student} đang là thành viên hội đồng này — xếp sang hội đồng khác."
    return None


def add_defense(council, allocation):
    order = (council.defenses.aggregate(m=Max("order"))["m"] or 0) + 1
    return Defense.objects.create(council=council, allocation=allocation, order=order)


def remove_defense(defense):
    council = defense.council
    with transaction.atomic():
        defense.delete()
        for i, d in enumerate(council.defenses.order_by("order"), start=1):  # dồn thứ tự, khung giờ liền nhau
            if d.order != i:
                Defense.objects.filter(pk=d.pk).update(order=i)


def auto_assign(period):
    """Xếp mọi SV đủ điều kiện chưa có hội đồng: chia đều, tránh hội đồng có GVHD của SV, ưu tiên hội đồng
    đã có SV cùng GVHD (để chuyên môn gần nhau). Trả (số SV đã xếp, [SV không xếp được])."""
    councils = list(Council.objects.filter(period=period, locked_at__isnull=True).prefetch_related("members"))
    if not councils:
        return 0, []
    members = {c.pk: {m.lecturer_id for m in c.members.all()} for c in councils}
    load = {c.pk: c.defenses.count() for c in councils}
    advisors = {c.pk: set(c.defenses.values_list("allocation__topic__lecturer_id", flat=True)) for c in councils}
    placed, failed = 0, []
    todo = [a for a in eligible_allocations(period) if not Defense.objects.filter(allocation=a).exists()]
    with transaction.atomic():
        for a in sorted(todo, key=lambda a: a.topic.lecturer_id):
            ok = [c for c in councils if a.topic.lecturer_id not in members[c.pk]]
            if not ok:
                failed.append(a)
                continue
            c = min(ok, key=lambda c: (load[c.pk], a.topic.lecturer_id not in advisors[c.pk], c.pk))
            add_defense(c, a)
            load[c.pk] += 1
            advisors[c.pk].add(a.topic.lecturer_id)
            placed += 1
    return placed, failed


def publish_block_reasons(council):
    """Kiểm tra trước khi gửi lịch: đủ thành phần, không ai bị trùng lịch ở hội đồng khác cùng buổi."""
    why = []
    roles = list(council.members.values_list("role", flat=True))
    if len(roles) < 3:
        why.append("Hội đồng cần ít nhất 3 thành viên.")
    for r, label in ((CouncilMember.Role.CHAIR, "Chủ tịch"), (CouncilMember.Role.SECRETARY, "Thư ký")):
        if roles.count(r) != 1:
            why.append(f"Hội đồng cần đúng 1 {label}.")
    if not council.defenses.exists():
        why.append("Hội đồng chưa có sinh viên.")
    start, end = council.start_time, council.end_time()
    same_day = Council.objects.filter(date=council.date).exclude(pk=council.pk)
    for other in same_day:
        if other.start_time < end and start < other.end_time():
            both = set(council.members.values_list("lecturer_id", flat=True)) & set(
                other.members.values_list("lecturer_id", flat=True)
            )
            for m in council.members.filter(lecturer_id__in=both).select_related("lecturer__user"):
                why.append(f"{m.lecturer} trùng giờ với {other.name} ({other.start_time:%H:%M}).")
    return why


def publish_schedule(council, user):
    council.published_at = timezone.now()
    council.save(update_fields=["published_at"])
    AuditLog.objects.create(user=user, action="publish_council", entity="Council", entity_id=council.pk)
    where = f"{council.name}, phòng {council.room}, ngày {council.date:%d/%m/%Y}"
    for d in council.defenses.select_related("allocation__student__user", "allocation__topic"):
        notify(
            d.allocation.student.user,
            f"Lịch bảo vệ đồ án: {d.start:%H:%M} ngày {council.date:%d/%m/%Y}",
            f'{where}. Bạn bảo vệ thứ {d.order}, lúc {d.start:%H:%M}.\nĐề tài: "{d.allocation.topic.title}".',
        )
    roster = "\n".join(
        f"{d.order}. {d.start:%H:%M} {d.allocation.student}: {d.allocation.topic.title}"
        for d in council.defenses.select_related("allocation__student__user", "allocation__topic")
    )
    for m in council.members.select_related("lecturer__user"):
        notify(
            m.lecturer.user,
            f"Lịch hội đồng bảo vệ: {council.name} ngày {council.date:%d/%m/%Y}",
            f"Thầy/cô là {m.get_role_display()} của {where}, bắt đầu {council.start_time:%H:%M}.\n{roster}\n"
            "Chấm điểm ở mục Hội đồng của tôi.",
        )


def can_grade(member, defense):
    """GVHD không chấm SV mình hướng dẫn (điểm của GVHD đã thể hiện qua việc duyệt bài)."""
    return defense.allocation.topic.lecturer_id != member.lecturer_id


def final_score(defense, members=None):
    """Điểm hội đồng = trung bình điểm các thành viên được chấm SV này, làm tròn 0,1. None nếu còn thiếu điểm."""
    members = members if members is not None else list(defense.council.members.all())
    graders = [m for m in members if can_grade(m, defense)]
    scores = {g.member_id: g.score for g in defense.grades.all()}
    if not graders or any(m.pk not in scores for m in graders):
        return None
    avg = sum(scores[m.pk] for m in graders) / len(graders)
    return Decimal(avg).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def lock_block_reasons(council):
    why = []
    if not council.published_at:
        why.append("Chưa gửi lịch bảo vệ.")
    members = list(council.members.select_related("lecturer__user"))
    for d in council.defenses.select_related("allocation__student__user").prefetch_related("grades"):
        have = {g.member_id for g in d.grades.all()}
        missing = [str(m.lecturer) for m in members if can_grade(m, d) and m.pk not in have]
        if missing:
            why.append(f"{d.allocation.student}: còn thiếu điểm của {', '.join(missing)}.")
    return why


def lock_council(council, user):
    members = list(council.members.all())
    with transaction.atomic():
        for d in council.defenses.prefetch_related("grades"):
            d.final_score = final_score(d, members)
            d.save(update_fields=["final_score"])
        council.locked_at = timezone.now()
        council.save(update_fields=["locked_at"])
        AuditLog.objects.create(user=user, action="lock_council", entity="Council", entity_id=council.pk)
    for d in council.defenses.select_related("allocation__student__user"):
        notify(
            d.allocation.student.user,
            "Đã có điểm bảo vệ đồ án",
            f"{council.name} đã chốt điểm. Điểm hội đồng của bạn: {diem(d.final_score)}. Xem chi tiết ở mục Nộp bài.",
        )


def save_grade(member, defense, score, comment):
    Grade.objects.update_or_create(defense=defense, member=member, defaults={"score": score, "comment": comment})


def home_notice(user):
    """Thông báo giai đoạn nộp bài – bảo vệ cho trang chủ: {title, text, url, label} hoặc None."""
    from django.urls import reverse

    st = getattr(user, "student", None) if user.is_student else None
    if st:
        a = current_allocation(st)
        if not a:
            return None
        d = Defense.objects.filter(allocation=a).select_related("council").first()
        if d and d.council.locked_at:
            text = f"Điểm bảo vệ của bạn: {diem(d.final_score)}."
        elif d and d.council.published_at:
            text = f"Bảo vệ lúc {d.start:%H:%M} ngày {d.council.date:%d/%m/%Y}, phòng {d.council.room}."
        else:
            last = latest(a)
            text = (
                f"Bài nộp lần {last.version}: {last.get_status_display().lower()}." if last else "Bạn chưa nộp báo cáo."
            )
            if a.period.submit_deadline and not last:
                text += f" Hạn nộp {timezone.localtime(a.period.submit_deadline):%H:%M %d/%m/%Y}."
        return {"title": "Đồ án của bạn", "text": text, "url": reverse("student_thesis"), "label": "Nộp bài, bảo vệ"}
    lec = getattr(user, "lecturer", None) if user.is_lecturer else None
    if lec:
        waiting = sum(
            1
            for a in Allocation.objects.filter(topic__lecturer=lec, status=Allocation.Status.OFFICIAL).prefetch_related(
                "submissions"
            )
            if (s := max(a.submissions.all(), key=lambda x: x.version, default=None))
            and s.status == Submission.Status.PENDING
        )
        to_grade = CouncilMember.objects.filter(
            lecturer=lec, council__published_at__isnull=False, council__locked_at__isnull=True
        ).count()
        if not waiting and not to_grade:
            return None
        parts = ([f"{waiting} bài nộp chờ thầy/cô duyệt"] if waiting else []) + (
            [f"{to_grade} hội đồng đang chấm"] if to_grade else []
        )
        url = reverse("lecturer_advisees") if waiting else reverse("my_councils")
        return {"title": "Việc cần làm", "text": ", ".join(parts) + ".", "url": url, "label": "Mở"}
    return None
