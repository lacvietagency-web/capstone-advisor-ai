from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import User
from catalog.models import RegistrationPeriod
from thesis.models import Council


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class Ui15TheNhoLeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=3, topics=6, verbosity=0)
        period = RegistrationPeriod.objects.get()
        cls.council = Council.objects.create(
            period=period,
            name="HĐ UI15",
            room="A1",
            date=timezone.localdate(),
            start_time="08:00",
        )
        cls.users = {
            "gv": User.objects.get(username="gv001"),
            "khoa": User.objects.get(username="khoa01"),
            "qt": User.objects.create_superuser("qt_ui15", "qt_ui15@example.com", "123456"),
        }

    def test_pages_load_for_their_roles(self):
        pages = (
            ("gv", "/gv/sv-xin-huong-dan/"),
            ("khoa", f"/khoa/hoi-dong/{self.council.pk}/"),
            ("khoa", "/khoa/ra-soat-trung-lap/"),
            ("qt", "/he-thong/sao-luu/"),
        )
        for role, url in pages:
            with self.subTest(url=url):
                self.client.force_login(self.users[role])
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

    def test_public_pages_load(self):
        for url in ("/quen-mat-khau/", "/cai-app/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_backup_page_has_restore_code_block(self):
        self.client.force_login(self.users["qt"])
        with mock.patch("reports.sao_luu.list_backups", return_value=[]):
            response = self.client.get("/he-thong/sao-luu/")
        self.assertContains(response, 'class="at-code-block"')
