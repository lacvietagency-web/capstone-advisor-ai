"""Kiểm thử xuyên suốt vòng đời một đồ án qua Sinh viên, Giảng viên, Khoa và Quản trị."""

import io
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook
from pypdf import PdfWriter

from accounts.models import User
from allocate.models import Allocation
from catalog.models import (
    AuditLog,
    Course,
    Field,
    Lecturer,
    Major,
    Preference,
    RegistrationPeriod,
    Skill,
    Student,
    StudentCourseResult,
    StudentInterest,
    StudentSkill,
    Topic,
    TopicPrerequisite,
    TopicSkill,
)
from recommend.engine import Profile, eligible
from thesis.models import Council, CouncilMember, Defense, Grade, Milestone, ProgressReport, Submission


class TestVongDoiDoAn(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.major = Major.objects.create(name="Công nghệ phần mềm")
        cls.field = Field.objects.create(name="Phát triển ứng dụng Web")
        cls.skill = Skill.objects.create(name="Django", field=cls.field)
        cls.course = Course.objects.create(code="WEB401", name="Phát triển ứng dụng Web", field=cls.field)

        cls.faculty = User.objects.create_user(
            username="khoa_xuyen_suot",
            role=User.Role.ADMIN,
            first_name="Giáo vụ",
            last_name="Khoa",
        )
        cls.system_admin = User.objects.create_user(
            username="quan_tri_xuyen_suot",
            role=User.Role.SYSADMIN,
            first_name="Quản trị",
            last_name="Phạm",
        )
        cls.student_user = User.objects.create_user(
            username="sv_xuyen_suot",
            role=User.Role.STUDENT,
            first_name="An",
            last_name="Nguyễn Văn",
            email="an@example.test",
        )
        cls.student = Student.objects.create(
            user=cls.student_user,
            student_code="SV-AZ18",
            major=cls.major,
            gpa=Decimal("3.40"),
            failed_courses=0,
            tuition_owed=0,
        )
        StudentCourseResult.objects.create(
            student=cls.student,
            course=cls.course,
            score=Decimal("8.50"),
        )

        advisor_user = User.objects.create_user(
            username="gvhd_xuyen_suot",
            role=User.Role.LECTURER,
            first_name="Minh",
            last_name="Trần",
            email="gvhd@example.test",
        )
        cls.advisor = Lecturer.objects.create(
            user=advisor_user,
            department="Công nghệ phần mềm",
            max_students=1,
            academic_title="TS.",
        )
        cls.advisor.fields.add(cls.field)

        cls.graders = []
        for number, first_name in enumerate(("Hà", "Bình", "Chi"), start=1):
            user = User.objects.create_user(
                username=f"gv_cham_{number}",
                role=User.Role.LECTURER,
                first_name=first_name,
                last_name="Nguyễn",
                email=f"gv{number}@example.test",
            )
            lecturer = Lecturer.objects.create(
                user=user,
                department="Hệ thống thông tin",
                max_students=5,
                academic_title="ThS.",
            )
            lecturer.fields.add(cls.field)
            cls.graders.append(lecturer)

        cls.topic = Topic.objects.create(
            lecturer=cls.advisor,
            title="Hệ thống tư vấn đồ án xuyên suốt",
            description="Xây dựng hệ thống Web hỗ trợ sinh viên đăng ký, thực hiện và bảo vệ đồ án.",
            objectives="Kiểm chứng đầy đủ vòng đời đồ án.",
            technologies="Django, Bootstrap",
            min_gpa=Decimal("2.50"),
            capacity=1,
            status=Topic.Status.OPEN,
        )
        cls.topic.fields.add(cls.field)
        TopicSkill.objects.create(
            topic=cls.topic,
            skill=cls.skill,
            required_level=3,
            weight=1,
            is_mandatory=True,
        )
        TopicPrerequisite.objects.create(
            topic=cls.topic,
            course=cls.course,
            min_score=Decimal("7.00"),
        )

    def setUp(self):
        super().setUp()
        self._media_tmp = TemporaryDirectory(prefix="dalv-xuyen-suot-")
        self.media_root = Path(self._media_tmp.name) / "media"
        self.media_root.mkdir()
        self._settings = override_settings(
            MEDIA_ROOT=self.media_root,
            RECOMMEND_SEMANTIC=False,
            RECOMMEND_LLM=False,
            THESIS_CHECK_BACKGROUND=False,
            THESIS_AI_REVIEW=False,
        )
        self._settings.enable()
        self.addCleanup(self._media_tmp.cleanup)
        self.addCleanup(self._settings.disable)

        self.faculty_client = self._client_for(self.faculty)
        self.system_admin_client = self._client_for(self.system_admin)
        self.student_client = self._client_for(self.student_user)
        self.advisor_client = self._client_for(self.advisor.user)
        self.grader_clients = {lecturer.pk: self._client_for(lecturer.user) for lecturer in self.graders}

    @staticmethod
    def _client_for(user):
        client = Client()
        client.force_login(user)
        return client

    def _assert_redirect(self, response, expected, step):
        self.assertEqual(response.status_code, 302, f"{step}: phải chuyển hướng sau khi xử lý thành công")
        self.assertEqual(response.headers["Location"], expected, f"{step}: sai đích chuyển hướng")

    @staticmethod
    def _pdf_upload():
        output = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        writer.write(output)
        return SimpleUploadedFile(
            "bao-cao-do-an.pdf",
            output.getvalue(),
            content_type="application/pdf",
        )

    def test_vong_doi_do_an_hoan_chinh(self):
        self._buoc_01_khoa_mo_dot()
        self._buoc_02_sinh_vien_khai_ho_so()
        self._buoc_03_sinh_vien_gui_nguyen_vong()
        self._buoc_04_giang_vien_duyet_nguyen_vong()
        self._buoc_05_khoa_chay_phan_cong()
        self._buoc_06_sinh_vien_xem_truoc_cong_bo()
        self._buoc_07_khoa_cong_bo()
        self._buoc_08_sinh_vien_xem_ket_qua()
        self._buoc_09_sinh_vien_bao_tien_do()
        self._buoc_10_sinh_vien_nop_bai()
        self._buoc_11_gvhd_duyet_bai()
        self._buoc_12_khoa_lap_hoi_dong_va_cong_bo_lich()
        self._buoc_13_thanh_vien_hoi_dong_cham()
        self._buoc_14_khoa_chot_diem()
        self._buoc_15_quan_tri_xem_nhat_ky()
        self._buoc_16_quan_tri_xuat_excel()

    def _buoc_01_khoa_mo_dot(self):
        step = "Bước 01"
        self.start_at = timezone.localtime().replace(second=0, microsecond=0) - timedelta(hours=1)
        self.end_at = self.start_at + timedelta(days=7)
        self.submit_deadline = self.end_at + timedelta(days=45)
        response = self.faculty_client.post(
            reverse("faculty_period_new"),
            {
                "name": "Đợt đồ án A–Z 18",
                "start_at": self.start_at.strftime("%Y-%m-%dT%H:%M"),
                "end_at": self.end_at.strftime("%Y-%m-%dT%H:%M"),
                "status": RegistrationPeriod.Status.OPEN,
                "min_gpa": "2.50",
                "max_failed_courses": "1",
                "require_tuition_paid": "on",
                "submit_deadline": self.submit_deadline.strftime("%Y-%m-%dT%H:%M"),
                "advisor_weight": "20",
            },
        )
        self._assert_redirect(response, reverse("home"), step)

        self.period = RegistrationPeriod.objects.get(name="Đợt đồ án A–Z 18")
        self.assertEqual(self.period.status, RegistrationPeriod.Status.OPEN, f"{step}: đợt phải đang mở")
        self.assertEqual(
            timezone.localtime(self.period.start_at).strftime("%Y-%m-%dT%H:%M"),
            self.start_at.strftime("%Y-%m-%dT%H:%M"),
            f"{step}: sai thời điểm bắt đầu",
        )
        self.assertEqual(
            timezone.localtime(self.period.end_at).strftime("%Y-%m-%dT%H:%M"),
            self.end_at.strftime("%Y-%m-%dT%H:%M"),
            f"{step}: sai hạn đăng ký",
        )
        self.assertEqual(
            timezone.localtime(self.period.submit_deadline).strftime("%Y-%m-%dT%H:%M"),
            self.submit_deadline.strftime("%Y-%m-%dT%H:%M"),
            f"{step}: sai hạn nộp bài",
        )

    def _buoc_02_sinh_vien_khai_ho_so(self):
        step = "Bước 02"
        response = self.student_client.post(
            reverse("student_profile"),
            {
                "email": "an.az18@example.test",
                "phone": "0912345678",
                "about": "Em đã phát triển ứng dụng Django và muốn xây dựng hệ thống hỗ trợ quản lý đồ án.",
                "skills-TOTAL_FORMS": "1",
                "skills-INITIAL_FORMS": "0",
                "skills-MIN_NUM_FORMS": "0",
                "skills-MAX_NUM_FORMS": "1000",
                "skills-0-skill": str(self.skill.pk),
                "skills-0-level": "4",
                "interest-shown": "1",
                "interest-picked": [str(self.field.pk)],
            },
        )
        self._assert_redirect(response, reverse("student_profile"), step)

        self.student.refresh_from_db()
        self.student_user.refresh_from_db()
        self.assertIn("ứng dụng Django", self.student.about, f"{step}: phần giới thiệu chưa được lưu")
        self.assertEqual(self.student.phone, "0912345678", f"{step}: số điện thoại chưa được lưu")
        self.assertEqual(self.student_user.email, "an.az18@example.test", f"{step}: email chưa được lưu")
        self.assertTrue(
            StudentSkill.objects.filter(student=self.student, skill=self.skill, level=4).exists(),
            f"{step}: kỹ năng chưa được lưu",
        )
        self.assertTrue(
            StudentInterest.objects.filter(student=self.student, field=self.field, level=3).exists(),
            f"{step}: lĩnh vực quan tâm chưa được lưu",
        )
        self.assertEqual(self.period.unmet_conditions(self.student), [], f"{step}: sinh viên phải đủ điều kiện đợt")
        self.assertTrue(eligible(Profile(self.student), self.topic)[0], f"{step}: sinh viên phải đủ điều kiện đề tài")

    def _buoc_03_sinh_vien_gui_nguyen_vong(self):
        step = "Bước 03"
        response = self.student_client.post(
            reverse("student_preferences"),
            {
                "action": "submit",
                "nv1": str(self.topic.pk),
                "nv2": "",
                "nv3": "",
            },
        )
        self._assert_redirect(response, reverse("student_preferences"), step)

        self.preference = Preference.objects.get(student=self.student, period=self.period)
        self.assertEqual(self.preference.topic, self.topic, f"{step}: sai đề tài nguyện vọng")
        self.assertEqual(self.preference.rank, 1, f"{step}: sai thứ tự nguyện vọng")
        self.assertEqual(self.preference.status, Preference.Status.PENDING, f"{step}: phải chờ duyệt")
        self.assertTrue(self.preference.submitted, f"{step}: nguyện vọng phải được nộp chính thức")
        self.assertIsNotNone(self.preference.submitted_at, f"{step}: thiếu thời điểm nộp")

    def _buoc_04_giang_vien_duyet_nguyen_vong(self):
        step = "Bước 04"
        url = reverse("lecturer_registrations", args=[self.topic.pk])
        response = self.advisor_client.post(
            url,
            {
                "action": "ACCEPT",
                "preference_id": str(self.preference.pk),
                "note": "Sinh viên đáp ứng yêu cầu của đề tài.",
            },
        )
        self._assert_redirect(response, url, step)

        self.preference.refresh_from_db()
        self.assertEqual(self.preference.status, Preference.Status.ACCEPTED, f"{step}: nguyện vọng chưa được đồng ý")
        self.assertEqual(
            self.preference.lecturer_note,
            "Sinh viên đáp ứng yêu cầu của đề tài.",
            f"{step}: nhận xét giảng viên chưa được lưu",
        )

    def _buoc_05_khoa_chay_phan_cong(self):
        step = "Bước 05"
        url = f"{reverse('allocation_dashboard')}?period_id={self.period.pk}"
        response = self.faculty_client.post(url, {"action": "run_greedy"})
        self._assert_redirect(response, url, step)

        self.period.refresh_from_db()
        self.allocation = Allocation.objects.select_related("topic__lecturer").get(
            period=self.period,
            student=self.student,
        )
        self.assertEqual(self.period.status, RegistrationPeriod.Status.OPTIMIZED, f"{step}: đợt chưa ở trạng thái nháp")
        self.assertEqual(self.allocation.topic, self.topic, f"{step}: phân công sai đề tài")
        self.assertEqual(self.allocation.topic.lecturer, self.advisor, f"{step}: phân công sai GVHD")
        self.assertEqual(self.allocation.preference_rank, 1, f"{step}: phải đạt nguyện vọng 1")
        self.assertEqual(self.allocation.status, Allocation.Status.DRAFT, f"{step}: kết quả phải là bản nháp")
        topic_load = Allocation.objects.filter(period=self.period, topic=self.topic).count()
        advisor_load = Allocation.objects.filter(period=self.period, topic__lecturer=self.advisor).count()
        self.assertLessEqual(topic_load, self.topic.capacity, f"{step}: vượt sức chứa đề tài")
        self.assertLessEqual(advisor_load, self.advisor.max_students, f"{step}: vượt chỉ tiêu GVHD")

    def _buoc_06_sinh_vien_xem_truoc_cong_bo(self):
        step = "Bước 06"
        url = f"{reverse('student_allocation_result')}?period_id={self.period.pk}"
        response = self.student_client.get(url)
        self.assertEqual(response.status_code, 200, f"{step}: trang kết quả phải trả HTTP 200")
        self.assertFalse(response.context["is_published"], f"{step}: không được coi bản nháp là kết quả chính thức")
        self.assertIsNone(response.context["allocation"], f"{step}: không được đưa phân công nháp vào ngữ cảnh")
        self.assertIsNone(response.context["topic"], f"{step}: không được lộ đề tài được phân trước công bố")
        self.assertContains(response, "Hội đồng Khoa đang thẩm định phân công", msg_prefix=step)
        self.assertNotContains(response, "Kết quả phân công chính thức", msg_prefix=step)

    def _buoc_07_khoa_cong_bo(self):
        step = "Bước 07"
        url = f"{reverse('allocation_dashboard')}?period_id={self.period.pk}"
        response = self.faculty_client.post(url, {"action": "publish"})
        self._assert_redirect(response, url, step)

        self.period.refresh_from_db()
        self.allocation.refresh_from_db()
        self.assertEqual(self.period.status, RegistrationPeriod.Status.PUBLISHED, f"{step}: đợt chưa được công bố")
        self.assertEqual(self.allocation.status, Allocation.Status.OFFICIAL, f"{step}: phân công chưa chính thức")
        self.assertTrue(
            AuditLog.objects.filter(
                user=self.faculty,
                action="publish_allocations",
                entity="RegistrationPeriod",
                entity_id=str(self.period.pk),
            ).exists(),
            f"{step}: thiếu nhật ký công bố",
        )

    def _buoc_08_sinh_vien_xem_ket_qua(self):
        step = "Bước 08"
        url = f"{reverse('student_allocation_result')}?period_id={self.period.pk}"
        response = self.student_client.get(url)
        self.assertEqual(response.status_code, 200, f"{step}: trang kết quả phải trả HTTP 200")
        self.assertTrue(response.context["is_published"], f"{step}: kết quả phải được đánh dấu đã công bố")
        self.assertEqual(response.context["topic"], self.topic, f"{step}: hiển thị sai đề tài")
        self.assertEqual(response.context["lecturer"], self.advisor, f"{step}: hiển thị sai GVHD")
        self.assertContains(response, self.topic.title, msg_prefix=step)
        self.assertContains(response, self.advisor.user.get_full_name(), msg_prefix=step)
        self.assertContains(response, "Kết quả phân công chính thức", msg_prefix=step)

    def _buoc_09_sinh_vien_bao_tien_do(self):
        step = "Bước 09"
        milestone_url = f"{reverse('faculty_progress')}?dot={self.period.pk}"
        due_at = timezone.localtime() + timedelta(days=10)
        response = self.faculty_client.post(
            milestone_url,
            {
                "moc-title": "Hoàn thành bản mẫu",
                "moc-due_at": due_at.strftime("%Y-%m-%dT%H:%M"),
                "moc-description": "Hoàn thành luồng nghiệp vụ chính.",
            },
        )
        self._assert_redirect(response, milestone_url, step)
        self.milestone = Milestone.objects.get(period=self.period, title="Hoàn thành bản mẫu")

        response = self.student_client.post(
            reverse("student_progress"),
            {
                "milestone": str(self.milestone.pk),
                "percent": "45",
                "done": "Đã hoàn thành đăng nhập và đăng ký đề tài.",
                "next_plan": "Hoàn thành chức năng hội đồng.",
                "issues": "Cần thống nhất biểu mẫu chấm điểm.",
            },
        )
        self._assert_redirect(response, reverse("student_progress"), step)

        self.progress = ProgressReport.objects.get(allocation=self.allocation)
        self.assertEqual(self.progress.milestone, self.milestone, f"{step}: sai mốc tiến độ")
        self.assertEqual(self.progress.percent, 45, f"{step}: sai phần trăm hoàn thành")
        self.assertEqual(
            self.progress.done,
            "Đã hoàn thành đăng nhập và đăng ký đề tài.",
            f"{step}: sai nội dung báo cáo",
        )
        self.assertEqual(self.progress.allocation.student, self.student, f"{step}: sai chủ sở hữu báo cáo")

        response = self.student_client.get(reverse("student_progress"))
        self.assertEqual(response.status_code, 200, f"{step}: trang tiến độ phải trả HTTP 200")
        self.assertContains(response, self.milestone.title, msg_prefix=step)
        self.assertContains(response, self.progress.done, msg_prefix=step)

    def _buoc_10_sinh_vien_nop_bai(self):
        step = "Bước 10"
        response = self.student_client.post(
            reverse("student_thesis"),
            {
                "report": self._pdf_upload(),
                "source_url": "https://example.test/sv-az18/source",
                "note": "Bản nộp dùng cho vòng kiểm thử xuyên suốt.",
            },
        )
        self._assert_redirect(response, reverse("student_thesis"), step)

        self.submission = Submission.objects.get(allocation=self.allocation)
        self.assertEqual(self.submission.student, self.student, f"{step}: bản nộp thuộc sai sinh viên")
        self.assertEqual(self.submission.version, 1, f"{step}: sai phiên bản bản nộp")
        self.assertEqual(self.submission.status, Submission.Status.PENDING, f"{step}: bản nộp phải chờ duyệt")
        self.assertTrue(
            self.submission.report.storage.exists(self.submission.report.name),
            f"{step}: tệp báo cáo không tồn tại trong storage",
        )
        self.assertTrue(Path(self.submission.report.path).is_file(), f"{step}: tệp báo cáo không có trong MEDIA_ROOT")

    def _buoc_11_gvhd_duyet_bai(self):
        step = "Bước 11"
        url = reverse("submission_detail", args=[self.submission.pk])
        response = self.advisor_client.post(
            url,
            {
                "action": "duyet",
                "comment": "Báo cáo đáp ứng yêu cầu để bảo vệ.",
                "diem": "9,0",
            },
        )
        self._assert_redirect(response, url, step)

        self.submission.refresh_from_db()
        self.assertEqual(self.submission.status, Submission.Status.APPROVED, f"{step}: bài chưa được duyệt")
        self.assertEqual(self.submission.advisor_score, Decimal("9.0"), f"{step}: sai điểm GVHD")
        self.assertEqual(
            self.submission.lecturer_comment,
            "Báo cáo đáp ứng yêu cầu để bảo vệ.",
            f"{step}: nhận xét GVHD chưa được lưu",
        )
        self.assertIsNotNone(self.submission.reviewed_at, f"{step}: thiếu thời điểm duyệt")

    def _buoc_12_khoa_lap_hoi_dong_va_cong_bo_lich(self):
        step = "Bước 12"
        self.defense_date = timezone.localdate() + timedelta(days=14)
        create_url = f"{reverse('council_new')}?dot={self.period.pk}"
        response = self.faculty_client.post(
            create_url,
            {
                "name": "Hội đồng A–Z 18",
                "room": "P.201",
                "date": self.defense_date.isoformat(),
                "start_time": "08:00",
                "minutes_per_student": "30",
                "chair": str(self.graders[0].pk),
                "secretary": str(self.graders[1].pk),
                "reviewer": str(self.graders[2].pk),
            },
        )
        self.council = Council.objects.get(period=self.period, name="Hội đồng A–Z 18")
        detail_url = reverse("council_detail", args=[self.council.pk])
        self._assert_redirect(response, detail_url, step)

        expected_roles = {
            self.graders[0].pk: CouncilMember.Role.CHAIR,
            self.graders[1].pk: CouncilMember.Role.SECRETARY,
            self.graders[2].pk: CouncilMember.Role.REVIEWER,
        }
        actual_roles = dict(self.council.members.values_list("lecturer_id", "role"))
        self.assertEqual(actual_roles, expected_roles, f"{step}: sai thành viên hoặc vai trò hội đồng")

        response = self.faculty_client.post(
            detail_url,
            {"action": "them-sv", "allocation_id": str(self.allocation.pk)},
        )
        self._assert_redirect(response, detail_url, step)
        self.defense = Defense.objects.get(council=self.council, allocation=self.allocation)
        self.assertEqual(self.defense.order, 1, f"{step}: sai thứ tự bảo vệ")
        self.assertEqual(self.defense.start.strftime("%H:%M"), "08:00", f"{step}: sai giờ bảo vệ")

        response = self.faculty_client.get(detail_url)
        self.assertEqual(response.status_code, 200, f"{step}: trang hội đồng phải trả HTTP 200")
        self.assertContains(response, self.student.student_code, msg_prefix=step)
        self.assertContains(response, self.topic.title, msg_prefix=step)

        response = self.faculty_client.post(detail_url, {"action": "gui-lich"})
        self._assert_redirect(response, detail_url, step)
        self.council.refresh_from_db()
        self.assertIsNotNone(self.council.published_at, f"{step}: lịch hội đồng chưa được công bố")

        response = self.student_client.get(reverse("student_thesis"))
        self.assertEqual(response.status_code, 200, f"{step}: sinh viên phải xem được trang nộp bài")
        self.assertContains(response, self.council.name, msg_prefix=step)
        self.assertContains(response, self.council.room, msg_prefix=step)

    def _buoc_13_thanh_vien_hoi_dong_cham(self):
        step = "Bước 13"
        scores = ("7.0", "8.0", "9.0")
        for lecturer, score in zip(self.graders, scores, strict=True):
            client = self.grader_clients[lecturer.pk]
            url = reverse("council_grade", args=[self.council.pk])
            response = client.get(url)
            self.assertEqual(response.status_code, 200, f"{step}: thành viên phải mở được phiếu chấm")
            self.assertContains(response, self.student.student_code, msg_prefix=step)

            response = client.post(
                url,
                {
                    f"diem-{self.defense.pk}": score,
                    f"nx-{self.defense.pk}": f"Nhận xét của {lecturer.user.get_full_name()}",
                },
            )
            self._assert_redirect(response, url, step)
            member = CouncilMember.objects.get(council=self.council, lecturer=lecturer)
            grade = Grade.objects.get(defense=self.defense, member=member)
            self.assertEqual(grade.score, Decimal(score), f"{step}: lưu sai điểm của {lecturer}")
            self.assertEqual(grade.member.lecturer, lecturer, f"{step}: lưu sai người chấm")

        self.assertEqual(self.defense.grades.count(), 3, f"{step}: phải có đủ ba bản ghi điểm")
        grader_ids = set(self.defense.grades.values_list("member__lecturer_id", flat=True))
        self.assertEqual(grader_ids, {lecturer.pk for lecturer in self.graders}, f"{step}: sai tập người chấm")

    def _buoc_14_khoa_chot_diem(self):
        step = "Bước 14"
        url = reverse("council_detail", args=[self.council.pk])
        response = self.faculty_client.post(url, {"action": "chot-diem"})
        self._assert_redirect(response, url, step)

        self.council.refresh_from_db()
        self.defense.refresh_from_db()
        expected_council = ((Decimal("7.0") + Decimal("8.0") + Decimal("9.0")) / Decimal(3)).quantize(Decimal("0.1"))
        expected_total = ((Decimal(20) * Decimal("9.0") + Decimal(80) * expected_council) / Decimal(100)).quantize(
            Decimal("0.1")
        )
        self.assertIsNotNone(self.council.locked_at, f"{step}: hội đồng chưa được khóa")
        self.assertEqual(self.defense.final_score, expected_council, f"{step}: sai điểm trung bình hội đồng")
        self.assertEqual(self.defense.total_score, expected_total, f"{step}: sai điểm tổng hợp")

        response = self.student_client.get(reverse("student_thesis"))
        self.assertEqual(response.status_code, 200, f"{step}: sinh viên phải xem được kết quả")
        shown_defense = response.context["defense"]
        self.assertEqual(shown_defense.final_score, expected_council, f"{step}: hiển thị sai điểm hội đồng")
        self.assertEqual(shown_defense.total_score, expected_total, f"{step}: hiển thị sai điểm tổng kết")

    def _buoc_15_quan_tri_xem_nhat_ky(self):
        step = "Bước 15"
        url = f"{reverse('system_log')}?nguoi={self.faculty.pk}&viec=lock_council"
        response = self.system_admin_client.get(url)
        self.assertEqual(response.status_code, 200, f"{step}: trang nhật ký phải trả HTTP 200")
        self.assertContains(response, "Chốt điểm hội đồng", msg_prefix=step)
        self.assertContains(response, self.faculty.get_full_name(), msg_prefix=step)

        self.lock_log = AuditLog.objects.get(
            user=self.faculty,
            action="lock_council",
            entity="Council",
            entity_id=str(self.council.pk),
        )
        self.assertEqual(self.lock_log.user, self.faculty, f"{step}: nhật ký ghi sai tài khoản thực hiện")

    def _buoc_16_quan_tri_xuat_excel(self):
        step = "Bước 16"
        url = f"{reverse('system_log')}?nguoi={self.faculty.pk}&viec=lock_council&xuat=xlsx"
        response = self.system_admin_client.get(url)
        self.assertEqual(response.status_code, 200, f"{step}: xuất Excel phải trả HTTP 200")

        workbook = load_workbook(io.BytesIO(response.content), read_only=True, data_only=True)
        self.addCleanup(workbook.close)
        self.assertIn("Nhật ký", workbook.sheetnames, f"{step}: thiếu sheet Nhật ký")
        worksheet = workbook["Nhật ký"]
        rows = worksheet.iter_rows(values_only=True)
        self.assertEqual(
            next(rows),
            ("Thời điểm", "Người làm", "Việc", "Đối tượng"),
            f"{step}: sai tiêu đề workbook",
        )
        data = next(rows)
        self.assertEqual(data[1], self.faculty.get_full_name(), f"{step}: Excel ghi sai người thực hiện")
        self.assertEqual(data[2], "Chốt điểm hội đồng", f"{step}: Excel ghi sai sự kiện nghiệp vụ")
        self.assertEqual(
            data[3],
            f"Hội đồng bảo vệ #{self.council.pk}",
            f"{step}: Excel ghi sai đối tượng nghiệp vụ",
        )
        self.assertIsNone(next(rows, None), f"{step}: bộ lọc Excel phải chỉ có sự kiện cần kiểm chứng")
