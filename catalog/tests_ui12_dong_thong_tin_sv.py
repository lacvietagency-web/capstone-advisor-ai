from pathlib import Path

from django.core.management import call_command
from django.test import TestCase, override_settings


@override_settings(RECOMMEND_SEMANTIC=False)
class StudentMetaPresentationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=2, lecturers=1, topics=2, verbosity=0)

    def test_student_pages_render_shared_meta_pairs(self):
        self.client.login(username="sv001", password="123456")

        for url in (
            "/trang-chu/",
            "/ho-so/",
            "/nguyen-vong/",
            "/danh-sach-de-tai/",
        ):
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)
                self.assertGreaterEqual(
                    response.content.count(b'class="at-meta-pair"'),
                    3,
                )

    def test_profile_and_preferences_templates_have_no_nbsp_separators(self):
        template_dir = Path(__file__).resolve().parents[1] / "templates" / "catalog"

        for filename in ("student_profile.html", "student_preferences.html"):
            with self.subTest(filename=filename):
                self.assertNotIn("&nbsp;|&nbsp;", (template_dir / filename).read_text())
