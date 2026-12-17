from datetime import datetime
from zoneinfo import ZoneInfo

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from catalog.models import Lecturer, Major, Preference, RegistrationPeriod, Student, Topic


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class LoiBienNguyenVongTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        tz = ZoneInfo("Asia/Ho_Chi_Minh")
        cls.period = RegistrationPeriod.objects.create(
            name="Đợt A–Z 19",
            start_at=datetime(2026, 1, 1, tzinfo=tz),
            end_at=datetime(2027, 1, 1, tzinfo=tz),
        )
        major = Major.objects.create(name="Công nghệ thông tin")
        cls.student_user = User.objects.create_user(
            username="sv_az19", password="secret", role=User.Role.STUDENT, email="sv@example.com"
        )
        cls.student = Student.objects.create(user=cls.student_user, student_code="AZ19001", major=major, gpa="3.50")
        cls.other_students = []
        for number in (2, 3):
            user = User.objects.create_user(
                username=f"sv_az19_{number}",
                password="secret",
                role=User.Role.STUDENT,
                email=f"sv{number}@example.com",
            )
            cls.other_students.append(
                Student.objects.create(user=user, student_code=f"AZ1900{number}", major=major, gpa="3.50")
            )
        lecturer_user = User.objects.create_user(
            username="gv_az19", password="secret", role=User.Role.LECTURER, email="gv@example.com"
        )
        cls.lecturer = Lecturer.objects.create(user=lecturer_user, max_students=5)
        cls.topics = [
            Topic.objects.create(
                lecturer=cls.lecturer,
                title=f"Đề tài biên {number}",
                description="Mô tả đề tài dùng để kiểm thử lỗi biên.",
                capacity=3,
            )
            for number in (1, 2)
        ]

    def test_duyet_khi_gv_het_chi_tieu(self):
        accepted = Preference.objects.create(
            student=self.other_students[0],
            topic=self.topics[0],
            period=self.period,
            rank=1,
            status=Preference.Status.ACCEPTED,
        )
        pending = Preference.objects.create(
            student=self.other_students[1], topic=self.topics[1], period=self.period, rank=1
        )
        self.lecturer.max_students = 1
        self.lecturer.save(update_fields=["max_students"])
        self.client.force_login(self.lecturer.user)

        response = self.client.post(
            reverse("lecturer_registrations", args=[self.topics[1].pk]),
            {"preference_id": pending.pk, "action": "accept"},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "đủ chỉ tiêu")
        pending.refresh_from_db()
        accepted.refresh_from_db()
        self.assertEqual(pending.status, Preference.Status.PENDING)
        self.assertEqual(accepted.status, Preference.Status.ACCEPTED)

    def test_gui_lai_nguyen_vong(self):
        first = Preference.objects.create(
            student=self.student,
            topic=self.topics[0],
            period=self.period,
            rank=1,
            status=Preference.Status.ACCEPTED,
            lecturer_note="Tiếp tục hoàn thiện đề cương.",
            submitted=True,
        )
        second = Preference.objects.create(
            student=self.student,
            topic=self.topics[1],
            period=self.period,
            rank=2,
            status=Preference.Status.REJECTED,
            reject_reason="Cần bổ sung kỹ năng nền tảng.",
            lecturer_note="Trao đổi lại sau.",
            submitted=True,
        )
        payload = {"action": "submit", "nv1": self.topics[0].pk, "nv2": self.topics[1].pk, "nv3": ""}
        self.client.force_login(self.student_user)
        mail.outbox.clear()

        first_response = self.client.post(reverse("student_preferences"), payload)
        second_response = self.client.post(reverse("student_preferences"), payload)

        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(second_response.status_code, 302)
        saved = list(Preference.objects.filter(student=self.student, period=self.period).order_by("rank"))
        self.assertEqual([(pref.rank, pref.topic_id) for pref in saved], [(1, first.topic_id), (2, second.topic_id)])
        self.assertEqual(
            [(pref.status, pref.reject_reason, pref.lecturer_note) for pref in saved],
            [
                (Preference.Status.ACCEPTED, "", "Tiếp tục hoàn thiện đề cương."),
                (Preference.Status.REJECTED, "Cần bổ sung kỹ năng nền tảng.", "Trao đổi lại sau."),
            ],
        )
        self.assertEqual(len(mail.outbox), 0)
