from pathlib import Path

from django.conf import settings
from django.test import TestCase

from accounts.models import User
from catalog.models import Major, Student


class TroLyThanhTrenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        major = Major.objects.create(name="CNTT")
        cls.user = User.objects.create_user(
            username="sv-tro-ly-thanh-tren",
            password="x",
            role=User.Role.STUDENT,
        )
        Student.objects.create(user=cls.user, student_code="SVUI10", major=major, gpa=3.0)

    def test_student_home_has_topbar_assistant_button(self):
        self.client.login(username=self.user.username, password="x")

        response = self.client.get("/trang-chu/")

        self.assertContains(
            response,
            'id="tlTop" aria-label="Mở trợ lý ảo" title="Mở trợ lý ảo" aria-expanded="false" aria-controls="tlPanel"',
        )

    def test_login_page_has_no_topbar_assistant_button(self):
        self.assertNotContains(self.client.get("/dang-nhap/"), 'id="tlTop"')

    def test_mobile_css_hides_floating_assistant_button(self):
        css = (Path(settings.BASE_DIR) / "static/css/pages/tro-ly.css").read_text()

        self.assertIn("@media (max-width: 767.98px) {\n  #tlFab { display: none; }", css)
