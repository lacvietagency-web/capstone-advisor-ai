from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Tài khoản đăng nhập. Mỗi người có đúng một vai trò; vai trò quyết định họ thấy trang nào."""

    class Role(models.TextChoices):
        STUDENT = "STUDENT", "Sinh viên"
        LECTURER = "LECTURER", "Giảng viên"
        ADMIN = "ADMIN", "Khoa"

    role = models.CharField("Vai trò", max_length=10, choices=Role.choices, default=Role.STUDENT)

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
        return self.role == self.Role.ADMIN or self.is_superuser
