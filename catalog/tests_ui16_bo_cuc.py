"""Smoke test các trang được điều chỉnh bố cục UI16."""

from django.core.management import call_command
from django.test import TestCase, override_settings

from accounts.models import User
from catalog.models import Lecturer, Student, Topic


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class Ui16BoCucPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=3, topics=6, verbosity=0)
        cls.student = Student.objects.select_related("user").get(user__username="sv001")
        cls.lecturer = Lecturer.objects.select_related("user").get(user__username="gv001")
        cls.faculty = User.objects.get(username="khoa01")
        cls.topic = Topic.objects.filter(lecturer=cls.lecturer).first()

    def test_student_can_open_topic_list(self):
        self.client.force_login(self.student.user)
        self.assertEqual(self.client.get("/danh-sach-de-tai/").status_code, 200)

    def test_lecturer_can_open_registration_drawer_and_import(self):
        self.client.force_login(self.lecturer.user)
        self.assertEqual(self.client.get(f"/de-tai/{self.topic.pk}/dang-ky/").status_code, 200)
        self.assertEqual(self.client.get("/de-tai/nhap-excel/").status_code, 200)

    def test_lecturer_can_open_profile_and_reference_form(self):
        self.client.force_login(self.lecturer.user)
        self.assertEqual(self.client.get("/ho-so-giang-vien/").status_code, 200)
        self.assertEqual(self.client.get("/tai-lieu/them/").status_code, 200)

    def test_faculty_can_open_excel_import(self):
        self.client.force_login(self.faculty)
        self.assertEqual(self.client.get("/khoa/nhap-excel/").status_code, 200)
