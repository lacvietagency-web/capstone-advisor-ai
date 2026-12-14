from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class SystemUserManager(UserManager):
    """createsuperuser tạo tài khoản Quản trị hệ thống (không phải Sinh viên mặc định)."""

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.SYSADMIN)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """Tài khoản đăng nhập. Mỗi người có đúng một vai trò; vai trò quyết định họ thấy trang nào."""

    class Role(models.TextChoices):
        STUDENT = "STUDENT", "Sinh viên"
        LECTURER = "LECTURER", "Giảng viên"
        ADMIN = "ADMIN", "Khoa"
        SYSADMIN = "SYSADMIN", "Quản trị hệ thống"

    role = models.CharField("Vai trò", max_length=10, choices=Role.choices, default=Role.STUDENT)

    objects = SystemUserManager()

    class Meta:
        # Quyền chức năng: Khoa có tất cả; Khoa cấp thêm cho GV/cán bộ qua Nhóm quyền (trang Phân quyền)
        permissions = [
            ("phan_cong", "Chạy và công bố phân công"),
            ("nhap_lieu", "Mở đợt, nhập dữ liệu Excel"),
            ("thong_ke", "Xem thống kê, rà soát trùng, xuất báo cáo"),
            ("bai_nop", "Xem mọi bài nộp và báo cáo kiểm tra trùng"),
            ("hoi_dong", "Quản lý hội đồng bảo vệ, chốt điểm"),
            ("tai_lieu", "Quản lý mọi tài liệu tham khảo"),
            ("danh_muc", "Quản lý danh mục lĩnh vực, kỹ năng, chuyên ngành, môn học"),
            ("nguoi_dung", "Quản lý người dùng, đặt lại mật khẩu"),
            ("phan_quyen", "Phân quyền"),
        ]

    def get_full_name(self):
        """Tên kiểu Việt: Họ đệm + Tên (Django mặc định ghép ngược kiểu Tây)."""
        return f"{self.last_name} {self.first_name}".strip()

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_lecturer(self):
        return self.role == self.Role.LECTURER

    @property
    def is_faculty_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def is_system_admin(self):
        """Quản trị hệ thống: tài khoản, nhật ký, sao lưu. Không vào phần chuyên môn (phân công, điểm, bài nộp)."""
        return self.role == self.Role.SYSADMIN


class PushSubscription(models.Model):
    """Một điện thoại / trình duyệt đã bật thông báo đẩy (Web Push). Máy chủ đẩy báo hết hạn (404/410) thì xoá."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="push_subscriptions")
    endpoint = models.URLField(max_length=800, unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=60)
    user_agent = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "Thiết bị nhận thông báo"

    def __str__(self):
        return f"{self.user} · {self.user_agent[:40]}"


class MenuOverride(models.Model):
    """Khoa tuỳ biến một mục menu (trang Phân quyền → Tuỳ biến menu): đổi tên, thứ tự, ẩn. Không có dòng = mặc định.
    Ẩn chỉ bỏ khỏi menu, KHÔNG thu quyền: quyền vẫn do vai trò và Nhóm quyền quyết định."""

    key = models.CharField(max_length=40, unique=True)
    label = models.CharField("Tên hiển thị", max_length=60, blank=True)
    order = models.SmallIntegerField("Thứ tự", null=True, blank=True)
    hidden = models.BooleanField("Ẩn", default=False)

    class Meta:
        verbose_name = verbose_name_plural = "Tuỳ biến menu"

    def __str__(self):
        return self.key
