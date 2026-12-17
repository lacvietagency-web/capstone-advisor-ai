"""Giai đoạn sau phân công: nộp bài, GVHD duyệt, kiểm tra trùng nội dung, hội đồng bảo vệ và chấm điểm."""

from datetime import datetime, timedelta

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from allocate.models import Allocation
from catalog.models import Lecturer, RegistrationPeriod


def _upload_to(sub, filename, kind):
    """bai-nop/<đợt>/<MSSV>/v<lần>/<loại>.<đuôi> — không dùng tên tệp gốc (dấu, khoảng trắng, ký tự lạ)."""
    a = sub.allocation
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"bai-nop/{a.period_id}/{a.student.student_code}/v{sub.version}/{kind}.{ext}"


def report_path(sub, filename):
    return _upload_to(sub, filename, "bao-cao")


def slides_path(sub, filename):
    return _upload_to(sub, filename, "slide")


def source_path(sub, filename):
    return _upload_to(sub, filename, "ma-nguon")


class Submission(models.Model):
    """Một lần nộp bài của SV (mỗi lần nộp lại là một phiên bản mới, giữ đủ lịch sử)."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Chờ duyệt"
        APPROVED = "APPROVED", "Đã duyệt"
        REJECTED = "REJECTED", "Yêu cầu sửa"

    class Check(models.TextChoices):
        WAITING = "WAITING", "Chờ kiểm tra"
        RUNNING = "RUNNING", "Đang kiểm tra"
        DONE = "DONE", "Đã kiểm tra"
        ERROR = "ERROR", "Lỗi kiểm tra"

    allocation = models.ForeignKey(Allocation, on_delete=models.CASCADE, related_name="submissions")
    version = models.PositiveSmallIntegerField("Lần nộp")
    report = models.FileField("Báo cáo (PDF)", upload_to=report_path, max_length=200)
    slides = models.FileField("Slide trình bày", upload_to=slides_path, max_length=200, blank=True)
    source = models.FileField("Mã nguồn (.zip)", upload_to=source_path, max_length=200, blank=True)
    source_url = models.URLField("Liên kết mã nguồn", blank=True)
    note = models.TextField("Ghi chú gửi giảng viên", blank=True)
    status = models.CharField("Trạng thái", max_length=10, choices=Status.choices, default=Status.PENDING)
    lecturer_comment = models.TextField("Nhận xét của GVHD", blank=True)
    advisor_score = models.DecimalField(
        "Điểm hướng dẫn",
        max_digits=3,
        decimal_places=1,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(10)],
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField("Thời điểm nộp", auto_now_add=True)
    # kiểm tra trùng nội dung (thesis/plagiarism.py)
    check_status = models.CharField(max_length=10, choices=Check.choices, default=Check.WAITING)
    check_started_at = models.DateTimeField(null=True, blank=True)
    similarity = models.FloatField("Trùng nguyên văn (%)", null=True, blank=True)
    paraphrase = models.FloatField("Diễn đạt lại (%)", null=True, blank=True)
    check_report = models.JSONField(default=dict, blank=True)
    ai_review = models.JSONField("AI chấm sơ bộ", default=dict, blank=True)  # thesis/cham_so_bo.py

    class Meta:
        unique_together = ("allocation", "version")
        ordering = ["-created_at"]
        verbose_name = verbose_name_plural = "Bài nộp"

    def __str__(self):
        return f"{self.allocation.student} · lần {self.version}"

    @property
    def student(self):
        return self.allocation.student

    @property
    def advisor(self):
        return self.allocation.topic.lecturer if self.allocation.topic_id else None


class Council(models.Model):
    """Hội đồng bảo vệ: một phòng, một buổi, mỗi SV một khung giờ liên tiếp."""

    period = models.ForeignKey(RegistrationPeriod, on_delete=models.CASCADE, related_name="councils")
    name = models.CharField("Tên hội đồng", max_length=120)
    room = models.CharField("Phòng", max_length=60)
    date = models.DateField("Ngày bảo vệ")
    start_time = models.TimeField("Giờ bắt đầu")
    minutes_per_student = models.PositiveSmallIntegerField(
        "Số phút mỗi sinh viên", default=30, validators=[MinValueValidator(10), MaxValueValidator(120)]
    )
    published_at = models.DateTimeField("Đã gửi lịch lúc", null=True, blank=True)
    locked_at = models.DateTimeField("Đã chốt điểm lúc", null=True, blank=True)

    class Meta:
        ordering = ["date", "start_time", "name"]
        verbose_name = verbose_name_plural = "Hội đồng bảo vệ"

    def __str__(self):
        return self.name

    def end_time(self, n=None):
        n = max(self.defenses.count() if n is None else n, 1)
        return (datetime.combine(self.date, self.start_time) + timedelta(minutes=n * self.minutes_per_student)).time()


class CouncilMember(models.Model):
    class Role(models.TextChoices):
        CHAIR = "CHAIR", "Chủ tịch"
        SECRETARY = "SECRETARY", "Thư ký"
        REVIEWER = "REVIEWER", "Phản biện"
        MEMBER = "MEMBER", "Uỷ viên"

    council = models.ForeignKey(Council, on_delete=models.CASCADE, related_name="members")
    lecturer = models.ForeignKey(Lecturer, on_delete=models.CASCADE, related_name="council_roles")
    role = models.CharField("Vai trò", max_length=10, choices=Role.choices)

    class Meta:
        unique_together = ("council", "lecturer")
        verbose_name = verbose_name_plural = "Thành viên hội đồng"

    def __str__(self):
        return f"{self.council} · {self.get_role_display()} {self.lecturer}"


class Defense(models.Model):
    """Một SV bảo vệ trước một hội đồng, theo thứ tự (khung giờ = giờ bắt đầu + (thứ tự − 1) × số phút)."""

    council = models.ForeignKey(Council, on_delete=models.CASCADE, related_name="defenses")
    allocation = models.OneToOneField(Allocation, on_delete=models.CASCADE, related_name="defense")
    order = models.PositiveSmallIntegerField("Thứ tự")
    final_score = models.DecimalField("Điểm hội đồng", max_digits=3, decimal_places=1, null=True, blank=True)
    total_score = models.DecimalField("Điểm tổng kết", max_digits=3, decimal_places=1, null=True, blank=True)

    class Meta:
        ordering = ["council", "order"]
        verbose_name = verbose_name_plural = "Lịch bảo vệ"

    def __str__(self):
        return f"{self.council} · {self.order}. {self.allocation.student}"

    @property
    def start(self):
        c = self.council
        start = datetime.combine(c.date, c.start_time)
        return (start + timedelta(minutes=(self.order - 1) * c.minutes_per_student)).time()


class Grade(models.Model):
    defense = models.ForeignKey(Defense, on_delete=models.CASCADE, related_name="grades")
    member = models.ForeignKey(CouncilMember, on_delete=models.CASCADE, related_name="grades")
    score = models.DecimalField(
        "Điểm", max_digits=3, decimal_places=1, validators=[MinValueValidator(0), MaxValueValidator(10)]
    )
    comment = models.TextField("Nhận xét", blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("defense", "member")
        verbose_name = verbose_name_plural = "Điểm thành viên hội đồng"

    def __str__(self):
        return f"{self.defense} · {self.member.lecturer}: {self.score}"


def progress_path(rep, filename):
    a = rep.allocation
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"tien-do/{a.period_id}/{a.student.student_code}/{timezone.now():%Y%m%d-%H%M%S}.{ext}"


class Milestone(models.Model):
    """Mốc tiến độ của đợt (đề cương, giữa kỳ, bản nháp…) — Khoa đặt, SV báo cáo theo mốc, hệ thống nhắc trước hạn."""

    period = models.ForeignKey(RegistrationPeriod, on_delete=models.CASCADE, related_name="milestones")
    title = models.CharField("Tên mốc", max_length=120)
    description = models.TextField("Yêu cầu", blank=True)
    due_at = models.DateTimeField("Hạn")

    class Meta:
        ordering = ["due_at", "id"]
        verbose_name = verbose_name_plural = "Mốc tiến độ"

    def __str__(self):
        return self.title


class ProgressReport(models.Model):
    """Báo cáo tiến độ của SV (theo mốc hoặc cập nhật thường); GVHD nhận xét Đạt / Cần bổ sung."""

    class Review(models.TextChoices):
        PENDING = "PENDING", "Chờ nhận xét"
        OK = "OK", "Đạt"
        REVISE = "REVISE", "Cần bổ sung"

    allocation = models.ForeignKey(Allocation, on_delete=models.CASCADE, related_name="progress")
    milestone = models.ForeignKey(
        Milestone, verbose_name="Mốc", on_delete=models.SET_NULL, null=True, blank=True, related_name="reports"
    )
    done = models.TextField("Đã làm được")
    next_plan = models.TextField("Kế hoạch tiếp theo", blank=True)
    issues = models.TextField("Khó khăn, cần hỗ trợ", blank=True)
    percent = models.PositiveSmallIntegerField(
        "Mức hoàn thành (%)", validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    file = models.FileField("Tệp kèm (PDF, DOCX, ZIP)", upload_to=progress_path, max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    review = models.CharField("Đánh giá", max_length=10, choices=Review.choices, default=Review.PENDING)
    lecturer_comment = models.TextField("Nhận xét của GVHD", blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = verbose_name_plural = "Báo cáo tiến độ"

    def __str__(self):
        return f"{self.allocation.student} · {self.milestone or 'cập nhật'} · {self.percent}%"


class Deferral(models.Model):
    """Bảo lưu đồ án: SV tạm dừng — không nộp bài, không xếp hội đồng cho tới khi Khoa huỷ bảo lưu."""

    allocation = models.OneToOneField(Allocation, on_delete=models.CASCADE, related_name="deferral")
    reason = models.TextField("Lý do bảo lưu")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "Bảo lưu đồ án"

    def __str__(self):
        return f"{self.allocation.student} (bảo lưu)"
