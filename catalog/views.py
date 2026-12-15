"""Màn hình nghiệp vụ cho Sinh viên và Giảng viên."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, F, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.notify import notify
from accounts.perms import can
from recommend.danh_gia import ratings_map
from recommend.models import Recommendation
from recommend.services import ensure_recommendations, refresh_student, score_preferences

from .forms import (
    LecturerProfileForm,
    PreferenceForm,
    RegistrationPeriodForm,
    StudentAboutForm,
    StudentContactForm,
    StudentInterestPickForm,
    StudentSkillFormSet,
    TopicForm,
    TopicPrerequisiteFormSet,
    TopicProposalForm,
    TopicSkillFormSet,
)
from .models import (
    ArchivedTopic,
    AuditLog,
    Field,
    Lecturer,
    Preference,
    RegistrationPeriod,
    Student,
    Topic,
    accepted_lecturer_ids,
)
from .quan_ly import related_references
from .services import (
    annotate_topics_nv1,
    check_topic_view_permission,
    filter_topics,
    get_student_match_score,
    get_student_recommendations_map,
    get_target_lecturer,
    get_topic_nv1_count,
    get_visible_topics,
    int_param,
    is_quota_locked,
    paginate_topics,
    remaining_capacity,
    save_lecturer_profile,
)
from .similarity import duplicate_pairs, improvement_advice, similar_archived, similar_open_topics, similar_to_text


def _student(request):
    if not getattr(request.user, "is_student", False) or not hasattr(request.user, "student"):
        raise PermissionDenied
    return request.user.student


def _lecturer(request):
    if not getattr(request.user, "is_lecturer", False) or not hasattr(request.user, "lecturer"):
        raise PermissionDenied
    return request.user.lecturer


def _open_period():
    """Đợt SV nộp nguyện vọng được NGAY LÚC NÀY (đang mở và trong hạn) — quyết định nút "Đăng ký" và việc lưu NV."""
    now = timezone.now()
    return (
        RegistrationPeriod.objects.filter(status=RegistrationPeriod.Status.OPEN, start_at__lte=now, end_at__gte=now)
        .order_by("-start_at")
        .first()
    )


def _current_open_period():
    """Đợt đang ghi trạng thái "mở" (kể cả đã quá hạn chót) — dùng để đếm chỗ / duyệt cho đúng đợt."""
    return RegistrationPeriod.objects.filter(status=RegistrationPeriod.Status.OPEN).order_by("-start_at").first()


# ---------------------------------------------------------------- sinh viên
@login_required
def student_profile(request):
    st = _student(request)
    contact = StudentContactForm(request.POST or None, student=st)
    about = StudentAboutForm(request.POST or None, instance=st)
    skills = StudentSkillFormSet(request.POST or None, instance=st, prefix="skills")
    interests = StudentInterestPickForm(request.POST or None, student=st)
    forms_ok = all([contact.is_valid(), about.is_valid(), skills.is_valid(), interests.is_valid()])
    if request.method == "POST" and forms_ok:
        with transaction.atomic():
            if "email" in request.POST:  # trang cũ không có ô liên hệ → không xoá trắng email/SĐT
                contact.save()
            about.save()
            skills.save()
            if "interest-shown" in request.POST:  # biểu mẫu có lưới lĩnh vực (ô ẩn interest-shown)
                interests.save()
            Student.objects.filter(pk=st.pk).update(
                profile_version=F("profile_version") + 1
            )  # điểm AI sẽ được tính lại
            Recommendation.objects.filter(student=st).delete()
            AuditLog.objects.create(user=request.user, action="update_profile", entity="Student", entity_id=st.pk)
        refresh_student(Student.objects.get(pk=st.pk))
        messages.success(request, "Đã lưu hồ sơ và tính lại đề tài gợi ý cho bạn.")
        return redirect("student_profile")
    return render(
        request,
        "catalog/student_profile.html",
        {
            "student": st,
            "contact_form": contact,
            "about_form": about,
            "skill_formset": skills,
            "interest_form": interests,
            **profile_completeness(st),
        },
    )


def profile_completeness(student):
    """Mức độ hoàn thiện hồ sơ: 4 mục (giới thiệu, kỹ năng, lĩnh vực quan tâm, điểm môn học) — mỗi mục 25%.
    `completeness` (0–100) và `completeness_items` [(nhãn, đã có?)] để hiển thị danh sách kiểm."""
    items = [
        ("Giới thiệu bản thân", bool(student.about.strip())),
        ("Kỹ năng và mức độ", student.skills.exists()),
        ("Lĩnh vực quan tâm", student.interests.exists()),
        ("Điểm các môn đã học", student.course_results.exists()),
    ]
    missing = ", ".join(label.lower() for label, ok in items if not ok)
    hint = f"Còn thiếu: {missing}. Bổ sung ở trang Hồ sơ năng lực để gợi ý chính xác hơn." if missing else ""
    return {"completeness": 25 * sum(ok for _, ok in items), "completeness_items": items, "completeness_hint": hint}


def _initial_preferences(request, student, period):
    """Giá trị ban đầu của form NV1–NV3: nguyện vọng đã lưu + đề tài truyền qua ?topic= vào ô trống đầu tiên."""
    initial = {f"nv{p.rank}": p.topic for p in Preference.objects.filter(student=student, period=period)}
    preset_topic_id = request.GET.get("topic") or request.GET.get("topic_id")
    if preset_topic_id and request.method == "GET":
        try:
            preset_topic = Topic.objects.get(Q(status=Topic.Status.OPEN) | Q(proposed_by=student), pk=preset_topic_id)
        except (Topic.DoesNotExist, ValueError):
            return initial
        if preset_topic not in initial.values():
            slot = next((f"nv{r}" for r in (1, 2, 3) if not initial.get(f"nv{r}")), None)
            if slot:
                initial[slot] = preset_topic
            else:
                messages.info(
                    request,
                    f"Bạn đã chọn đủ 3 nguyện vọng. Muốn đăng ký «{preset_topic.title}» thì thay vào một ô bên dưới.",
                )
    return initial


def _save_preferences(request, student, period, form, submit):
    """Ghi lại NV1–NV3 (xoá rồi tạo lại). Đề tài GV đã duyệt giữ nguyên trạng thái, lý do và nhận xét.
    submit=False → bản nháp (GV, thống kê, thuật toán không thấy); True → nộp chính thức."""
    with transaction.atomic():
        old = Preference.objects.filter(student=student, period=period)
        kept = {p.topic_id: (p.status, p.reject_reason, p.lecturer_note) for p in old}
        was_submitted = {p.topic_id for p in old if p.submitted}  # nộp lại cùng đề tài thì không báo GV lần nữa
        old.delete()
        for rank in (1, 2, 3):
            topic = form.cleaned_data.get(f"nv{rank}")
            if topic:
                status, reason, note = kept.get(topic.pk, (Preference.Status.PENDING, "", ""))
                Preference.objects.create(
                    student=student,
                    period=period,
                    topic=topic,
                    rank=rank,
                    status=status,
                    reject_reason=reason,
                    lecturer_note=note,
                    submitted=submit,
                    submitted_at=timezone.now() if submit else None,
                )
        AuditLog.objects.create(
            user=request.user,
            action="submit_preferences" if submit else "save_preferences_draft",
            entity="Preference",
            entity_id=student.pk,
            detail={f"nv{r}": getattr(form.cleaned_data.get(f"nv{r}"), "pk", None) for r in (1, 2, 3)},
        )
    if submit:
        _notify_new_preferences(student, period, was_submitted)
    score_preferences(student)


def _notify_new_preferences(student, period, skip_topics):
    """Thư báo GV: có SV vừa chọn đề tài của mình (chỉ đơn mới, đang chờ duyệt)."""
    news = Preference.objects.filter(student=student, period=period, status=Preference.Status.PENDING).exclude(
        topic_id__in=skip_topics
    )
    for p in news.select_related("topic__lecturer__user"):
        notify(
            p.topic.lecturer.user,
            f"SV {student.user.get_full_name()} chọn đề tài của thầy/cô (NV{p.rank})",
            f'Sinh viên {student} vừa nộp nguyện vọng {p.rank}: "{p.topic.title}".\n'
            "Thầy/cô vào mục Đề tài → Đăng ký để xem hồ sơ và Đồng ý / Từ chối.",
        )


@login_required
def student_preferences(request):
    """Nguyện vọng NV1–NV3. POST action: "draft" lưu nháp · "submit" (mặc định) nộp · "withdraw" rút về nháp."""
    st = _student(request)
    ensure_recommendations(st)
    period = _open_period()
    if period is None:
        return render(request, "catalog/student_preferences.html", _submitted_preferences(st))
    blocked = period.unmet_conditions(st)
    if blocked:  # chưa đạt điều kiện của đợt (GPA, nợ môn, học phí): không cho lưu / nộp / rút
        return render(
            request,
            "catalog/student_preferences.html",
            {**_submitted_preferences(st), "blocked": blocked, "blocked_period": period},
        )
    action = request.POST.get("action") or "submit"
    if request.method == "POST" and action == "withdraw":
        n = Preference.objects.filter(student=st, period=period).update(submitted=False, submitted_at=None)
        AuditLog.objects.create(user=request.user, action="withdraw_preferences", entity="Preference", entity_id=st.pk)
        messages.success(request, f"Đã rút {n} nguyện vọng về bản nháp — sửa xong nhớ nộp lại trước khi đợt đóng.")
        return redirect("student_preferences")
    lecturers = accepted_lecturer_ids(st, period)
    form = PreferenceForm(
        request.POST or None, initial=_initial_preferences(request, st, period), student=st, lecturers=lecturers
    )
    if request.method == "POST" and form.is_valid():
        submit = action != "draft"
        _save_preferences(request, st, period, form, submit)
        if submit:
            messages.success(request, "Đã lưu nguyện vọng và nộp chính thức.")
        else:
            messages.success(request, "Đã lưu nháp nguyện vọng — giảng viên chưa thấy cho tới khi bạn nộp chính thức.")
        return redirect("student_preferences")
    # bảng điểm mọi đề tài cho JS của trang (≈100 dòng): nạp kèm đề tài + GV, tránh 3 truy vấn mỗi dòng (N+1)
    scores = {
        r.topic_id: r
        for r in Recommendation.objects.filter(student=st)
        .select_related("topic__lecturer__user")
        .prefetch_related("topic__skills__skill", "topic__prerequisites__course", "topic__fields")
    }
    top5 = Recommendation.objects.filter(student=st, rank__isnull=False).select_related("topic").order_by("rank")
    top5 = list(top5[:5])
    stars = ratings_map(st)  # SV chấm 1–5 sao từng đề tài trong Top 5: nhãn thật cho RQ1
    for r in top5:
        r.my_stars = stars.get(r.topic_id)
    # khối "Kiểm tra điều kiện" khi SV đổi lựa chọn: đúng luật như sau khi lưu (trước đây JS ghi cứng "Phù hợp")
    # ponytail: 2 truy vấn mỗi đề tài (chỗ còn, đang giữ) — gom theo lô nếu danh mục vài trăm đề tài
    topic_checks = {
        tid: _checklist(st, r.topic, remaining_capacity(r.topic, period), period) for tid, r in scores.items()
    }
    context = {
        "period": period,
        "form": form,
        "top5": top5,
        "scores": scores,
        "topic_checks": topic_checks,
        "advisor_gate": None if lecturers is None else len(lecturers),
    }
    return render(request, "catalog/student_preferences.html", {**context, **_preference_rows(st, period, scores)})


def _preference_rows(student, period, scores):
    """Nguyện vọng đã lưu của đợt: `pref_rows` (rank, pref, rec, eligibility, remaining = chỗ còn của đề tài),
    `is_submitted` (đã nộp chính thức hết chưa), `submitted_at` (lần nộp gần nhất)."""
    prefs = list(
        Preference.objects.filter(student=student, period=period)
        .select_related("topic__lecturer__user")
        .prefetch_related("topic__skills__skill", "topic__prerequisites__course")
        .order_by("rank")
    )
    rows = [
        {
            "rank": p.rank,
            "pref": p,
            "rec": scores.get(p.topic_id),
            "eligibility": _eligibility(student, p.topic),
            "remaining": remaining_capacity(p.topic, period),
            "held": p.status == Preference.Status.ACCEPTED,
            "checklist": _checklist(student, p.topic, remaining_capacity(p.topic, period), period),
        }
        for p in prefs
    ]
    return {
        "pref_rows": rows,
        "is_submitted": bool(prefs) and all(p.submitted for p in prefs),
        "submitted_at": max((p.submitted_at for p in prefs if p.submitted_at), default=None),
    }


def _submitted_preferences(student):
    """Không có đợt đang mở: cho SV xem lại nguyện vọng đã nộp ở đợt gần nhất (chỉ đọc) thay vì trang trống."""
    last = Preference.objects.filter(student=student).select_related("period").order_by("-period__start_at").first()
    if last is None:
        return {"period": None, "last_period": None, "submitted": []}
    scores = {r.topic_id: r for r in Recommendation.objects.filter(student=student)}
    prefs = (
        Preference.objects.filter(student=student, period=last.period)
        .select_related("topic__lecturer__user")
        .order_by("rank")
    )
    submitted = [{"pref": p, "rec": scores.get(p.topic_id)} for p in prefs]
    return {"period": None, "last_period": last.period, "submitted": submitted}


@login_required
def student_propose(request):
    """SV tự đề xuất đề tài cho một GV (UC đề xuất đề tài).

    Đề xuất = đề tài Nháp sức chứa 1 (chỉ SV đó, GV được đề xuất và Khoa thấy) + đưa vào ô nguyện vọng trống đầu tiên.
    GV duyệt như mọi nguyện vọng (Đồng ý / Từ chối có lý do), thuật toán phân công coi như NV bình thường.
    Mỗi lúc chỉ 1 đề xuất chưa bị từ chối; trước khi gửi, máy so độ gần nghĩa với đề tài đang mở và khoá trước."""
    st = _student(request)
    period = _open_period()
    mine = list(Topic.objects.filter(proposed_by=st).select_related("lecturer__user").prefetch_related("fields"))
    prefs = {p.topic_id: p for p in Preference.objects.filter(student=st, topic__in=mine)}
    rows = [{"topic": t, "pref": prefs.get(t.pk)} for t in sorted(mine, key=lambda t: -t.pk)]
    active = next((r for r in rows if not (r["pref"] and r["pref"].status == Preference.Status.REJECTED)), None)
    blocked = period.unmet_conditions(st) if period else []
    if request.method == "POST" and request.POST.get("action") == "huy":
        return _withdraw_proposal(request, st, period)
    lecturers = accepted_lecturer_ids(st, period)
    if lecturers is not None and not lecturers:  # đợt "Đăng ký GVHD trước" mà chưa GV nào nhận
        blocked = blocked + ["Đợt này cần được giảng viên đồng ý hướng dẫn trước (mục Đăng ký GVHD)"]
    form = (
        TopicProposalForm(request.POST or None, lecturers=lecturers) if period and not blocked and not active else None
    )
    ctx = {"period": period, "rows": rows, "active": active, "blocked": blocked, "form": form}
    if request.method == "POST" and form is not None and form.is_valid():
        if not request.POST.get("xac_nhan") and getattr(settings, "RECOMMEND_SEMANTIC", True):
            d = form.cleaned_data
            warn = similar_to_text(
                d["title"],
                d["description"],
                Topic.objects.filter(status=Topic.Status.OPEN).select_related("lecturer__user"),
                ArchivedTopic.objects.all(),
            )
            if warn["open"] or warn["archived"]:  # cho SV xem trước, sửa hướng hoặc bấm "Vẫn gửi"
                return render(request, "catalog/student_propose.html", {**ctx, "warn": warn})
        _create_proposal(request, st, period, form)
        return redirect("student_propose")
    return render(request, "catalog/student_propose.html", ctx)


def _create_proposal(request, student, period, form):
    with transaction.atomic():
        topic = form.save(commit=False)
        topic.capacity, topic.status, topic.proposed_by, topic.min_gpa = 1, Topic.Status.DRAFT, student, 0
        topic.save()
        form.save_m2m()
        existing = list(Preference.objects.filter(student=student, period=period))
        rank = next((r for r in (1, 2, 3) if r not in {p.rank for p in existing}), None)
        submitted = all(p.submitted for p in existing)  # cùng trạng thái với các NV còn lại: đã nộp hoặc nháp
        if rank:
            Preference.objects.create(
                student=student,
                period=period,
                topic=topic,
                rank=rank,
                submitted=submitted,
                submitted_at=timezone.now() if submitted else None,
            )
        AuditLog.objects.create(
            user=request.user,
            action="propose_topic",
            entity="Topic",
            entity_id=topic.pk,
            detail={"title": topic.title, "lecturer_id": topic.lecturer_id, "rank": rank},
        )
    if rank and submitted:
        notify(
            topic.lecturer.user,
            f"SV {student.user.get_full_name()} đề xuất đề tài với thầy/cô (NV{rank})",
            f'Sinh viên {student} đề xuất đề tài "{topic.title}" và chọn thầy/cô hướng dẫn.\n'
            "Thầy/cô vào mục Đề tài → Đăng ký để xem mô tả, độ trùng với khoá trước và Đồng ý / Từ chối.",
        )
        messages.success(request, f"Đã gửi đề xuất tới {topic.lecturer} — đề tài nằm ở NV{rank}, chờ giảng viên duyệt.")
    elif rank:
        messages.success(
            request, f"Đã lưu đề xuất vào NV{rank} (bản nháp). Nộp chính thức ở trang Nguyện vọng để giảng viên thấy."
        )
    else:
        messages.warning(
            request, "Bạn đã đủ 3 nguyện vọng. Vào trang Nguyện vọng, thay một ô bằng đề tài vừa đề xuất rồi nộp."
        )
    return topic


def _withdraw_proposal(request, student, period):
    topic = get_object_or_404(Topic, pk=int_param(request.POST.get("topic_id")) or 0, proposed_by=student)
    from allocate.models import Allocation

    if period is None:
        messages.error(request, "Đợt đăng ký đã đóng — không rút đề xuất được nữa.")
    elif Preference.objects.filter(topic=topic, status=Preference.Status.ACCEPTED).exists() or (
        Allocation.objects.filter(topic=topic).exists()
    ):
        messages.error(request, "Giảng viên đã đồng ý đề xuất này — muốn đổi, liên hệ giảng viên hoặc Khoa.")
    else:
        AuditLog.objects.create(
            user=request.user,
            action="withdraw_proposal",
            entity="Topic",
            entity_id=topic.pk,
            detail={"title": topic.title},
        )
        topic.delete()
        messages.success(request, f'Đã rút đề xuất "{topic.title}".')
    return redirect("student_propose")


# ---------------------------------------------------------------- giảng viên
@login_required
def lecturer_topics(request):
    lec = _lecturer(request)
    topics = (
        lec.topics.prefetch_related("fields")
        .annotate(n_registered=Count("preference", filter=Q(preference__submitted=True)))  # chỉ NV đã nộp
        .order_by("title")
    )
    return render(request, "catalog/lecturer_topics.html", {"lecturer": lec, "topics": topics})


def _delete_topic(request, topic):
    """GV xoá đề tài khi chưa có ai đăng ký / được xếp — có rồi thì chỉ đóng đề tài (giữ lịch sử)."""
    from allocate.models import Allocation

    if Preference.objects.filter(topic=topic).exists() or Allocation.objects.filter(topic=topic).exists():
        messages.error(request, "Đề tài đã có sinh viên đăng ký hoặc được xếp — chuyển trạng thái Đã đóng thay vì xoá.")
        return redirect("lecturer_topic_edit", pk=topic.pk)
    AuditLog.objects.create(
        user=request.user, action="delete_topic", entity="Topic", entity_id=topic.pk, detail={"title": topic.title}
    )
    topic.delete()
    Recommendation.objects.filter(topic_id=topic.pk).delete()
    messages.success(request, f'Đã xoá đề tài "{topic.title}".')
    return redirect("lecturer_topics")


@login_required
def lecturer_topic_edit(request, pk=None):
    lec = _lecturer(request)
    topic = get_object_or_404(Topic, pk=pk, lecturer=lec) if pk else Topic(lecturer=lec)
    if request.method == "POST" and request.POST.get("action") == "xoa" and topic.pk:
        return _delete_topic(request, topic)
    form = TopicForm(request.POST or None, instance=topic)
    skills = TopicSkillFormSet(request.POST or None, instance=topic, prefix="skills")
    # Môn tiên quyết là phần tuỳ chọn của form: chỉ xử lý khi trang gửi kèm (có management form)
    prereq_data = request.POST if "prereqs-TOTAL_FORMS" in request.POST else None
    prereqs = TopicPrerequisiteFormSet(prereq_data, instance=topic, prefix="prereqs")
    prereqs_ok = prereq_data is None or prereqs.is_valid()
    if request.method == "POST" and form.is_valid() and skills.is_valid() and prereqs_ok:
        with transaction.atomic():
            t = form.save(commit=False)
            t.lecturer = lec
            if t.pk:
                t.version += 1  # vector ngữ nghĩa và điểm AI của đề tài sẽ được tính lại
            t.save()
            form.save_m2m()
            skills.instance = t
            skills.save()
            if prereq_data is not None:
                prereqs.instance = t
                prereqs.save()
            AuditLog.objects.create(user=request.user, action="save_topic", entity="Topic", entity_id=t.pk)
            # Đề tài mới/sửa đổi điểm của mọi SV → xoá gợi ý cũ; ensure_recommendations tính lại M1–M4 khi SV mở trang.
            # ponytail: xoá toàn bộ (≈100 SV × 50 đề tài); dữ liệu lớn thì chỉ xoá SV bị ảnh hưởng + tính nền.
            Recommendation.objects.all().delete()
        messages.success(request, "Đã lưu đề tài.")
        return redirect("lecturer_topics")
    dup, archive = _topic_advisory(topic) if topic.pk else (None, None)
    return render(
        request,
        "catalog/lecturer_topic_form.html",
        {
            "form": form,
            "skill_formset": skills,
            "prereq_formset": prereqs,
            "topic": topic,
            "similar_topics": dup,
            "archive_advice": archive,
        },
    )


def _topic_advisory(topic):
    """(danh sách đề tài đang mở gần trùng, tư vấn cải tiến so với khoá trước) — rỗng khi tắt mô hình ngữ nghĩa."""
    if not getattr(settings, "RECOMMEND_SEMANTIC", True):
        return [], None
    others = Topic.objects.filter(status=Topic.Status.OPEN).exclude(pk=topic.pk).select_related("lecturer__user")
    dup = similar_open_topics(topic, others)
    archive = improvement_advice(topic, similar_archived(topic, ArchivedTopic.objects.all()))
    return dup, archive


def _review_blocked(pref, topic, new_status):
    """Lý do không cho GV đổi trạng thái duyệt; None nếu được.
    Chặn ở máy chủ (không chỉ giao diện), cùng luật với allocate.services.manual_assign."""
    if not pref.submitted:  # nháp: SV chưa nộp chính thức thì GV chưa duyệt
        return "Nguyện vọng này sinh viên chưa nộp chính thức."
    if pref.period.status == RegistrationPeriod.Status.PUBLISHED:  # đổi lúc này sẽ lệch với kết quả đã công bố
        return "Khoa đã công bố kết quả phân công của đợt này — không đổi được trạng thái duyệt."
    if new_status != Preference.Status.ACCEPTED or pref.status == Preference.Status.ACCEPTED:
        return None
    # "đã đồng ý" = đang giữ một chỗ của đề tài (SV thấy "Giảng viên đã đồng ý"),
    # kể cả lúc SV rút về nháp để sửa NV khác
    # → không đồng ý quá sức chứa đề tài / chỉ tiêu GV.
    # ponytail: đếm rồi ghi không khoá dòng — 2 lần bấm đồng thời có thể lọt 1 chỗ; cần chặt thì khoá theo đề tài
    accepted = Preference.objects.filter(period=pref.period, status=Preference.Status.ACCEPTED)
    if accepted.filter(topic=topic).count() >= topic.capacity:
        return f"Đề tài đã đủ {topic.capacity} sinh viên được đồng ý — từ chối bớt hoặc tăng sức chứa trước."
    lec = topic.lecturer
    if accepted.filter(topic__lecturer=lec).count() >= lec.max_students:
        return f"Bạn đã đồng ý đủ chỉ tiêu {lec.max_students} sinh viên trong đợt."
    return None


def _handle_preference_action(request, topic):
    """Cập nhật trạng thái duyệt nguyện vọng (Đồng ý / Từ chối) và ghi AuditLog.

    Quy tắc chuyển đổi trạng thái:
        status(p) = ACCEPTED  nếu action in {ACCEPT, ĐỒNG Ý}
        status(p) = REJECTED  nếu action in {REJECT, TỪ CHỐI}
    Ghi vết kiểm toán:
        AuditLog(user, action, entity='Preference', entity_id=p.id)
    """
    pref_id = int_param(request.POST.get("preference_id") or request.POST.get("pref_id"))  # chữ / rỗng → None
    student_id = int_param(request.POST.get("student_id"))
    if pref_id:
        pref = get_object_or_404(Preference, pk=pref_id, topic=topic)
    elif student_id:
        pref = get_object_or_404(Preference, student_id=student_id, topic=topic)
    else:
        messages.error(request, "Thiếu thông tin nguyện vọng.")
        return redirect("lecturer_registrations", pk=topic.pk)

    action_clean = (request.POST.get("action") or request.POST.get("status") or "").strip().upper().replace(" ", "_")
    reason = ""
    if action_clean in ("ACCEPT", "ACCEPTED", "DONG_Y", "APPROVE", "ĐỒNG_Ý"):
        new_status = Preference.Status.ACCEPTED
        log_action = "accept_registration"
    elif action_clean in ("REJECT", "REJECTED", "TU_CHOI", "TỪ_CHỐI"):
        new_status = Preference.Status.REJECTED
        log_action = "reject_registration"
        reason = (request.POST.get("reason") or "").strip()
        if not 5 <= len(reason) <= 500:  # GV phải ghi lý do để SV biết và Khoa truy vết khi khiếu nại
            messages.error(request, "Lý do từ chối cần từ 5 đến 500 ký tự.")
            return redirect("lecturer_registrations", pk=topic.pk)
    else:
        messages.error(request, "Thao tác không hợp lệ.")
        return redirect("lecturer_registrations", pk=topic.pk)

    blocked = _review_blocked(pref, topic, new_status)
    if blocked:
        messages.error(request, blocked)
        return redirect("lecturer_registrations", pk=topic.pk)

    note = (request.POST.get("note") or "").strip()[:1000]  # nhận xét GV (tuỳ chọn), SV xem sau khi đã duyệt
    with transaction.atomic():
        pref.status = new_status
        pref.reject_reason = reason if new_status == Preference.Status.REJECTED else ""
        if note:
            pref.lecturer_note = note
        pref.save(update_fields=["status", "reject_reason", "lecturer_note"])
        AuditLog.objects.create(
            user=request.user,
            action=log_action,
            entity="Preference",
            entity_id=str(pref.pk),
            detail={
                "status": new_status,
                "student_id": pref.student_id,
                "topic_id": topic.pk,
                "rank": pref.rank,
                "reason": pref.reject_reason,
            },
        )

    label = "đồng ý" if new_status == Preference.Status.ACCEPTED else "từ chối"
    extra = f"Lý do: {pref.reject_reason}\n" if pref.reject_reason else ""
    extra += f"Nhận xét của giảng viên: {pref.lecturer_note}\n" if pref.lecturer_note else ""
    notify(
        pref.student.user,
        f"Giảng viên đã {label} NV{pref.rank} của bạn",
        f'Giảng viên {topic.lecturer} đã {label} nguyện vọng {pref.rank}: "{topic.title}".\n{extra}'
        "Xem chi tiết ở mục Nguyện vọng.",
    )
    reason_txt = f" Lý do: {pref.reject_reason}" if pref.reject_reason else ""  # list mặc định chỉ hiện Chờ duyệt
    messages.success(request, f"Đã {label} nguyện vọng của sinh viên {pref.student}.{reason_txt}")
    return redirect("lecturer_registrations", pk=topic.pk)


@login_required
def lecturer_registrations(request, pk):
    """Màn hình danh sách sinh viên đăng ký đề tài của giảng viên [UC12].

    Quyền truy cập:
        Chỉ GV sở hữu đề tài (topic.lecturer == request.user.lecturer) được xem và duyệt.
        Người khác sẽ nhận PermissionDenied (HTTP 403).
    """
    lec = _lecturer(request)
    topic = get_object_or_404(Topic, pk=pk)
    if topic.lecturer != lec:
        raise PermissionDenied

    if request.method == "POST":
        return _handle_preference_action(request, topic)

    prefs = (
        Preference.objects.filter(topic=topic, submitted=True)
        .select_related("student__user", "period")
        .order_by("rank", "created_at")
    )
    for p in prefs:
        ensure_recommendations(p.student)
    scores = {r.student_id: r for r in Recommendation.objects.filter(topic=topic)}
    left = remaining_capacity(topic, _current_open_period())
    rows = [
        {
            "pref": p,
            "rec": scores.get(p.student_id),
            "eligibility": _eligibility(p.student, topic),
            "checklist": _checklist(p.student, topic, left, _current_open_period()),
        }
        for p in prefs
    ]
    return render(request, "catalog/lecturer_registrations.html", {"topic": topic, "rows": rows})


@login_required
def lecturer_profile(request, pk=None):
    """Màn hình cập nhật chuyên môn và chỉ tiêu của giảng viên [UC09].

    Quy tắc nghiệp vụ:
        - Giảng viên chỉ sửa hồ sơ của chính mình; chỉ tiêu bị khoá nếu đợt đã đóng.
        - Cán bộ Khoa có thể sửa hồ sơ của bất kỳ GV nào và có thể sửa chỉ tiêu khi đợt đã đóng.
    """
    lec = get_target_lecturer(
        request.user,
        pk=pk,
        lecturer_id_param=request.GET.get("lecturer_id") or request.GET.get("pk"),
    )
    locked = is_quota_locked(lecturer=lec)
    is_admin = bool(getattr(request.user, "is_faculty_admin", False))

    form = LecturerProfileForm(
        request.POST or None,
        instance=lec,
        is_locked=locked,
        is_faculty_admin=is_admin,
    )
    if request.method == "POST" and form.is_valid():
        saved_lec = save_lecturer_profile(
            lecturer=lec,
            form=form,
            user=request.user,
            is_locked=locked,
            is_faculty_admin=is_admin,
        )
        messages.success(request, "Đã cập nhật hồ sơ giảng viên thành công.")
        if pk:
            return redirect("lecturer_profile_detail", pk=saved_lec.pk)
        if request.GET.get("lecturer_id"):
            return redirect(f"/ho-so-giang-vien/?lecturer_id={saved_lec.pk}")
        return redirect("lecturer_profile")

    lecturers_list = (
        Lecturer.objects.select_related("user").order_by("user__last_name", "user__first_name") if is_admin else None
    )
    return render(
        request,
        "catalog/lecturer_profile.html",
        {
            "lecturer": lec,
            "form": form,
            "is_locked": locked,
            "is_faculty_admin": is_admin,
            "lecturers_list": lecturers_list,
            **lecturer_load_stats(lec),
        },
    )


# ---------------------------------------------------------------- tra cứu đề tài
def topic_list(request):
    """Xem danh sách đề tài tốt nghiệp có bộ lọc (lĩnh vực, giảng viên, độ khó, tìm kiếm tên) và phân trang."""
    field_id = int_param(request.GET.get("field") or request.GET.get("field_id") or request.GET.get("linh_vuc"))
    lecturer_id = int_param(request.GET.get("lecturer") or request.GET.get("lecturer_id") or request.GET.get("gv"))
    difficulty = int_param(request.GET.get("difficulty") or request.GET.get("do_kho"))
    query = (
        request.GET.get("q")
        or request.GET.get("search")
        or request.GET.get("keyword")
        or request.GET.get("name")
        or request.GET.get("ten")
        or request.GET.get("title")
    )
    page_num = request.GET.get("page") or request.GET.get("p") or 1  # Paginator.get_page tự xử lý giá trị bậy
    per_page = int_param(request.GET.get("per_page"), 10, lo=1, hi=50)

    visible_qs = get_visible_topics()
    filtered_qs = filter_topics(
        visible_qs, field_id=field_id, lecturer_id=lecturer_id, difficulty=difficulty, query=query
    )

    student = None
    scores_map = {}
    is_student_user = (
        request.user.is_authenticated
        and getattr(request.user, "is_student", False)
        and hasattr(request.user, "student")
    )
    if is_student_user:
        student = request.user.student
        ensure_recommendations(student)
        scores_map = get_student_recommendations_map(student)
    tab, tab_counts, filtered_qs = _eligibility_tab(request, student, filtered_qs)
    annotated_qs = _sort_topics(request, student, annotate_topics_nv1(filtered_qs))
    page_obj = paginate_topics(annotated_qs, page_number=page_num, per_page=per_page)

    for topic in page_obj:
        topic.recommendation = scores_map.get(topic.id)
        topic.match_score = topic.recommendation.final_score if topic.recommendation else None
        topic.ineligible_reason = _ineligible_reason(student, topic)
        topic.eligibility = _eligibility(student, topic)
        topic.remaining = remaining_capacity(topic, _current_open_period())

    get_params = request.GET.copy()
    get_params.pop("page", None)
    get_params.pop("p", None)
    querystring = get_params.urlencode()

    context = {
        "page_obj": page_obj,
        "topics": page_obj,
        "fields": Field.objects.all().order_by("name"),
        "lecturers": Lecturer.objects.select_related("user").all().order_by("user__last_name", "user__first_name"),
        "difficulties": Topic.Difficulty.choices,
        "selected_field": str(field_id) if field_id else "",
        "selected_lecturer": str(lecturer_id) if lecturer_id else "",
        "selected_difficulty": str(difficulty) if difficulty else "",
        "search_query": query.strip() if query else "",
        "querystring": querystring,
        "is_student": student is not None,
        "student": student,
        "open_period": _open_period(),
        "tab": tab,
        "tab_counts": tab_counts,
        "sort": request.GET.get("sort") or "",
    }
    return render(request, "catalog/topic_list.html", context)


def _eligibility_tab(request, student, qs):
    """Tab Đủ / Chưa đủ điều kiện (chỉ với SV): ?dk=1 hoặc ?dk=0. Trả (tab, số đếm từng tab, queryset đã lọc)."""
    if student is None:
        return "", {}, qs
    from recommend.engine import Profile

    from .models import TopicPrerequisite, TopicSkill

    # Cùng luật với recommend.engine.eligible() nhưng đọc từng cột (values_list) thay vì dựng ~300 đề tài kèm kỹ năng,
    # môn tiên quyết: trang Danh sách đề tài nhẹ đi nhiều (đo 15/12, 500 người online: trang nặng nhất của SV).
    p = Profile(student)
    ok = {pk: p.gpa >= float(min_gpa) for pk, min_gpa in qs.values_list("pk", "min_gpa")}
    for tid, course, score in TopicPrerequisite.objects.filter(topic__in=qs).values_list(
        "topic_id", "course_id", "min_score"
    ):
        if p.courses.get(course, 0) < float(score):
            ok[tid] = False
    for tid, skill, level in TopicSkill.objects.filter(topic__in=qs, is_mandatory=True).values_list(
        "topic_id", "skill_id", "required_level"
    ):
        if p.skills.get(skill, 0) < level:
            ok[tid] = False
    ok_ids = [pk for pk, yes in ok.items() if yes]
    counts = {"all": len(ok), "ok": len(ok_ids)}
    counts["no"] = counts["all"] - counts["ok"]
    tab = request.GET.get("dk", "")
    if tab == "1":
        qs = qs.filter(pk__in=ok_ids)
    elif tab == "0":
        qs = qs.exclude(pk__in=ok_ids)
    return tab, counts, qs


TOPIC_SORTS = {"title": "title", "difficulty": "difficulty", "capacity": "-capacity", "nv1": "-nv1_count"}


def _sort_topics(request, student, qs):
    """?sort=score (điểm phù hợp của SV, cao trước) | title | difficulty | capacity | nv1. Mặc định giữ thứ tự cũ."""
    key = request.GET.get("sort") or ""
    if key == "score" and student is not None:
        from django.db.models import OuterRef, Subquery

        score = Recommendation.objects.filter(student=student, topic=OuterRef("pk")).values("final_score")[:1]
        return qs.annotate(match=Subquery(score)).order_by(F("match").desc(nulls_last=True), "title")
    if key in TOPIC_SORTS:
        return qs.order_by(TOPIC_SORTS[key], "title")
    return qs


def _eligibility(student, topic):
    """Danh sách điều kiện bắt buộc (eligibility_reasons) cho SV đang xem; [] nếu không phải SV."""
    if student is None:
        return []
    from recommend.engine import Profile, eligibility_reasons

    if not hasattr(student, "_profile"):
        student._profile = Profile(student)
    return eligibility_reasons(student._profile, topic)


def _checklist(student, topic, remaining=None, period=None):
    """Khối "Kiểm tra điều kiện" 4 mục (recommend.engine.condition_checklist) cho SV; [] nếu không phải SV.
    `remaining` = chỗ còn của đề tài (đã trừ cả chỗ SV này đang giữ) → nếu chính SV đã được nhận vào đề tài
    (trong đợt `period` nếu có) thì mục chỉ tiêu báo "Giảng viên đã đồng ý", không báo "Hết chỗ"."""
    if student is None:
        return []
    from recommend.engine import Profile, condition_checklist

    if not hasattr(student, "_profile"):
        student._profile = Profile(student)
    held = Preference.objects.filter(student=student, topic=topic, status=Preference.Status.ACCEPTED)
    if period is not None:
        held = held.filter(period=period)
    return condition_checklist(student._profile, topic, remaining, held.exists())


def _ineligible_reason(student, topic):
    """Lọc cứng cho SV đang xem: '' nếu đủ điều kiện, ngược lại là lý do (GPA / môn tiên quyết / kỹ năng bắt buộc)."""
    if student is None:
        return ""
    from recommend.engine import Profile, eligible

    if not hasattr(student, "_profile"):
        student._profile = Profile(student)
    return eligible(student._profile, topic)[1]


def _skills_with_share(topic):
    """Kỹ năng yêu cầu kèm .share = % tỉ trọng trong tổng trọng số (Topic.skill_weight_shares)."""
    out = []
    for ts, pct in topic.skill_weight_shares():
        ts.share = pct
        ts.ratio = round(pct / 100, 2)  # ảnh duyệt 11 ghi trọng số dạng 0,25
        out.append(ts)
    return out


def topic_detail(request, pk=None, id=None):
    """Xem chi tiết một đề tài: mô tả, kỹ năng, môn tiên quyết, sức chứa, số người đăng ký NV1."""
    topic_id = pk or id
    topic = get_object_or_404(
        Topic.objects.select_related("lecturer__user").prefetch_related("fields"),
        pk=topic_id,
    )
    if not check_topic_view_permission(request.user, topic):
        raise Http404("Đề tài không tồn tại hoặc chưa được mở.")

    nv1_count = get_topic_nv1_count(topic)
    is_student = (
        request.user.is_authenticated
        and getattr(request.user, "is_student", False)
        and hasattr(request.user, "student")
    )
    student = request.user.student if is_student else None
    if student:
        ensure_recommendations(student)
    recommendation = get_student_match_score(student, topic)
    cur = _current_open_period()

    context = {
        "ineligible_reason": _ineligible_reason(student, topic),
        "eligibility": _eligibility(student, topic),
        "checklist": _checklist(student, topic, remaining_capacity(topic, cur), cur),
        "open_period": _open_period(),
        "remaining": remaining_capacity(topic, cur),
        "taken": topic.capacity - remaining_capacity(topic, cur),  # "x/y — còn z chỗ"
        "topic": topic,
        "nv1_count": nv1_count,
        "is_student": is_student,
        "student": student,
        "recommendation": recommendation,
        "my_stars": ratings_map(student).get(topic.pk) if recommendation and recommendation.rank else None,
        "skills": _skills_with_share(topic),
        "prerequisites": topic.prerequisites.select_related("course").all(),
        "references": related_references(topic),
    }
    return render(request, "catalog/topic_detail.html", context)


# ---------------------------------------------------------------- Khoa: nhập dữ liệu Excel (UC15)
MAX_IMPORT_BYTES = 5 * 1024 * 1024


IMPORT_TMP = settings.BASE_DIR / "tmp" / "imports"  # tệp đã kiểm tra, chờ Khoa bấm xác nhận (gitignore)
IMPORT_LABELS = {
    "students": "Sinh viên",
    "lecturers": "Giảng viên",
    "topics": "Đề tài",
    "skills": "Kỹ năng",
    "conditions": "Điều kiện SV",
}


def _import_result(ok, errors, stats, filename, pending=False):
    rows = [(IMPORT_LABELS.get(k, k), v) for k, v in stats.items()]
    return {"ok": ok, "errors": errors, "stats": stats, "rows": rows, "filename": filename, "pending": pending}


def _uploaded_file(request):
    """Tệp .xlsx hợp lệ từ request, hoặc None (đã báo lỗi bằng messages)."""
    f = request.FILES.get("file")
    if not f:
        messages.error(request, "Chưa chọn tệp Excel.")
    elif not f.name.lower().endswith(".xlsx"):
        messages.error(request, "Chỉ nhận tệp .xlsx.")
    elif f.size > MAX_IMPORT_BYTES:
        messages.error(request, "Tệp lớn hơn 5 MB.")
    else:
        return f
    return None


def _import_check(request, f, lecturer=None):
    """Bước 1: kiểm tra (chạy thử rồi hoàn tác). Sạch lỗi thì giữ tệp lại, chờ bước xác nhận."""
    import uuid

    from .importer import import_excel_data

    ok, errors, stats = import_excel_data(f, dry_run=True, lecturer=lecturer)
    if not ok:
        messages.error(request, f"Tệp có {len(errors)} lỗi — sửa rồi tải lên lại. Chưa nhập gì.")
        return _import_result(ok, errors, stats, f.name)
    IMPORT_TMP.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    f.seek(0)
    (IMPORT_TMP / f"{token}.xlsx").write_bytes(f.read())
    request.session["import_pending"] = {"token": token, "filename": f.name}
    messages.info(request, "Tệp hợp lệ. Kiểm tra số dòng bên dưới rồi bấm Xác nhận nhập.")
    return _import_result(ok, errors, stats, f.name, pending=True)


def _import_confirm(request, lecturer=None):
    """Bước 2: nhập thật đúng tệp đã kiểm tra ở bước 1 (cùng phiên đăng nhập)."""
    from .importer import import_excel_data

    pending = request.session.pop("import_pending", None)
    path = IMPORT_TMP / f"{pending['token']}.xlsx" if pending else None
    if not path or not path.exists():
        messages.error(request, "Không còn tệp chờ xác nhận — hãy tải lên và kiểm tra lại.")
        return None
    ok, errors, stats = import_excel_data(path, lecturer=lecturer)
    path.unlink(missing_ok=True)
    return _import_result(ok, errors, stats, pending["filename"])


@login_required
def faculty_import(request):
    """Khoa nhập dữ liệu Excel (UC15), 2 bước: action=check (kiểm tra, chưa ghi) → action=confirm (ghi thật).
    Không có action: kiểm tra và nhập luôn (all-or-nothing) như bản trước."""
    if not can(request.user, "nhap_lieu"):
        raise PermissionDenied("Chỉ tài khoản Khoa mới có quyền nhập dữ liệu.")
    return _import_page(request)


@login_required
def lecturer_topic_import(request):
    """GV tải tệp Excel đề tài của mình (1 sheet), cùng 2 bước kiểm tra → xác nhận như Khoa."""
    return _import_page(request, _lecturer(request))


def _import_page(request, lecturer=None):
    from .importer import import_excel_data

    result = None
    action = request.POST.get("action", "")
    if request.method == "POST" and action == "confirm":
        result = _import_confirm(request, lecturer)
    elif request.method == "POST":
        f = _uploaded_file(request)
        if f and action == "check":
            result = _import_check(request, f, lecturer)
        elif f:
            ok, errors, stats = import_excel_data(f, lecturer=lecturer)
            result = _import_result(ok, errors, stats, f.name)
    if result is not None and not result["pending"]:
        AuditLog.objects.create(
            user=request.user,
            action="import_excel",
            entity="Excel",
            detail={
                "file": result["filename"],
                "ok": result["ok"],
                "stats": result["stats"],
                "n_errors": len(result["errors"]),
            },
        )
        if result["ok"]:
            done = ", ".join(f"{v} {k.lower()}" for k, v in result["rows"])
            messages.success(request, f"Đã nhập xong: {done}.")
        elif action != "check":
            messages.error(request, f"Không nhập gì vì có {len(result['errors'])} lỗi — sửa tệp rồi tải lên lại.")
    return render(
        request,
        "catalog/faculty_import.html",
        {"result": result, "max_mb": MAX_IMPORT_BYTES // (1024 * 1024), "gv": lecturer is not None},
    )


@login_required
def faculty_period_edit(request, pk=None):
    """Khoa mở đợt đăng ký mới hoặc sửa đợt (tên, thời gian, Đang mở / Đã đóng)."""
    if not can(request.user, "nhap_lieu"):
        raise PermissionDenied("Chỉ tài khoản Khoa mới mở được đợt đăng ký.")
    period = get_object_or_404(RegistrationPeriod, pk=pk) if pk else None
    if request.method == "POST" and request.POST.get("action") == "xoa" and period:
        return _delete_period(request, period)
    now = timezone.localtime().replace(second=0, microsecond=0)
    base = f"Đợt đăng ký ĐATN {now.year}"
    n = RegistrationPeriod.objects.filter(name__startswith=base).count()  # tên trùng đợt cũ thì danh sách đợt rối
    initial = (
        None
        if period
        else {
            "name": f"{base} – đợt {n + 1}" if n else base,
            "start_at": now,
            "end_at": now + timezone.timedelta(days=30),
        }
    )
    form = RegistrationPeriodForm(request.POST or None, instance=period, initial=initial)
    if request.method == "POST" and form.is_valid():
        p = form.save()
        AuditLog.objects.create(
            user=request.user,
            action="update_period" if period else "open_period",
            entity="RegistrationPeriod",
            entity_id=p.pk,
            detail={"name": p.name, "status": p.status},
        )
        n = len(_chua_du_dieu_kien(p))
        messages.success(
            request,
            f'Đã lưu đợt "{p.name}" ({p.get_status_display().lower()}).'
            + (f" {n} sinh viên chưa đủ điều kiện đăng ký." if n else ""),
        )
        return redirect("home")
    chua_du = _chua_du_dieu_kien(period) if period else []
    return render(request, "catalog/faculty_period_form.html", {"form": form, "period": period, "chua_du": chua_du})


def _delete_period(request, period):
    """Xoá đợt tạo nhầm: chỉ khi chưa có nguyện vọng, phân công, hội đồng, mốc tiến độ nào."""
    used = (
        Preference.objects.filter(period=period).exists()
        or period.allocations.exists()
        or period.councils.exists()
        or period.milestones.exists()
    )
    if used:
        messages.error(
            request, "Đợt đã có dữ liệu (nguyện vọng, phân công, hội đồng hoặc mốc) — chỉ đóng đợt, không xoá."
        )
        return redirect("faculty_period_edit", pk=period.pk)
    AuditLog.objects.create(
        user=request.user,
        action="delete_period",
        entity="RegistrationPeriod",
        entity_id=period.pk,
        detail={"name": period.name},
    )
    period.delete()
    messages.success(request, f'Đã xoá đợt "{period.name}".')
    return redirect("home")


def _chua_du_dieu_kien(period):
    """[(SV, [lý do])] các SV chưa đạt điều kiện đăng ký của đợt."""
    # ponytail: duyệt hết SV trong Python — vài nghìn SV vẫn nhanh; lớn hơn thì lọc bằng truy vấn
    students = Student.objects.select_related("user").order_by("student_code")
    return [(st, why) for st in students if (why := period.unmet_conditions(st))]


@login_required
def lecturer_import_sample(request):
    """Tệp mẫu cho GV: 1 sheet DeTai, không cột mã GV."""
    _lecturer(request)
    from .importer import create_lecturer_sample

    resp = HttpResponse(
        create_lecturer_sample(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    resp["Content-Disposition"] = 'attachment; filename="mau_de_tai_giang_vien.xlsx"'
    return resp


@login_required
def faculty_import_sample(request):
    """Tải tệp Excel mẫu (5 sheet: SinhVien, GiangVien, DeTai, KyNang, DieuKien)."""
    if not can(request.user, "nhap_lieu"):
        raise PermissionDenied("Chỉ tài khoản Khoa mới có quyền nhập dữ liệu.")
    from .importer import create_sample_excel

    resp = HttpResponse(
        create_sample_excel(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    resp["Content-Disposition"] = 'attachment; filename="mau_nhap_lieu.xlsx"'
    return resp


def lecturer_load_stats(lecturer):
    """Số liệu hồ sơ GV: số đề tài, số SV đang hướng dẫn (nguyện vọng đã nộp được đồng ý + phân công chính thức,
    không đếm trùng), số đề tài theo lĩnh vực (`field_stats`: [(tên lĩnh vực, số đề tài)], nhiều trước)."""
    from django.db.models import Count

    from allocate.models import Allocation

    # đợt đã công bố: chỉ phân công chính thức mới là "đang hướng dẫn" — SV GV đã đồng ý có thể được xếp sang GV khác
    accepted = set(
        Preference.objects.filter(topic__lecturer=lecturer, status=Preference.Status.ACCEPTED, submitted=True)
        .exclude(period__status=RegistrationPeriod.Status.PUBLISHED)
        .values_list("student_id", flat=True)
    )
    official = set(
        Allocation.objects.filter(topic__lecturer=lecturer, status=Allocation.Status.OFFICIAL).values_list(
            "student_id", flat=True
        )
    )
    fields = (
        Field.objects.filter(topic__lecturer=lecturer)
        .annotate(n=Count("topic", distinct=True))
        .order_by("-n", "name")
        .values_list("name", "n")
    )
    return {
        "n_topics": lecturer.topics.count(),
        "n_guided": len(accepted | official),
        "field_stats": list(fields),
    }


@login_required
def faculty_duplicates(request):
    """Khoa rà soát đề tài trùng/gần trùng toàn khoa (UC16) — mỗi cặp kèm độ giống để gộp hoặc yêu cầu đổi hướng."""
    if not can(request.user, "thong_ke"):
        raise PermissionDenied("Chỉ tài khoản Khoa mới xem được trang này.")
    topics = list(
        Topic.objects.filter(status=Topic.Status.OPEN).select_related("lecturer__user").prefetch_related("fields")
    )
    if getattr(settings, "RECOMMEND_SEMANTIC", True):
        pairs = duplicate_pairs(topics)
        enabled = True
    else:
        pairs, enabled = [], False
    return render(
        request,
        "catalog/faculty_duplicates.html",
        {"pairs": pairs, "enabled": enabled, "n_topics": len(topics), "nav": "faculty_duplicates"},
    )
