"""Luật nghiệp vụ giai đoạn sau phân công: nộp bài, kiểm tra trùng, duyệt, hội đồng, chấm điểm."""

import gzip
import threading
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from django.conf import settings
from django.db import close_old_connections, transaction
from django.db.models import Max, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from accounts.notify import notify
from accounts.perms import can
from allocate.models import Allocation
from catalog.models import AdvisorRequest, AuditLog, Lecturer, RegistrationPeriod

from . import plagiarism
from .models import Council, CouncilMember, Defense, Deferral, Grade, Milestone, ProgressReport, Submission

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
    if is_deferred(allocation):
        return f"Đồ án đang bảo lưu: {allocation.deferral.reason}"
    dl = allocation.period.submit_deadline
    if dl and timezone.now() > dl:
        return f"Đã quá hạn nộp ({timezone.localtime(dl):%H:%M %d/%m/%Y}). Liên hệ Khoa nếu cần gia hạn."
    last = latest(allocation)
    if last and last.status == Submission.Status.APPROVED:
        return "Giảng viên hướng dẫn đã duyệt bài — không nộp thêm được."
    if hasattr(allocation, "defense") and allocation.defense.council.locked_at:
        return "Hội đồng đã chốt điểm."
    return None


def is_deferred(allocation):
    return Deferral.objects.filter(allocation=allocation).exists()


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
    _start_check_worker(sub.pk)


def _start_check_worker(pk):
    if getattr(settings, "THESIS_CHECK_BACKGROUND", True):
        # ponytail: luồng nền trong tiến trình web — đủ cho vài chục bài/ngày; nhiều hơn thì dùng hàng đợi (Celery)
        threading.Thread(target=_run_check_thread, args=(pk,), daemon=True).start()
    else:
        run_check(pk)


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
        others += reference_texts()
        res = plagiarism.check(text, others=others, topic=sub.allocation.topic)
        res["report"]["at"] = timezone.now().isoformat()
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
        figures = (
            f"Trùng nguyên văn {pct(res['similarity'])}, diễn đạt lại {pct(res['paraphrase'] or 0)} "
            f"(ngưỡng cảnh báo {pct(warn)})."
        )
        notify(
            sub.advisor.user,
            f"Cảnh báo trùng nội dung: bài của SV {sub.student.user.get_full_name()} (lần {sub.version})",
            f"{figures} Thầy/cô xem chi tiết các đoạn trùng trước khi duyệt.",
        )
        notify(
            sub.student.user,
            f"Bài nộp lần {sub.version} có tỉ lệ trùng cao",
            f"{figures} Xem các đoạn trùng ở mục Nộp bài, sửa và ghi nguồn trích dẫn rồi nộp lại.",
        )
    if getattr(settings, "THESIS_AI_REVIEW", True):  # cùng luồng nền: đã có sẵn chữ của bài
        run_ai_review(pk, text)
    return res


def run_ai_review(pk, text=None):
    """AI chấm sơ bộ (thesis/cham_so_bo.py) → Submission.ai_review. Lỗi không làm hỏng kiểm tra trùng."""
    from .cham_so_bo import grade

    sub = Submission.objects.select_related("allocation__topic__lecturer__user", "allocation__student__user").get(pk=pk)
    try:
        text = text if text is not None else read_text(sub) or plagiarism.extract_text(sub.report.path)
        result = grade(sub, text)
    except Exception as e:  # noqa: BLE001
        result = {"at": timezone.now().isoformat(), "error": str(e)[:300] or type(e).__name__}
    Submission.objects.filter(pk=pk).update(ai_review=result)
    return result


def start_ai_review(sub):
    """GV bấm "AI chấm lại": chạy nền (AI trả lời 10–60 giây), trang tự làm mới đến khi xong."""
    Submission.objects.filter(pk=sub.pk).update(ai_review={"running": timezone.now().isoformat()})
    _start_ai_review_worker(sub.pk)


def _start_ai_review_worker(pk):
    if getattr(settings, "THESIS_CHECK_BACKGROUND", True):
        threading.Thread(target=_ai_thread, args=(pk,), daemon=True).start()
    else:
        run_ai_review(pk)


def _ai_thread(pk):
    try:
        run_ai_review(pk)
    finally:
        close_old_connections()


def _ai_started_at(sub):
    review = sub.ai_review
    if not isinstance(review, dict) or "running" not in review:
        return None, False
    raw = review["running"]
    if not isinstance(raw, str):
        return None, True
    started = parse_datetime(raw)
    if started is None:
        return None, True
    if timezone.is_naive(started):
        started = timezone.make_aware(started, timezone.get_current_timezone())
    return started, True


def ai_is_stale(sub):
    """AI đang chạy quá ngưỡng, hoặc có dấu chạy nhưng thời gian hỏng."""
    started, has_running = _ai_started_at(sub)
    return has_running and (started is None or timezone.now() - started > timedelta(minutes=STALE_MINUTES))


def recover_stale_submission(sub):
    """Giành và chạy lại các việc nền bị treo của một bài nộp."""
    now = timezone.now()
    cutoff = now - timedelta(minutes=STALE_MINUTES)
    recovered = 0
    check_candidate = (
        sub.check_status == Submission.Check.RUNNING
        and sub.check_started_at is not None
        and sub.check_started_at < cutoff
    )
    if check_candidate:
        old_started = sub.check_started_at
        updated = Submission.objects.filter(
            pk=sub.pk,
            check_status=Submission.Check.RUNNING,
            check_started_at=old_started,
        ).update(check_started_at=now)
        if updated == 1:
            _start_check_worker(sub.pk)
            recovered += 1

    # Khi kiểm tra trùng đang chạy, luồng đó sẽ tự nối tiếp AI.
    if sub.check_status != Submission.Check.RUNNING and ai_is_stale(sub):
        old_review = sub.ai_review
        updated = Submission.objects.filter(pk=sub.pk, ai_review=old_review).update(
            ai_review={"running": now.isoformat()}
        )
        if updated == 1:
            _start_ai_review_worker(sub.pk)
            recovered += 1
    return recovered


def recover_stale_jobs():
    """Quét và phục hồi mọi việc nền có khả năng bị treo."""
    cutoff = timezone.now() - timedelta(minutes=STALE_MINUTES)
    candidates = Submission.objects.filter(
        Q(check_status=Submission.Check.RUNNING, check_started_at__lt=cutoff) | Q(ai_review__has_key="running")
    )
    return sum(recover_stale_submission(sub) for sub in candidates.iterator())


def reference_texts():
    """[(nhãn, chữ)] của tài liệu tham khảo có tệp PDF/DOCX — kho so trùng giống đồ án khoá trước.
    Chữ rút một lần, lưu cạnh tệp (.txt.gz)."""
    from catalog.models import Reference

    out = []
    for r in Reference.objects.exclude(file=""):
        if not r.file.name.lower().endswith((".pdf", ".docx")):
            continue
        cache = Path(r.file.path).with_suffix(".txt.gz")
        try:
            if not cache.exists():
                cache.write_bytes(gzip.compress(plagiarism.extract_text(r.file.path).encode("utf-8")))
            text = gzip.decompress(cache.read_bytes()).decode("utf-8")
        except Exception:  # tệp hỏng → bỏ qua, không làm hỏng cả lần kiểm tra
            continue
        if text.strip():
            out.append(({"title": r.title, "year": r.year, "who": "Tài liệu tham khảo", "kind": "reference"}, text))
    return out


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


def review_block_reason(sub, approve, comment, score=None):
    if approve and sub.allocation.period.advisor_weight and score is None:
        return f"Đợt này tính điểm GVHD ({sub.allocation.period.advisor_weight}% điểm tổng kết) — nhập điểm hướng dẫn."
    if score is not None and not 0 <= score <= 10:
        return "Điểm hướng dẫn từ 0 đến 10."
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


def review(sub, user, approve, comment, score=None):
    with transaction.atomic():
        sub.status = Submission.Status.APPROVED if approve else Submission.Status.REJECTED
        sub.lecturer_comment = comment
        sub.advisor_score = score if approve else None
        sub.reviewed_at = timezone.now()
        sub.save(update_fields=["status", "lecturer_comment", "advisor_score", "reviewed_at"])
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
        .exclude(deferral__isnull=False)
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


def schedule_conflict_reasons(
    defense_date,
    start_time,
    minutes_per_student,
    room,
    member_ids,
    defense_count=0,
    exclude_council_id=None,
):
    """Lỗi giao giờ/phòng/thành viên với các hội đồng khác; hội đồng rỗng vẫn chiếm một khung tối thiểu."""
    start = datetime.combine(defense_date, start_time)
    end = start + timedelta(minutes=max(defense_count, 1) * minutes_per_student)
    normalized_room = " ".join((room or "").split())
    member_ids = set(member_ids)
    why = []
    others = Council.objects.filter(date=defense_date).exclude(pk=exclude_council_id).prefetch_related("members")
    for other in others:
        other_start = datetime.combine(other.date, other.start_time)
        other_end = other_start + timedelta(minutes=max(other.defenses.count(), 1) * other.minutes_per_student)
        if not (start < other_end and other_start < end):
            continue
        other_room = " ".join((other.room or "").split())
        if normalized_room and normalized_room.casefold() == other_room.casefold():
            why.append(f"Phòng {normalized_room} trùng giờ với {other.name} ({other.start_time:%H:%M}).")
        both = member_ids & {member.lecturer_id for member in other.members.all()}
        for lecturer in Lecturer.objects.filter(pk__in=both).select_related("user"):
            why.append(f"{lecturer} trùng giờ với {other.name} ({other.start_time:%H:%M}).")
    return why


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
    why.extend(
        schedule_conflict_reasons(
            council.date,
            council.start_time,
            council.minutes_per_student,
            council.room,
            council.members.values_list("lecturer_id", flat=True),
            council.defenses.count(),
            council.pk,
        )
    )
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
        if council.period.advisor_weight and approved_submission(d.allocation) is None:
            why.append(f"{d.allocation.student}: chưa có điểm hướng dẫn của GVHD.")
    return why


def missing_grades(council):
    """Còn thành viên chưa chấm sinh viên nào.
    Dùng dữ liệu prefetch: members, defenses__grades, defenses__allocation__topic."""
    members = council.members.all()
    for d in council.defenses.all():
        have = {g.member_id for g in d.grades.all()}
        if any(can_grade(m, d) and m.pk not in have for m in members):
            return True
    return False


def councils_missing_grades(period, today=None):
    """Hội đồng đã gửi lịch, đã tới ngày bảo vệ, chưa chốt điểm và còn thiếu điểm thành viên."""
    today = today or timezone.localdate()
    qs = Council.objects.filter(
        period=period, published_at__isnull=False, locked_at__isnull=True, date__lte=today
    ).prefetch_related("members__lecturer__user", "defenses__grades", "defenses__allocation__topic")
    return [c for c in qs if missing_grades(c)]


def approved_submission(allocation):
    """Bài mới nhất đã duyệt CÓ điểm hướng dẫn (None nếu chưa có)."""
    s = allocation.submissions.filter(status=Submission.Status.APPROVED).order_by("-version").first()
    return s if s and s.advisor_score is not None else None


def total_score(defense, council_score):
    """Điểm tổng kết = w × điểm GVHD + (1 − w) × điểm hội đồng, w = trọng số của đợt (0 → chỉ điểm hội đồng)."""
    w = defense.council.period.advisor_weight
    if council_score is None:
        return None
    if not w:
        return council_score
    sub = approved_submission(defense.allocation)
    if sub is None:
        return None
    v = (Decimal(w) * sub.advisor_score + Decimal(100 - w) * council_score) / 100
    return v.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def lock_council(council, user):
    members = list(council.members.all())
    with transaction.atomic():
        for d in council.defenses.select_related("council__period", "allocation").prefetch_related("grades"):
            d.final_score = final_score(d, members)
            d.total_score = total_score(d, d.final_score)
            d.save(update_fields=["final_score", "total_score"])
        council.locked_at = timezone.now()
        council.save(update_fields=["locked_at"])
        AuditLog.objects.create(user=user, action="lock_council", entity="Council", entity_id=council.pk)
    for d in council.defenses.select_related("allocation__student__user"):
        notify(
            d.allocation.student.user,
            "Đã có điểm bảo vệ đồ án",
            f"{council.name} đã chốt điểm. Điểm hội đồng: {diem(d.final_score)}, điểm tổng kết: "
            f"{diem(d.total_score)}. Xem chi tiết ở mục Nộp bài.",
        )


def save_grade(member, defense, score, comment):
    Grade.objects.update_or_create(defense=defense, member=member, defaults={"score": score, "comment": comment})


def home_notice(user):
    """Thông báo giai đoạn thực hiện – bảo vệ cho trang chủ: {title, text, url, label} hoặc None."""
    if user.is_student and hasattr(user, "student"):
        return _student_notice(user.student)
    if user.is_lecturer and hasattr(user, "lecturer"):
        return _lecturer_notice(user.lecturer)
    return None


def _student_notice(st):
    from django.urls import reverse

    a = current_allocation(st)
    if not a:
        return _advisor_notice_student(st)
    card = {"title": "Đồ án của bạn", "url": reverse("student_thesis"), "label": "Nộp bài, bảo vệ"}
    if is_deferred(a):
        return {**card, "text": f"Đồ án đang bảo lưu: {a.deferral.reason}"}
    d = Defense.objects.filter(allocation=a).select_related("council").first()
    if d and d.council.locked_at:
        return {**card, "text": f"Điểm tổng kết đồ án: {diem(d.total_score)} (hội đồng {diem(d.final_score)})."}
    if d and d.council.published_at:
        return {**card, "text": f"Bảo vệ lúc {d.start:%H:%M} ngày {d.council.date:%d/%m/%Y}, phòng {d.council.room}."}
    last = latest(a)
    if last:
        return {**card, "text": f"Bài nộp lần {last.version}: {last.get_status_display().lower()}."}
    todo = [r for r in milestone_rows(a) if r["state"] in ("sap", "tre", "sua")]
    if todo:
        m = todo[0]
        verb = {"tre": "đã quá hạn", "sua": "cần bổ sung, hạn", "sap": "hạn"}[m["state"]]
        text = f"Mốc {m['m'].title} {verb} {timezone.localtime(m['m'].due_at):%d/%m/%Y}."
        return {**card, "text": text, "url": reverse("student_progress"), "label": "Tiến độ đồ án"}
    text = "Bạn chưa nộp báo cáo."
    if a.period.submit_deadline:
        text += f" Hạn nộp {timezone.localtime(a.period.submit_deadline):%H:%M %d/%m/%Y}."
    return {**card, "text": text}


def _advisor_notice_student(st):
    """Đợt "Đăng ký GVHD trước" đang nhận đăng ký mà SV chưa được GV nào đồng ý → nhắc ở trang chủ."""
    from django.urls import reverse

    period = (
        RegistrationPeriod.objects.filter(status=RegistrationPeriod.Status.OPEN, advisor_first=True)
        .order_by("-start_at")
        .first()
    )
    if not period or not period.is_accepting:
        return None
    if AdvisorRequest.objects.filter(student=st, period=period, status="ACCEPTED").exists():
        return None
    waiting = AdvisorRequest.objects.filter(student=st, period=period, status="PENDING").count()
    text = (
        f"Bạn đã xin {waiting} giảng viên, đang chờ trả lời."
        if waiting
        else "Đợt này cần xin giảng viên hướng dẫn trước khi chọn đề tài."
    )
    return {"title": "Đăng ký GVHD", "text": text, "url": reverse("student_advisors"), "label": "Đăng ký GVHD"}


def _lecturer_notice(lec):
    from django.urls import reverse

    allocs = Allocation.objects.filter(topic__lecturer=lec, status=Allocation.Status.OFFICIAL).prefetch_related(
        "submissions"
    )
    waiting = sum(
        1
        for a in allocs
        if (s := max(a.submissions.all(), key=lambda x: x.version, default=None))
        and s.status == Submission.Status.PENDING
    )
    progress = ProgressReport.objects.filter(
        allocation__topic__lecturer=lec, review=ProgressReport.Review.PENDING
    ).count()
    to_grade = CouncilMember.objects.filter(
        lecturer=lec, council__published_at__isnull=False, council__locked_at__isnull=True
    ).count()
    parts = (
        ([f"{waiting} bài nộp chờ thầy/cô duyệt"] if waiting else [])
        + ([f"{progress} báo cáo tiến độ chờ nhận xét"] if progress else [])
        + ([f"{to_grade} hội đồng đang chấm"] if to_grade else [])
    )
    asks = AdvisorRequest.objects.filter(
        lecturer=lec, status="PENDING", period__status=RegistrationPeriod.Status.OPEN
    ).count()
    if asks and not parts:
        return {
            "title": "Việc cần làm",
            "text": f"{asks} sinh viên xin thầy/cô hướng dẫn.",
            "url": reverse("lecturer_advisor_requests"),
            "label": "Trả lời",
        }
    parts += [f"{asks} sinh viên xin hướng dẫn"] if asks else []
    if not parts:
        return None
    url = reverse("lecturer_advisees") if waiting or progress else reverse("my_councils")
    return {"title": "Việc cần làm", "text": ", ".join(parts) + ".", "url": url, "label": "Mở"}


# ---------------------------------------------------------------- tiến độ
def milestone_rows(allocation, now=None, milestones=None, reports=None):
    """[{m, report, state}] các mốc của đợt cho một SV. state: ok | cho (đã nộp, chờ nhận xét) | sua (cần bổ sung)
    | tre (quá hạn chưa nộp) | sap (còn hạn).
    Trang nhiều SV truyền sẵn milestones (list) và reports ({mốc: báo cáo mới nhất} của SV) để khỏi truy vấn từng SV."""
    now = now or timezone.now()
    if reports is None:
        reports = {}
        for r in allocation.progress.filter(milestone__isnull=False).order_by("created_at"):
            reports[r.milestone_id] = r  # lần báo cáo mới nhất của mốc
    if milestones is None:
        milestones = Milestone.objects.filter(period=allocation.period_id)
    rows = []
    for m in milestones:
        r = reports.get(m.pk)
        if r is None:
            state = "tre" if now > m.due_at else "sap"
        else:
            state = {"OK": "ok", "REVISE": "sua"}.get(r.review, "cho")
        rows.append({"m": m, "report": r, "state": state})
    return rows


def period_progress(period, allocs):
    """{allocation_id: (milestone_rows, báo cáo gần nhất)} cho cả đợt — 2 truy vấn thay vì 2 truy vấn mỗi SV."""
    milestones = list(Milestone.objects.filter(period=period))
    by_alloc, last = {}, {}
    for r in ProgressReport.objects.filter(allocation__in=allocs).order_by("created_at"):
        if r.milestone_id:
            by_alloc.setdefault(r.allocation_id, {})[r.milestone_id] = r
        last[r.allocation_id] = r
    now = timezone.now()
    return {a.pk: (milestone_rows(a, now, milestones, by_alloc.get(a.pk, {})), last.get(a.pk)) for a in allocs}


def progress_block_reason(allocation):
    if allocation is None:
        return "Bạn chưa có đề tài chính thức — báo cáo tiến độ sau khi Khoa công bố kết quả phân công."
    if is_deferred(allocation):
        return f"Đồ án đang bảo lưu: {allocation.deferral.reason}"
    if Submission.objects.filter(allocation=allocation, status=Submission.Status.APPROVED).exists():
        return "Bài cuối đã được duyệt — không cần báo cáo tiến độ nữa."
    return None


def add_progress(allocation, user, data, file=None):
    rep = ProgressReport(
        allocation=allocation,
        milestone=data.get("milestone"),
        done=data["done"],
        next_plan=data.get("next_plan", ""),
        issues=data.get("issues", ""),
        percent=data["percent"],
    )
    if file:
        rep.file = file
    rep.save()
    AuditLog.objects.create(
        user=user, action="progress_report", entity="ProgressReport", entity_id=rep.pk, detail={"percent": rep.percent}
    )
    label = f"mốc {rep.milestone}" if rep.milestone else "cập nhật tiến độ"
    notify(
        allocation.topic.lecturer.user,
        f"SV {allocation.student.user.get_full_name()} gửi báo cáo tiến độ ({label}, {rep.percent}%)",
        f"Đã làm được: {rep.done[:500]}\n"
        + (f"Khó khăn: {rep.issues[:300]}\n" if rep.issues else "")
        + "Thầy/cô nhận xét ở mục Hướng dẫn đồ án.",
    )
    return rep


def review_progress(rep, user, ok, comment):
    rep.review = ProgressReport.Review.OK if ok else ProgressReport.Review.REVISE
    rep.lecturer_comment = comment
    rep.reviewed_at = timezone.now()
    rep.save(update_fields=["review", "lecturer_comment", "reviewed_at"])
    AuditLog.objects.create(
        user=user, action="review_progress", entity="ProgressReport", entity_id=rep.pk, detail={"review": rep.review}
    )
    notify(
        rep.allocation.student.user,
        f"GVHD nhận xét báo cáo tiến độ: {rep.get_review_display()}",
        (f"Nhận xét: {comment}\n" if comment else "") + "Xem ở mục Tiến độ đồ án.",
    )


def default_milestones(period):
    """3 mốc mẫu (đề cương, giữa kỳ, bản nháp) chia đều tới hạn nộp báo cáo (hoặc 90 ngày tới nếu chưa đặt hạn)."""
    end = period.submit_deadline or (timezone.now() + timezone.timedelta(days=90))
    start = max(timezone.now(), end - timezone.timedelta(days=90))
    span = end - start
    plan = [
        ("Đề cương đồ án", "Mục tiêu, phạm vi, công nghệ, kế hoạch theo tuần.", 0.2),
        ("Báo cáo giữa kỳ", "Phân tích thiết kế xong, bản chạy thử các chức năng chính.", 0.55),
        ("Bản nháp báo cáo", "Bản nháp quyển báo cáo để GVHD góp ý trước khi nộp chính thức.", 0.85),
    ]
    made = 0
    for title, desc, f in plan:
        if not Milestone.objects.filter(period=period, title=title).exists():
            day = timezone.localtime(start + span * f).replace(hour=23, minute=59, second=0, microsecond=0)
            Milestone.objects.create(period=period, title=title, description=desc, due_at=day)  # hạn = cuối ngày
            made += 1
    return made


def remind_progress(now=None, days=3):
    """Nhắc mốc: còn <= days ngày mà SV chưa báo cáo → nhắc SV; quá hạn chưa báo cáo → báo SV và GVHD.
    Mỗi lời nhắc chỉ gửi một lần (ghi dấu vào AuditLog). Trả số thư đã gửi."""
    now = now or timezone.now()
    sent = 0
    milestones = Milestone.objects.filter(due_at__lte=now + timezone.timedelta(days=days)).select_related("period")
    for m in milestones:
        allocs = (
            Allocation.objects.filter(period=m.period, status=Allocation.Status.OFFICIAL, topic__isnull=False)
            .exclude(deferral__isnull=False)
            .exclude(progress__milestone=m)
            .select_related("student__user", "topic__lecturer__user")
        )
        kind = "qua-han" if now > m.due_at else "sap-han"
        for a in allocs:
            key = f"{m.pk}-{a.pk}-{kind}"
            if AuditLog.objects.filter(action="nhac_moc", entity_id=key).exists():
                continue
            when = f"{timezone.localtime(m.due_at):%H:%M %d/%m/%Y}"
            if kind == "sap-han":
                notify(a.student.user, f"Sắp tới hạn mốc {m.title}", f"Hạn {when}. Gửi báo cáo ở mục Tiến độ đồ án.")
                sent += 1
            else:
                notify(a.student.user, f"Đã quá hạn mốc {m.title}", f"Hạn là {when}. Gửi báo cáo ở mục Tiến độ đồ án.")
                notify(
                    a.topic.lecturer.user,
                    f"SV {a.student.user.get_full_name()} chưa báo cáo mốc {m.title}",
                    f"Hạn là {when}. Xem ở mục Hướng dẫn đồ án.",
                )
                sent += 2
            AuditLog.objects.create(action="nhac_moc", entity="Milestone", entity_id=key)
    return sent


def reference_of(sub):
    from catalog.models import Reference

    return Reference.objects.filter(note__contains=f"[bai-nop:{sub.pk}]").first()


def submission_to_reference(sub, user):
    """Khoa chọn bài đã duyệt làm tài liệu tham khảo (như đồ án khoá trước): chép tệp báo cáo sang mục Tài liệu."""
    from django.core.files.base import ContentFile

    from catalog.models import Reference

    old = reference_of(sub)
    if old:
        return old
    a = sub.allocation
    ref = Reference(
        title=a.topic.title,
        authors=a.student.user.get_full_name(),
        year=a.period.start_at.year,
        kind=Reference.Kind.THESIS,
        note=f"Đồ án {a.period.name}, GVHD {a.topic.lecturer}. [bai-nop:{sub.pk}]",
        created_by=user,
    )
    with sub.report.open("rb") as f:
        ref.file.save(f"do-an-{a.student.student_code}-lan{sub.version}.pdf", ContentFile(f.read()), save=False)
    ref.save()
    ref.fields.set(a.topic.fields.all())
    AuditLog.objects.create(user=user, action="submission_to_reference", entity="Reference", entity_id=ref.pk)
    return ref


SCORE_BANDS = [
    ("Xuất sắc (9–10)", 9),
    ("Giỏi (8–8,9)", 8),
    ("Khá (7–7,9)", 7),
    ("Trung bình (5–6,9)", 5),
    ("Không đạt (<5)", 0),
]


def thesis_stats(period):
    """Số liệu sau phân công của một đợt cho trang Thống kê: nộp bài, duyệt, trùng, điểm, từng GVHD."""
    if period is None:
        return None
    allocs = list(
        Allocation.objects.filter(period=period, status=Allocation.Status.OFFICIAL, topic__isnull=False)
        .select_related("topic__lecturer__user")
        .prefetch_related("submissions")
    )
    if not allocs:
        return None
    deferred = set(Deferral.objects.filter(allocation__period=period).values_list("allocation_id", flat=True))
    count = {"none": 0, "PENDING": 0, "APPROVED": 0, "REJECTED": 0}
    per_lec, sims = {}, []
    for a in allocs:
        last = max(a.submissions.all(), key=lambda s: s.version, default=None)
        key = "none" if last is None else last.status
        if a.pk not in deferred:
            count[key] += 1
        if last and last.similarity is not None:
            sims.append(last.similarity)
        row = per_lec.setdefault(
            a.topic.lecturer_id, {"name": str(a.topic.lecturer), "n": 0, **dict.fromkeys(count, 0)}
        )
        row["n"] += 1
        row[key] += 1
    totals = [d.total_score for d in Defense.objects.filter(allocation__period=period, total_score__isnull=False)]
    bands = [
        [label, sum(1 for t in totals if t >= lo and (i == 0 or t < SCORE_BANDS[i - 1][1]))]
        for i, (label, lo) in enumerate(SCORE_BANDS)
    ]
    warn = settings.PLAGIARISM_WARN
    return {
        "n": len(allocs),
        "count": count,
        "deferred": len(deferred),
        "avg_sim": round(sum(sims) / len(sims), 1) if sims else None,
        "high_sim": sum(1 for x in sims if x >= warn),
        "bands": bands,
        "avg_score": (sum(totals) / len(totals)).quantize(Decimal("0.01")) if totals else None,
        "per_lecturer": sorted(per_lec.values(), key=lambda r: -r["n"]),
    }
