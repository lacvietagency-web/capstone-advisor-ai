import shutil
import tempfile
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from allocate.models import Allocation
from catalog.models import Lecturer, Major, RegistrationPeriod, Student, Topic
from thesis.models import Council, CouncilMember, Defense, Grade, Submission

MEDIA_ROOT = tempfile.mkdtemp(prefix="az19-loi-bien-")


@override_settings(
    MEDIA_ROOT=MEDIA_ROOT,
    RECOMMEND_SEMANTIC=False,
    RECOMMEND_LLM=False,
    THESIS_CHECK_BACKGROUND=False,
    NOTIFY_EMAIL_TO="notify@example.com",
)
class LoiBienDoAnTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        tz = ZoneInfo("Asia/Ho_Chi_Minh")
        cls.period = RegistrationPeriod.objects.create(
            name="Đợt đồ án A–Z 19",
            start_at=datetime(2026, 1, 1, tzinfo=tz),
            end_at=datetime(2027, 1, 1, tzinfo=tz),
            status=RegistrationPeriod.Status.PUBLISHED,
            submit_deadline=datetime(2026, 12, 31, 23, 59, tzinfo=tz),
        )
        major = Major.objects.create(name="Hệ thống thông tin")
        cls.admin = User.objects.create_user(username="khoa_thesis_az19", role=User.Role.ADMIN)
        cls.lecturers = []
        for number in range(1, 7):
            user = User.objects.create_user(
                username=f"gv_thesis_{number}",
                role=User.Role.LECTURER,
                email=f"gv_thesis_{number}@example.com",
            )
            cls.lecturers.append(Lecturer.objects.create(user=user, max_students=10))
        cls.students = []
        cls.allocations = []
        for number in (1, 2):
            user = User.objects.create_user(
                username=f"sv_thesis_{number}",
                role=User.Role.STUDENT,
                email=f"sv_thesis_{number}@example.com",
            )
            student = Student.objects.create(user=user, student_code=f"TH1900{number}", major=major, gpa="3.50")
            topic = Topic.objects.create(
                lecturer=cls.lecturers[number - 1],
                title=f"Đề tài bảo vệ {number}",
                description="Mô tả đề tài dùng cho kiểm thử bảo vệ.",
                capacity=2,
            )
            cls.students.append(student)
            cls.allocations.append(
                Allocation.objects.create(
                    period=cls.period,
                    student=student,
                    topic=topic,
                    status=Allocation.Status.OFFICIAL,
                )
            )

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def _valid_upload(self):
        return {
            "report": SimpleUploadedFile("bao-cao.pdf", b"%PDF-1.4\n%%EOF", content_type="application/pdf"),
            "source_url": "https://example.com/source",
        }

    def _members(self, council, lecturers):
        roles = (
            CouncilMember.Role.CHAIR,
            CouncilMember.Role.SECRETARY,
            CouncilMember.Role.REVIEWER,
        )
        return [
            CouncilMember.objects.create(council=council, lecturer=lecturer, role=role)
            for lecturer, role in zip(lecturers, roles, strict=True)
        ]

    def _council_payload(self, name, room, defense_date, start, lecturers):
        return {
            "name": name,
            "room": room,
            "date": defense_date.isoformat(),
            "start_time": start.strftime("%H:%M"),
            "minutes_per_student": 30,
            "chair": lecturers[0].pk,
            "secretary": lecturers[1].pk,
            "reviewer": lecturers[2].pk,
        }

    def _new_council_url(self):
        return f"{reverse('council_new')}?dot={self.period.pk}"

    def test_nop_bai_chua_phan_cong(self):
        self.client.force_login(self.students[1].user)
        Allocation.objects.filter(pk=self.allocations[1].pk).delete()

        response = self.client.post(reverse("student_thesis"), self._valid_upload())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "chưa có đề tài chính thức")
        self.assertFalse(Submission.objects.exists())
        self.assertFalse(any(path.is_file() for path in Path(MEDIA_ROOT).rglob("*")))

    def test_nop_bai_dot_dong(self):
        self.period.status = RegistrationPeriod.Status.CLOSED
        self.period.save(update_fields=["status"])
        self.client.force_login(self.students[0].user)

        response = self.client.post(reverse("student_thesis"), self._valid_upload())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "chưa có đề tài chính thức")
        self.assertFalse(Submission.objects.exists())
        self.assertFalse(any(path.is_file() for path in Path(MEDIA_ROOT).rglob("*")))

    def test_cham_diem_ngoai_hoi_dong(self):
        council = Council.objects.create(
            period=self.period,
            name="Hội đồng chấm ngoài",
            room="P101",
            date=date(2026, 12, 20),
            start_time=time(8, 0),
            published_at=timezone.now(),
        )
        self._members(council, self.lecturers[2:5])
        defense = Defense.objects.create(council=council, allocation=self.allocations[0], order=1)
        self.client.force_login(self.lecturers[5].user)

        response = self.client.post(
            reverse("council_grade", args=[council.pk]),
            {f"diem-{defense.pk}": "9.0", f"nx-{defense.pk}": "Không thuộc hội đồng"},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Grade.objects.filter(defense=defense).exists())

    def test_cham_diem_da_chot(self):
        council = Council.objects.create(
            period=self.period,
            name="Hội đồng đã chốt",
            room="P102",
            date=date(2026, 12, 20),
            start_time=time(9, 0),
            published_at=timezone.now(),
            locked_at=timezone.now(),
        )
        member = self._members(council, self.lecturers[2:5])[0]
        defense = Defense.objects.create(council=council, allocation=self.allocations[0], order=1)
        grade = Grade.objects.create(defense=defense, member=member, score="7.0", comment="Điểm đã chốt")
        self.client.force_login(member.lecturer.user)

        response = self.client.post(
            reverse("council_grade", args=[council.pk]),
            {f"diem-{defense.pk}": "9.0", f"nx-{defense.pk}": "Thử sửa"},
        )

        self.assertEqual(response.status_code, 302)
        grade.refresh_from_db()
        self.assertEqual(str(grade.score), "7.0")
        self.assertEqual(grade.comment, "Điểm đã chốt")
        self.assertEqual(Grade.objects.filter(defense=defense, member=member).count(), 1)

    def test_hoi_dong_trung_phong(self):
        existing = Council.objects.create(
            period=self.period,
            name="Hội đồng phòng gốc",
            room=" P201 ",
            date=date(2026, 12, 21),
            start_time=time(8, 0),
        )
        self._members(existing, self.lecturers[:3])
        self.client.force_login(self.admin)
        before = Council.objects.count()

        response = self.client.post(
            self._new_council_url(),
            self._council_payload(
                "Hội đồng trùng phòng",
                "p201",
                date(2026, 12, 21),
                time(8, 15),
                self.lecturers[3:6],
            ),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Phòng p201 trùng giờ")
        self.assertEqual(Council.objects.count(), before)

    def test_hoi_dong_trung_thanh_vien(self):
        existing = Council.objects.create(
            period=self.period,
            name="Hội đồng thành viên gốc",
            room="P301",
            date=date(2026, 12, 22),
            start_time=time(8, 0),
        )
        self._members(existing, self.lecturers[:3])
        self.client.force_login(self.admin)
        before = Council.objects.count()

        response = self.client.post(
            self._new_council_url(),
            self._council_payload(
                "Hội đồng trùng thành viên",
                "P302",
                date(2026, 12, 22),
                time(8, 15),
                [self.lecturers[0], self.lecturers[3], self.lecturers[4]],
            ),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "trùng giờ")
        self.assertEqual(Council.objects.count(), before)

    def test_hoi_dong_khong_trung_lich(self):
        existing = Council.objects.create(
            period=self.period,
            name="Hội đồng đối chứng",
            room="P401",
            date=date(2026, 12, 23),
            start_time=time(8, 0),
        )
        self._members(existing, self.lecturers[:3])
        self.client.force_login(self.admin)
        allowed = (
            self._council_payload("Hội đồng liền kề", "P402", date(2026, 12, 23), time(8, 30), self.lecturers[:3]),
            self._council_payload("Hội đồng khác ngày", "P401", date(2026, 12, 24), time(8, 0), self.lecturers[:3]),
            self._council_payload(
                "Hội đồng không giao nhau", "P402", date(2026, 12, 23), time(8, 0), self.lecturers[3:6]
            ),
        )

        for payload in allowed:
            with self.subTest(name=payload["name"]):
                response = self.client.post(self._new_council_url(), payload)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(Council.objects.filter(period=self.period, name=payload["name"]).exists())

    def test_gui_lich_hai_lan(self):
        council = Council.objects.create(
            period=self.period,
            name="Hội đồng gửi lặp",
            room="P501",
            date=date(2026, 12, 25),
            start_time=time(8, 0),
        )
        self._members(council, self.lecturers[2:5])
        Defense.objects.create(council=council, allocation=self.allocations[0], order=1)
        self.client.force_login(self.admin)
        mail.outbox.clear()
        url = reverse("council_detail", args=[council.pk])
        payload = {"action": "gui-lich"}

        first_response = self.client.post(url, payload)
        first_mail_count = len(mail.outbox)
        council.refresh_from_db()
        first_published_at = council.published_at
        second_response = self.client.post(url, payload)

        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(second_response.status_code, 302)
        council.refresh_from_db()
        self.assertIsNotNone(first_published_at)
        self.assertGreater(first_mail_count, 0)
        # "Gửi lại lịch" sau khi đổi giờ/phòng: mail phải đi lần nữa
        self.assertEqual(len(mail.outbox), 2 * first_mail_count)
        self.assertGreaterEqual(council.published_at, first_published_at)
