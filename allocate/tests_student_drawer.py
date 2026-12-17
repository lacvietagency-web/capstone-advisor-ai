"""Kiểm thử truy cập mảnh HTML ngăn kéo chi tiết sinh viên."""

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import RegistrationPeriod, Student


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class AllocationStudentDrawerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=2, lecturers=2, topics=2, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        cls.student = Student.objects.get(user__username="sv001")
        cls.url = reverse(
            "allocation_student_detail",
            args=[cls.period.pk, cls.student.pk],
        )

    def test_faculty_direct_request_returns_to_allocation_dashboard(self):
        self.client.login(username="khoa01", password="123456")

        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            f"{reverse('allocation_dashboard')}?period_id={self.period.pk}",
            fetch_redirect_response=False,
        )

    def test_faculty_fetch_request_returns_student_drawer_fragment(self):
        self.client.login(username="khoa01", password="123456")

        response = self.client.get(self.url, HTTP_X_REQUESTED_WITH="fetch")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.student.user.get_full_name())

    def test_student_and_lecturer_cannot_access_drawer(self):
        for username in ("sv001", "gv001"):
            for headers in ({}, {"HTTP_X_REQUESTED_WITH": "fetch"}):
                with self.subTest(username=username, headers=headers):
                    self.client.login(username=username, password="123456")

                    response = self.client.get(self.url, **headers)

                    self.assertEqual(response.status_code, 403)
