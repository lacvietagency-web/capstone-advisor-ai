from django.conf import settings
from django.db import models


class GopY(models.Model):
    """Góp ý của giảng viên hướng dẫn gửi từ trang trình bày /trinh-bay/ (không cần đăng nhập).

    noi_dung = {"danh_gia": {phần: {"muc": ..., "ghi_chu": ...}}, "quyet_dinh": {câu: {"chon": ..., "ghi_chu": ...}},
    "gop_y": "văn bản tự do"}. bot thông báo đọc bảng này để báo chủ dự án qua Telegram.
    """

    created_at = models.DateTimeField(auto_now_add=True)
    ten = models.CharField("Người góp ý", max_length=120, blank=True)
    noi_dung = models.JSONField("Đánh giá, quyết định và góp ý")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Góp ý"
        verbose_name_plural = "Góp ý"

    def __str__(self):
        return f"Góp ý #{self.pk} · {self.ten or 'Không ghi tên'} · {self.created_at:%d/%m/%Y %H:%M}"


class SusResponse(models.Model):
    """Phiếu SUS (System Usability Scale, Brooke 1996) một người dùng tự điền trong hệ thống.

    answers: danh sách 10 số 1–5 theo thứ tự câu trong reports.sus.SUS_QUESTIONS; score: điểm SUS 0–100.
    Mỗi tài khoản một phiếu; điền lại thì ghi đè.
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sus_response")
    role = models.CharField("Vai lúc điền", max_length=20, blank=True)
    answers = models.JSONField("10 câu trả lời (1–5)")
    score = models.FloatField("Điểm SUS (0–100)")
    note = models.TextField("Góp ý thêm", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = verbose_name_plural = "Phiếu SUS"

    def __str__(self):
        return f"SUS {self.user} · {self.score:.1f}"
