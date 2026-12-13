"""Dữ liệu nghiệp vụ: danh mục, sinh viên, giảng viên, đề tài, đợt đăng ký, nguyện vọng."""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


# ---------------------------------------------------------------- danh mục
class Major(models.Model):
    name = models.CharField("Chuyên ngành", max_length=120, unique=True)

    class Meta:
        verbose_name = verbose_name_plural = "Chuyên ngành"

    def __str__(self):
        return self.name


class Field(models.Model):
    """Lĩnh vực đề tài: Web, AI, Mobile, Dữ liệu, An toàn thông tin…"""

    name = models.CharField("Lĩnh vực", max_length=80, unique=True)

    class Meta:
        verbose_name = verbose_name_plural = "Lĩnh vực"

    def __str__(self):
        return self.name


class Skill(models.Model):
    name = models.CharField("Kỹ năng", max_length=80, unique=True)
    field = models.ForeignKey(Field, verbose_name="Thuộc lĩnh vực", on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "Kỹ năng"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Course(models.Model):
    code = models.CharField("Mã môn", max_length=20, unique=True)
    name = models.CharField("Tên môn", max_length=150)
    field = models.ForeignKey(Field, verbose_name="Lĩnh vực", on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "Môn học"

    def __str__(self):
        return f"{self.code} – {self.name}"


# ---------------------------------------------------------------- con người
LEVEL_1_5 = [MinValueValidator(1), MaxValueValidator(5)]


class Student(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="student")
    student_code = models.CharField("Mã sinh viên", max_length=20, unique=True)
    major = models.ForeignKey(Major, verbose_name="Chuyên ngành", on_delete=models.PROTECT)
    gpa = models.DecimalField(
        "GPA (thang 4)", max_digits=3, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(4)]
    )
    about = models.TextField("Tự giới thiệu, kinh nghiệm, định hướng nghề", blank=True)
    phone = models.CharField("Số điện thoại", max_length=15, blank=True)  # SV tự sửa; email nằm ở tài khoản
    # điều kiện đăng ký đồ án — Khoa nạp từ Phòng Đào tạo / Tài chính (sheet DieuKien), SV không tự sửa
    failed_courses = models.PositiveSmallIntegerField("Số môn còn nợ", default=0)
    tuition_owed = models.PositiveIntegerField("Học phí còn nợ (đồng)", default=0)
    profile_version = models.PositiveIntegerField(default=1, editable=False)  # tăng mỗi lần sửa hồ sơ → làm mới điểm AI

    class Meta:
        verbose_name = verbose_name_plural = "Sinh viên"

    def __str__(self):
        return f"{self.student_code} – {self.user.get_full_name() or self.user.username}"


class StudentSkill(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="skills")
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT)
    level = models.PositiveSmallIntegerField("Mức (1–5)", validators=LEVEL_1_5)

    class Meta:
        unique_together = ("student", "skill")
        verbose_name = verbose_name_plural = "Kỹ năng sinh viên"

    def __str__(self):
        return f"{self.student} · {self.skill} ({self.level}/5)"


class StudentInterest(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="interests")
    field = models.ForeignKey(Field, on_delete=models.PROTECT)
    level = models.PositiveSmallIntegerField(
        "Mức quan tâm (1–3)", validators=[MinValueValidator(1), MaxValueValidator(3)]
    )

    class Meta:
        unique_together = ("student", "field")
        verbose_name = verbose_name_plural = "Lĩnh vực quan tâm"

    def __str__(self):
        return f"{self.student} · {self.field} ({self.level}/3)"


class StudentCourseResult(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="course_results")
    course = models.ForeignKey(Course, on_delete=models.PROTECT)
    score = models.DecimalField(
        "Điểm (thang 10)", max_digits=4, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(10)]
    )

    class Meta:
        unique_together = ("student", "course")
        verbose_name = verbose_name_plural = "Điểm môn học"

    def __str__(self):
        return f"{self.student} · {self.course}: {self.score}"


class Lecturer(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lecturer")
    department = models.CharField("Bộ môn", max_length=120, blank=True)
    max_students = models.PositiveSmallIntegerField("Chỉ tiêu hướng dẫn tối đa", default=5)
    fields = models.ManyToManyField(Field, verbose_name="Lĩnh vực chuyên môn", blank=True)
    academic_title = models.CharField("Học hàm, học vị", max_length=60, blank=True)  # VD "TS.", "ThS."
    phone = models.CharField("Số điện thoại", max_length=20, blank=True)  # chỉ Khoa và chính GV xem
    bio = models.TextField("Giới thiệu", blank=True)
    keywords = models.CharField("Từ khoá nghiên cứu", max_length=255, blank=True)  # cách nhau bằng dấu phẩy

    class Meta:
        verbose_name = verbose_name_plural = "Giảng viên"

    def __str__(self):
        return self.user.get_full_name() or self.user.username


# ---------------------------------------------------------------- đề tài
class Topic(models.Model):
    class Difficulty(models.IntegerChoices):
        EASY = 1, "Dễ"
        MEDIUM = 2, "Trung bình"
        HARD = 3, "Khó"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Nháp"
        OPEN = "OPEN", "Đang mở"
        CLOSED = "CLOSED", "Đã đóng"

    lecturer = models.ForeignKey(Lecturer, verbose_name="Giảng viên", on_delete=models.CASCADE, related_name="topics")
    code = models.CharField("Mã đề tài", max_length=20, unique=True, null=True, blank=True, editable=False)  # tự sinh
    title = models.CharField("Tên đề tài", max_length=255)
    description = models.TextField("Mô tả")
    objectives = models.TextField("Mục tiêu", blank=True)
    technologies = models.CharField("Công nghệ gợi ý", max_length=255, blank=True)
    review_note = models.TextField("Ghi chú xét duyệt", blank=True)  # lưu ý của GV khi xét SV đăng ký
    fields = models.ManyToManyField(Field, verbose_name="Lĩnh vực")
    difficulty = models.PositiveSmallIntegerField("Độ khó", choices=Difficulty.choices, default=Difficulty.MEDIUM)
    min_gpa = models.DecimalField(
        "GPA tối thiểu",
        max_digits=3,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(4)],
    )
    capacity = models.PositiveSmallIntegerField("Số sinh viên tối đa", default=1, validators=[MinValueValidator(1)])
    status = models.CharField("Trạng thái", max_length=10, choices=Status.choices, default=Status.OPEN)
    version = models.PositiveIntegerField(default=1, editable=False)
    # đề tài SV tự đề xuất: tạo ở trạng thái Nháp (chỉ SV đó, GV được đề xuất và Khoa thấy), sức chứa 1,
    # đi vào nguyện vọng của chính SV → GV duyệt như mọi nguyện vọng khác
    proposed_by = models.ForeignKey(
        "Student",
        verbose_name="Sinh viên đề xuất",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="proposed_topics",
    )

    class Meta:
        verbose_name = verbose_name_plural = "Đề tài"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        """Mã đề tài tự sinh lần lưu đầu: DT-<năm>-<số thứ tự 3 chữ số theo id>."""
        super().save(*args, **kwargs)
        if not self.code:
            self.code = f"DT-{timezone.now().year}-{self.pk:03d}"
            type(self).objects.filter(pk=self.pk).update(code=self.code)

    def skill_weight_shares(self):
        """Tỉ lệ % trọng số từng kỹ năng yêu cầu — chỉ để HIỂN THỊ, không ép tổng = 100% (chủ dự án chốt 07/10/2026)."""
        skills = list(self.skills.select_related("skill"))
        total = sum(ts.weight for ts in skills) or 1
        return [(ts, round(100 * ts.weight / total)) for ts in skills]


class TopicSkill(models.Model):
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="skills")
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT)
    required_level = models.PositiveSmallIntegerField("Mức yêu cầu (1–5)", validators=LEVEL_1_5)
    weight = models.FloatField("Trọng số", default=1.0, validators=[MinValueValidator(0.01)])  # 0 → chia cho 0 ở M1
    is_mandatory = models.BooleanField("Bắt buộc", default=False)

    class Meta:
        unique_together = ("topic", "skill")
        verbose_name = verbose_name_plural = "Kỹ năng yêu cầu"

    def __str__(self):
        return f"{self.topic} · {self.skill} ≥ {self.required_level}"


class TopicPrerequisite(models.Model):
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="prerequisites")
    course = models.ForeignKey(Course, on_delete=models.PROTECT)
    min_score = models.DecimalField("Điểm tối thiểu", max_digits=4, decimal_places=2, default=5)

    class Meta:
        unique_together = ("topic", "course")
        verbose_name = verbose_name_plural = "Môn tiên quyết"

    # ---------------------------------------------------------------- đăng ký

    def __str__(self):
        return f"{self.topic} · {self.course} ≥ {self.min_score}"


class RegistrationPeriod(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Đang mở đăng ký"
        CLOSED = "CLOSED", "Đã đóng đăng ký"
        OPTIMIZED = "OPTIMIZED", "Đã chạy phân công (nháp)"
        PUBLISHED = "PUBLISHED", "Đã công bố"

    name = models.CharField("Tên đợt", max_length=120)
    start_at = models.DateTimeField("Bắt đầu")
    end_at = models.DateTimeField("Kết thúc")
    status = models.CharField("Trạng thái", max_length=10, choices=Status.choices, default=Status.OPEN)
    # điều kiện để SV được đăng ký đồ án trong đợt; mặc định không xét
    min_gpa = models.DecimalField(
        "GPA tối thiểu",
        max_digits=3,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(4)],
    )
    # trống = không xét
    max_failed_courses = models.PositiveSmallIntegerField("Số môn nợ tối đa", null=True, blank=True)
    require_tuition_paid = models.BooleanField("Phải hoàn thành học phí", default=False)
    # sau khi công bố phân công: hạn SV nộp báo cáo đồ án; trống = không giới hạn
    submit_deadline = models.DateTimeField("Hạn nộp báo cáo đồ án", null=True, blank=True)
    # điểm tổng kết = trọng số × điểm GVHD + (100 − trọng số) × điểm hội đồng; 0 = chỉ tính điểm hội đồng
    advisor_weight = models.PositiveSmallIntegerField(
        "Trọng số điểm GVHD (%)", default=0, validators=[MaxValueValidator(100)]
    )
    # quy trình kiểu trường: SV xin GVHD trước, GV đồng ý → SV mới chọn đề tài của GV đó; phân công vẫn chạy ILP
    advisor_first = models.BooleanField("Sinh viên đăng ký GVHD trước khi chọn đề tài", default=False)

    class Meta:
        verbose_name = verbose_name_plural = "Đợt đăng ký"

    def __str__(self):
        return self.name

    def unmet_conditions(self, student):
        """Điều kiện của đợt mà SV chưa đạt, mỗi mục một câu; rỗng = được đăng ký."""
        why = []
        if student.gpa < self.min_gpa:
            why.append(f"GPA {student.gpa:.2f} thấp hơn mức tối thiểu {self.min_gpa:.2f}".replace(".", ","))
        if self.max_failed_courses is not None and student.failed_courses > self.max_failed_courses:
            why.append(f"Còn nợ {student.failed_courses} môn (tối đa {self.max_failed_courses} môn)")
        if self.require_tuition_paid and student.tuition_owed:
            why.append(f"Còn nợ học phí {student.tuition_owed:,} đồng".replace(",", "."))
        return why

    @property
    def is_accepting(self):
        """SV nộp / sửa / rút nguyện vọng được: đợt đang mở VÀ đang trong khung [bắt đầu, hạn chót].
        Quá hạn chót thì coi như đã đóng dù Khoa chưa đổi trạng thái (trước đây hạn chót chỉ để hiển thị)."""
        return self.status == self.Status.OPEN and self.start_at <= timezone.now() <= self.end_at

    @property
    def is_expired(self):
        """Còn ghi "đang mở" nhưng đã quá hạn chót — thẻ đợt báo "Hết hạn đăng ký"."""
        return self.status == self.Status.OPEN and timezone.now() > self.end_at

    @property
    def days_left(self):
        """Số ngày còn lại tới hạn chót khi SV còn nộp được (thẻ đợt: "còn N ngày"); None nếu không áp dụng."""
        if not self.is_accepting:
            return None
        return max((self.end_at.date() - timezone.localdate()).days, 0)


class Preference(models.Model):
    """Nguyện vọng của sinh viên: tối đa 3, rank 1 là NV1."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Chờ duyệt"
        ACCEPTED = "ACCEPTED", "Đồng ý"
        REJECTED = "REJECTED", "Từ chối"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="preferences")
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    period = models.ForeignKey(RegistrationPeriod, on_delete=models.CASCADE)
    rank = models.PositiveSmallIntegerField("Nguyện vọng", validators=[MinValueValidator(1), MaxValueValidator(3)])
    status = models.CharField("Trạng thái", max_length=10, choices=Status.choices, default=Status.PENDING)
    reject_reason = models.TextField("Lý do từ chối", blank=True)  # bắt buộc khi GV từ chối (chủ dự án chốt 07/10/2026)
    lecturer_note = models.TextField("Nhận xét giảng viên", blank=True)  # SV xem được sau khi GV đã duyệt
    # Bản nháp (submitted=False) chỉ SV thấy; GV, thống kê và thuật toán phân công chỉ dùng nguyện vọng đã nộp.
    # Mặc định True: dữ liệu cũ, Excel, seed và mọi chỗ tạo nguyện vọng ngoài trang SV đều là bản đã nộp.
    submitted = models.BooleanField("Đã nộp chính thức", default=True)
    submitted_at = models.DateTimeField("Thời điểm nộp", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("student", "period", "rank"), ("student", "period", "topic")]
        verbose_name = verbose_name_plural = "Nguyện vọng"

    def __str__(self):
        return f"{self.student} · NV{self.rank}: {self.topic}"


class AdvisorRequest(models.Model):
    """Đợt "Đăng ký GVHD trước": SV xin tối đa 3 GV (xếp thứ tự). GV đồng ý = SV được chọn đề tài / đề xuất đề tài
    với GV đó. Đồng ý không giữ chỗ: phân công ILP cuối đợt vẫn không vượt chỉ tiêu của GV."""

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="advisor_requests")
    lecturer = models.ForeignKey(Lecturer, on_delete=models.CASCADE, related_name="advisor_requests")
    period = models.ForeignKey(RegistrationPeriod, on_delete=models.CASCADE, related_name="advisor_requests")
    rank = models.PositiveSmallIntegerField("Thứ tự", validators=[MinValueValidator(1), MaxValueValidator(3)])
    message = models.TextField("Lời nhắn cho giảng viên", blank=True)
    status = models.CharField("Trạng thái", max_length=10, choices=Preference.Status.choices, default="PENDING")
    reject_reason = models.TextField("Lý do từ chối", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "Đăng ký GVHD"
        constraints = [
            models.UniqueConstraint(fields=["student", "period", "lecturer"], name="uniq_advisor_request"),
            models.UniqueConstraint(fields=["student", "period", "rank"], name="uniq_advisor_request_rank"),
        ]

    def __str__(self):
        return f"{self.student} → {self.lecturer} (NV{self.rank})"


def accepted_lecturer_ids(student, period):
    """None = đợt không yêu cầu đăng ký GVHD trước; ngược lại: id các GV đã đồng ý nhận SV (có thể rỗng)."""
    if period is None or not period.advisor_first:
        return None
    return set(
        AdvisorRequest.objects.filter(student=student, period=period, status="ACCEPTED").values_list(
            "lecturer_id", flat=True
        )
    )


class ArchivedTopic(models.Model):
    """Đề tài các khoá trước — dùng để phát hiện đề tài mới trùng/giống và tư vấn hướng cải tiến."""

    title = models.CharField("Tên đề tài", max_length=255)
    description = models.TextField("Mô tả")
    technologies = models.CharField("Công nghệ đã dùng", max_length=255, blank=True)
    year = models.PositiveIntegerField("Năm học")
    lecturer_name = models.CharField("Giảng viên hướng dẫn", max_length=120, blank=True)
    result_note = models.CharField("Kết quả/ghi chú", max_length=255, blank=True)
    # phần CUỐI báo cáo (gợi ý GVHD 17/11: key nằm ở đầu và cuối) — dùng cho tư vấn cải tiến, không dùng để đo độ giống
    future_work = models.TextField("Hướng phát triển khoá trước đề xuất", blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "Đề tài khoá trước"
        ordering = ["-year", "title"]

    def __str__(self):
        return f"{self.title} ({self.year})"


class Reference(models.Model):
    """Tài liệu tham khảo dùng chung: sách, bài báo, trang web, đồ án mẫu. Khoa và GV thêm, mọi người xem."""

    class Kind(models.TextChoices):
        BOOK = "BOOK", "Sách, giáo trình"
        PAPER = "PAPER", "Bài báo khoa học"
        WEB = "WEB", "Trang web, tài liệu kỹ thuật"
        THESIS = "THESIS", "Đồ án, luận văn mẫu"
        OTHER = "OTHER", "Khác"

    title = models.CharField("Tên tài liệu", max_length=255)
    authors = models.CharField("Tác giả", max_length=255, blank=True)
    year = models.PositiveSmallIntegerField("Năm", null=True, blank=True)
    kind = models.CharField("Loại", max_length=10, choices=Kind.choices, default=Kind.BOOK)
    url = models.URLField("Liên kết", blank=True)
    file = models.FileField("Tệp đính kèm", upload_to="tai-lieu/", max_length=200, blank=True)
    fields = models.ManyToManyField(Field, verbose_name="Lĩnh vực", blank=True)
    note = models.TextField("Tóm tắt, ghi chú", blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = verbose_name_plural = "Tài liệu tham khảo"

    def __str__(self):
        return self.title


class AuditLog(models.Model):
    """Nhật ký: ai sửa gì, lúc nào — để Khoa truy vết khi có khiếu nại."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=40)
    entity = models.CharField(max_length=60)
    entity_id = models.CharField(max_length=40)
    detail = models.JSONField(default=dict, blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-at"]
        verbose_name = verbose_name_plural = "Nhật ký thay đổi"

    def __str__(self):
        return f"{self.at:%d/%m/%Y %H:%M} {self.user} {self.action} {self.entity}#{self.entity_id}"
