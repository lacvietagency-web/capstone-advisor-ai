"""Trang chủ chia theo vai trò: sinh viên, giảng viên, Khoa thấy nội dung khác nhau."""

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import redirect, render

from allocate.services import get_student_allocation_result
from catalog.models import Lecturer, Preference, RegistrationPeriod, Student, Topic
from catalog.views import profile_completeness
from recommend.models import Recommendation
from recommend.services import ensure_recommendations
from thesis.services import home_notice

from . import can_xu_ly, push
from .models import User

PENDING_ROWS = 10
REVIEW_FILTERS = {
    "cho": Preference.Status.PENDING,
    "dong-y": Preference.Status.ACCEPTED,
    "tu-choi": Preference.Status.REJECTED,
}


def _review_rows(lecturer, params):
    """Bảng "SV chờ duyệt" trên trang chủ GV (ảnh duyệt 13): mỗi dòng 1 nguyện vọng đã nộp.

    ?tt=cho|dong-y|tu-choi|tat-ca (mặc định chờ duyệt), ?q= tìm theo đề tài / tên SV / MSSV."""
    tt = params.get("tt") if params.get("tt") in (*REVIEW_FILTERS, "tat-ca") else "cho"
    q = (params.get("q") or "").strip()
    prefs = Preference.objects.filter(topic__lecturer=lecturer, submitted=True).select_related("student__user", "topic")
    if tt != "tat-ca":
        prefs = prefs.filter(status=REVIEW_FILTERS[tt])
    if q:
        prefs = prefs.filter(
            Q(topic__title__icontains=q)
            | Q(student__student_code__icontains=q)
            | Q(student__user__first_name__icontains=q)
            | Q(student__user__last_name__icontains=q)
        )
    prefs = list(prefs)
    recs = Recommendation.objects.filter(topic__lecturer=lecturer, student__in={p.student_id for p in prefs})
    scores = {(s, t): v for s, t, v in recs.values_list("student_id", "topic_id", "final_score")}
    rows = sorted(
        ({"pref": p, "score": scores.get((p.student_id, p.topic_id))} for p in prefs),
        key=lambda r: (r["pref"].rank, -(r["score"] or 0)),
    )
    return {"review_rows": rows[:PENDING_ROWS], "review_total": len(rows), "review_tt": tt, "review_q": q}


def _get_lecturer_dashboard_context(lecturer) -> dict:
    """Tính toán số liệu thống kê cho trang chủ giảng viên.

    Công thức toán học:
    1. Số đề tài do giảng viên phụ trách:
       N_topics = |{t in Topic | t.lecturer = lecturer}|
    2. Tổng sinh viên đăng ký vào các đề tài của giảng viên:
       N_students = |{s in Student | ton_tai p in Preference: p.student = s va p.topic.lecturer = lecturer}|
    3. Số nguyện vọng đang chờ duyệt:
       N_pending = |{p in Preference | p.topic.lecturer = lecturer va p.status = 'PENDING'}|
    4. Số nguyện vọng đã đồng ý:
       N_accepted = |{p in Preference | p.topic.lecturer = lecturer va p.status = 'ACCEPTED'}|
    5. Số lượng nguyện vọng chờ duyệt của từng đề tài:
       pending_count(t) = |{p in Preference | p.topic = t va p.status = 'PENDING'}|
    """
    topics = (
        lecturer.topics.prefetch_related("fields")
        .annotate(
            pending_count=Count(
                "preference",
                filter=Q(preference__status=Preference.Status.PENDING, preference__submitted=True),
            )
        )
        .order_by("title")
    )
    n_topics = topics.count()

    prefs = Preference.objects.filter(topic__lecturer=lecturer, submitted=True)  # GV chỉ thấy nguyện vọng đã nộp
    n_students = prefs.values("student").distinct().count()
    n_pending = prefs.filter(status=Preference.Status.PENDING).count()
    n_accepted = prefs.filter(status=Preference.Status.ACCEPTED).count()

    return {
        "topics": topics,
        "n_topics": n_topics,
        "n_students": n_students,
        "n_pending": n_pending,
        "n_accepted": n_accepted,
    }


def student_journey(student, has_preferences, period):
    """Hành trình 4 mục của SV (hồ sơ → gợi ý AI → nguyện vọng → kết quả), tách khỏi trạng thái của đợt.

    Mỗi mục có `state` (done / current / todo / missed) và `note` — backend quyết định theo dữ liệu thật,
    template chỉ hiển thị. Ví dụ đợt đã đóng mà SV chưa nộp nguyện vọng → "Chưa nộp trong đợt này" (missed).
    """
    status = period.status if period else None
    is_open = bool(period and period.is_accepting)  # quá hạn chót = hết sửa được dù trạng thái còn "mở"
    is_published = status == RegistrationPeriod.Status.PUBLISHED
    has_profile = student.skills.exists()
    has_recs = student.recommendations.filter(rank__isnull=False).exists()

    if is_open and period.unmet_conditions(student):
        pref = ("missed", "Chưa đủ điều kiện đăng ký")
    elif has_preferences:
        pref = ("done", "Đã nộp · có thể sửa" if is_open else "Đã nộp · chỉ xem")
    elif is_open:
        pref = ("todo", "Chưa nộp · đợt đang mở")
    else:
        pref = ("missed" if period else "todo", "Chưa nộp trong đợt này" if period else "Chưa có đợt đăng ký")
    if is_published:
        result = ("done", "Đã công bố · xem kết quả")
    else:
        result = ("todo", "Khoa đang xử lý" if period and not is_open else "Chưa có kết quả")
    items = [
        (
            "Hồ sơ năng lực",
            "student_profile",
            "done" if has_profile else "todo",
            "Hoàn thành" if has_profile else "Chưa khai kỹ năng",
        ),
        (
            "Gợi ý AI",
            "topic_list",
            "done" if has_recs else "todo",
            "Đã tạo danh sách phù hợp" if has_recs else "Chưa có gợi ý",
        ),
        ("Nguyện vọng", "student_preferences", *pref),
        ("Kết quả phân công", "student_allocation_result", *result),
    ]
    first_todo = next((i for i, it in enumerate(items) if it[2] == "todo"), None)
    return [
        {
            "number": i + 1,
            "label": label,
            "url_name": url_name,
            "state": "current" if i == first_todo else state,
            "note": note,
        }
        for i, (label, url_name, state, note) in enumerate(items)
    ]


@login_required
def home(request):
    """Trang chủ chia theo vai trò người dùng (Khoa, Giảng viên, Sinh viên).

    Với sinh viên (UC08):
    - Tra cứu kết quả phân công đồ án từ đợt đăng ký qua get_student_allocation_result.
    - Hiển thị kết quả chính thức (đề tài, GVHD, NV đạt, điểm phù hợp) khi đợt PUBLISHED.
    - Hiển thị trạng thái chờ 'Hội đồng Khoa đang thẩm định phân công' khi chưa công bố.
    """
    user = request.user
    vua_dang_nhap = request.session.pop("vua_dang_nhap", False)  # đặt ở accounts.apps khi đăng nhập
    if user.is_system_admin:  # trang chủ của Quản trị hệ thống
        return redirect("system_overview")
    if user.is_faculty_admin:
        return render(
            request,
            "pages/home_admin.html",
            {
                "n_topics": Topic.objects.count(),
                "n_students": Student.objects.count(),
                "n_periods": RegistrationPeriod.objects.count(),
                "n_lecturers": Lecturer.objects.count(),
                "n_with_pref": Preference.objects.filter(submitted=True).values("student").distinct().count(),
                "can_xu_ly": can_xu_ly.items(),
                "periods": RegistrationPeriod.objects.annotate(
                    student_count=Count("preference__student", filter=Q(preference__submitted=True), distinct=True)
                ).order_by("-start_at")[:5],
            },
        )
    if user.is_lecturer:
        if not hasattr(user, "lecturer"):
            return render(request, "pages/missing_profile.html")
        context = {
            **_get_lecturer_dashboard_context(user.lecturer),
            **_review_rows(user.lecturer, request.GET),
            "thesis_notice": home_notice(user),
        }
        if vua_dang_nhap:  # popup báo đơn chờ duyệt, chỉ ngay sau khi đăng nhập
            cho = Preference.objects.filter(
                topic__lecturer=user.lecturer, submitted=True, status=Preference.Status.PENDING
            ).select_related("student__user", "topic")
            n = cho.count()
            if n:
                context["popup_cho"] = {"n": n, "rows": list(cho.order_by("-submitted_at")[:5])}
        return render(request, "pages/home_lecturer.html", context)
    if not hasattr(user, "student"):
        return render(request, "pages/missing_profile.html")
    student = user.student
    ensure_recommendations(student)
    allocation_result = get_student_allocation_result(student)
    preferences = Preference.objects.filter(student=student).select_related("topic__lecturer__user").order_by("rank")
    popup_sv = None
    if vua_dang_nhap:  # popup báo GV đã duyệt / Khoa đã công bố, chỉ ngay sau khi đăng nhập
        # ponytail: hiện mỗi lần đăng nhập khi còn tin; cần "đã xem" thì lưu mốc thời gian vào tài khoản
        duyet = [p for p in preferences if p.submitted and p.status != Preference.Status.PENDING]
        if duyet or allocation_result["is_published"]:
            pub = allocation_result["is_published"]  # đã công bố thì chỉ báo kết quả, khỏi kể lại từng NV
            popup_sv = {"duyet": [] if pub else duyet, "ket_qua": allocation_result if pub else None}
    return render(
        request,
        "pages/home_student.html",
        {
            "popup_sv": popup_sv,
            "student": student,
            "preferences": preferences,
            "journey": student_journey(student, bool(preferences), allocation_result["period"]),
            **profile_completeness(student),
            "recommendations": student.recommendations.filter(rank__isnull=False)
            .select_related("topic")
            .order_by("rank")[:5],
            "allocation_result": allocation_result,
            "thesis_notice": home_notice(user),
        },
    )


def root(request):
    return redirect("home")


class DangNhapView(auth_views.LoginView):
    """Đăng nhập. Bản demo (DEMO_LOGIN) liệt kê sẵn tài khoản theo vai; "Sử dụng" điền tên + mật khẩu chung."""

    DEMO_ROLES = (
        (User.Role.ADMIN, "Khoa", "faculty", "building-2"),
        (User.Role.LECTURER, "Giảng viên", "lecturer", "user-round"),
        (User.Role.STUDENT, "Sinh viên", "student", "graduation-cap"),
    )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if settings.DEMO_LOGIN:
            users = User.objects.filter(is_active=True).exclude(username="admin").order_by("username")
            ctx["demo_groups"] = [
                (label, kind, icon, list(users.filter(role=role)[:20])) for role, label, kind, icon in self.DEMO_ROLES
            ]
            ctx["demo_password"] = settings.DEMO_PASSWORD
        return ctx


class EmailForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["email"]
        labels = {"email": "Email nhận thông báo"}


class CaiDatView(auth_views.PasswordChangeView):
    """Cài đặt tài khoản: email nhận thư thông báo + đổi mật khẩu (UC03). Form nào gửi thì xử lý form đó."""

    template_name = "registration/password_change_form.html"

    def get_context_data(self, **kwargs):
        kwargs.setdefault("email_form", EmailForm(instance=self.request.user))
        kwargs["push_key"] = push.public_key()
        return super().get_context_data(**kwargs)

    def post(self, request, *args, **kwargs):
        if request.POST.get("action") != "email":
            return super().post(request, *args, **kwargs)
        f = EmailForm(request.POST, instance=request.user)
        if f.is_valid():
            f.save()
            messages.success(
                request, "Đã lưu email nhận thông báo." if f.instance.email else "Đã bỏ email nhận thông báo."
            )
            return redirect("password_change")
        return self.render_to_response(self.get_context_data(email_form=f, form=self.form_class(request.user)))
