"""Kiểm thử biểu đồ đề tài dạng thanh ngang trên trang thống kê Khoa."""

from django.test import TestCase, override_settings

from accounts.models import User


@override_settings(RECOMMEND_SEMANTIC=False)
class TopicHorizontalChartTests(TestCase):
    """Biểu đồ đề tài phải dùng thanh ngang và nhãn đã được rút gọn trước khi khởi tạo."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="ui14_khoa",
            password="password123",
            role=User.Role.ADMIN,
        )

    def test_faculty_statistics_has_horizontal_topic_chart(self):
        self.client.force_login(self.user)

        response = self.client.get("/khoa/thong-ke/")

        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.content.count(b'indexAxis: "y"'), 2)
        self.assertContains(response, "Math.max(240, tLabels.length * 28)")
        self.assertContains(response, "tLabels = tLabels.map(function (label) {")
