from datetime import datetime
from zoneinfo import ZoneInfo

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from allocate.models import Allocation
from allocate.services import run_allocation
from catalog.models import AuditLog, Lecturer, Major, Preference, RegistrationPeriod, Student, Topic


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False, NOTIFY_EMAIL_TO="notify@example.com")
class LoiBienPhanCongTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        tz = ZoneInfo("Asia/Ho_Chi_Minh")
        cls.period = RegistrationPeriod.objects.create(
            name="Đợt phân công A–Z 19",
            start_at=datetime(2026, 1, 1, tzinfo=tz),
            end_at=datetime(2027, 1, 1, tzinfo=tz),
            status=RegistrationPeriod.Status.CLOSED,
        )
        major = Major.objects.create(name="Kỹ thuật phần mềm")
        cls.admin = User.objects.create_user(username="khoa_az19", role=User.Role.ADMIN)
        cls.lecturers = []
        for number in (1, 2):
            user = User.objects.create_user(
                username=f"gv_pc_{number}", role=User.Role.LECTURER, email=f"gv_pc_{number}@example.com"
            )
            cls.lecturers.append(Lecturer.objects.create(user=user, max_students=5))
        cls.topics = [
            Topic.objects.create(
                lecturer=cls.lecturers[0 if number != 2 else 1],
                title=f"Đề tài phân công {number}",
                description="Mô tả đề tài kiểm thử phân công.",
                capacity=5,
            )
            for number in (1, 2, 3)
        ]
        cls.students = []
        for number, topic in enumerate(cls.topics, start=1):
            user = User.objects.create_user(
                username=f"sv_pc_{number}", role=User.Role.STUDENT, email=f"sv_pc_{number}@example.com"
            )
            student = Student.objects.create(user=user, student_code=f"PC1900{number}", major=major, gpa="3.50")
            cls.students.append(student)
            Preference.objects.create(student=student, topic=topic, period=cls.period, rank=1, submitted=True)

    def test_gan_tay_khi_gv_het_chi_tieu(self):
        run_allocation(self.period, algorithm="GREEDY")
        original = Allocation.objects.get(period=self.period, student=self.students[1])
        old_topic_id = original.topic_id
        used = Allocation.objects.filter(period=self.period, topic__lecturer=self.lecturers[0]).count()
        self.lecturers[0].max_students = used
        self.lecturers[0].save(update_fields=["max_students"])
        self.client.force_login(self.admin)

        response = self.client.post(
            f"{reverse('allocation_dashboard')}?period_id={self.period.pk}",
            {"action": "manual_assign", "student_id": original.student_id, "topic_id": self.topics[2].pk},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "đã đủ chỉ tiêu")
        original.refresh_from_db()
        self.assertEqual(original.topic_id, old_topic_id)
        self.assertFalse(AuditLog.objects.filter(action="manual_assign", entity_id=str(original.pk)).exists())

    def test_phan_cong_dot_rong(self):
        tz = ZoneInfo("Asia/Ho_Chi_Minh")
        for number, algorithm, draft_only in ((1, "ILP", False), (2, "GREEDY", True)):
            with self.subTest(algorithm=algorithm, draft_only=draft_only):
                period = RegistrationPeriod.objects.create(
                    name=f"Đợt rỗng {number}",
                    start_at=datetime(2026, 2, number, tzinfo=tz),
                    end_at=datetime(2026, 3, number, tzinfo=tz),
                    status=RegistrationPeriod.Status.CLOSED,
                )
                if draft_only:
                    Preference.objects.create(
                        student=self.students[0],
                        topic=self.topics[0],
                        period=period,
                        rank=1,
                        submitted=False,
                    )

                result = run_allocation(period, algorithm=algorithm)

                period.refresh_from_db()
                self.assertEqual(result["assign"], {})
                self.assertEqual(period.status, RegistrationPeriod.Status.CLOSED)
                self.assertFalse(Allocation.objects.filter(period=period).exists())

    def test_cong_bo_dot_rong(self):
        period = RegistrationPeriod.objects.create(
            name="Đợt chưa có kết quả",
            start_at=self.period.start_at,
            end_at=self.period.end_at,
            status=RegistrationPeriod.Status.OPTIMIZED,
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            f"{reverse('allocation_dashboard')}?period_id={period.pk}",
            {"action": "publish"},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Chưa có kết quả phân công")
        period.refresh_from_db()
        self.assertEqual(period.status, RegistrationPeriod.Status.OPTIMIZED)
        self.assertFalse(AuditLog.objects.filter(action="publish_allocations", entity_id=str(period.pk)).exists())

    def test_cong_bo_hai_lan(self):
        run_allocation(self.period, algorithm="GREEDY")
        self.client.force_login(self.admin)
        mail.outbox.clear()
        url = f"{reverse('allocation_dashboard')}?period_id={self.period.pk}"
        payload = {"action": "publish"}

        first_response = self.client.post(url, payload)
        first_mail_count = len(mail.outbox)
        snapshot = list(
            Allocation.objects.filter(period=self.period)
            .order_by("student_id")
            .values_list("student_id", "topic_id", "status")
        )
        second_response = self.client.post(url, payload)

        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(second_response.status_code, 302)
        self.period.refresh_from_db()
        self.assertEqual(self.period.status, RegistrationPeriod.Status.PUBLISHED)
        self.assertGreater(first_mail_count, 0)
        self.assertEqual(len(mail.outbox), first_mail_count)
        self.assertEqual(
            list(
                Allocation.objects.filter(period=self.period)
                .order_by("student_id")
                .values_list("student_id", "topic_id", "status")
            ),
            snapshot,
        )
        self.assertEqual(
            AuditLog.objects.filter(action="publish_allocations", entity_id=str(self.period.pk)).count(),
            1,
        )
