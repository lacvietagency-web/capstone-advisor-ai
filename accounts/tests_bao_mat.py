"""Minh chứng tự động cho XSS, tải tệp, quyền tải xuống và CSRF."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.utils.html import escape

from accounts.models import User
from allocate.models import Allocation
from allocate.services import publish_allocations, run_allocation
from catalog.importer import create_sample_excel
from catalog.models import AuditLog, Field, Lecturer, Preference, RegistrationPeriod, Student, Topic
from reports.models import SusResponse
from thesis.forms import MB, SubmissionForm
from thesis.models import Submission

SCRIPT = "<script>alert(1)</script>"
IMAGE = "<img src=x onerror=alert(1)>"
PDF = b"%PDF-1.4\nsecurity-test"
PPT = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1security-test"
PPTX = b"PK\x03\x04security-test"
ZIP = b"PK\x03\x04source-test"


class SecurityTestCase(TestCase):
    """Mỗi test có MEDIA_ROOT riêng; không tệp nào chạm thư mục media thật."""

    def setUp(self):
        super().setUp()
        self._media_tmp = TemporaryDirectory(prefix="dalv-security-")
        self.media_root = Path(self._media_tmp.name) / "media"
        self.media_root.mkdir()
        self._settings = override_settings(
            MEDIA_ROOT=self.media_root,
            RECOMMEND_SEMANTIC=False,
            RECOMMEND_LLM=False,
            THESIS_CHECK_BACKGROUND=False,
        )
        self._settings.enable()
        self.addCleanup(self._media_tmp.cleanup)
        self.addCleanup(self._settings.disable)

    def assert_payload_escaped(self, response, payload):
        html = response.content.decode()
        self.assertIn(str(escape(payload)), html)
        self.assertNotIn(payload, html)
        self.assertNotRegex(
            html,
            r"(?is)<script\b[^>]*>\s*alert\(1\)\s*</script>|<img\b[^>]*\bonerror\s*=\s*alert\(1\)",
        )

    @staticmethod
    def upload(name, content, content_type="application/octet-stream"):
        return SimpleUploadedFile(name, content, content_type=content_type)

    def raw_upload(self, url, field, filename, content, extra=None):
        boundary = "Az17SecurityBoundary"
        parts = []
        for key, value in (extra or {}).items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
        parts.extend(
            [
                (
                    f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; '
                    f'filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'
                ).encode(),
                content,
                f"\r\n--{boundary}--\r\n".encode(),
            ]
        )
        return self.client.generic(
            "POST",
            url,
            b"".join(parts),
            content_type=f"multipart/form-data; boundary={boundary}",
        )


class XSSSecurityTests(SecurityTestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=4, lecturers=3, topics=4, verbosity=0)
        cls.student = Student.objects.get(user__username="sv001")
        cls.period = RegistrationPeriod.objects.get()
        cls.lecturer = Lecturer.objects.get(user__username="gv001")
        cls.field = Field.objects.first()

    def test_topic_title_and_proposal_description_are_escaped(self):
        topic = Topic.objects.create(
            lecturer=self.lecturer,
            title=SCRIPT,
            description=IMAGE,
            capacity=1,
            status=Topic.Status.DRAFT,
            proposed_by=self.student,
        )
        topic.fields.add(self.field)
        Preference.objects.filter(student=self.student).delete()
        Preference.objects.create(
            student=self.student,
            period=self.period,
            topic=topic,
            rank=1,
            submitted=True,
        )
        self.client.force_login(self.student.user)

        detail = self.client.get(f"/danh-sach-de-tai/{topic.pk}/")
        self.assertEqual(detail.status_code, 200)
        self.assert_payload_escaped(detail, SCRIPT)
        self.assert_payload_escaped(detail, IMAGE)

        proposals = self.client.get("/de-xuat-de-tai/")
        self.assertEqual(proposals.status_code, 200)
        self.assert_payload_escaped(proposals, SCRIPT)

    def test_lecturer_feedback_is_escaped(self):
        pref = Preference.objects.filter(student=self.student).first()
        pref.status = Preference.Status.ACCEPTED
        pref.lecturer_note = IMAGE
        pref.save(update_fields=["status", "lecturer_note"])
        self.client.force_login(self.student.user)

        response = self.client.get("/nguyen-vong/")

        self.assertEqual(response.status_code, 200)
        self.assert_payload_escaped(response, IMAGE)

    def test_sus_note_is_escaped(self):
        SusResponse.objects.create(
            user=self.student.user,
            role="sinh_vien",
            answers=[3] * 10,
            score=50,
            note=SCRIPT,
        )
        self.client.force_login(self.student.user)

        response = self.client.get("/khao-sat-sus/")

        self.assertEqual(response.status_code, 200)
        self.assert_payload_escaped(response, SCRIPT)

    def test_submission_note_is_escaped(self):
        run_allocation(self.period, algorithm="GREEDY")
        publish_allocations(self.period)
        allocation = Allocation.objects.filter(student=self.student, topic__isnull=False).first()
        submission = Submission.objects.create(
            allocation=allocation,
            version=1,
            report="bai-nop/bao-cao.pdf",
            source_url="https://example.test/source",
            note=IMAGE,
        )
        self.client.force_login(self.student.user)

        response = self.client.get(f"/bai-nop/{submission.pk}/")

        self.assertEqual(response.status_code, 200)
        self.assert_payload_escaped(response, IMAGE)

    def test_chat_widget_uses_safe_dom_rendering(self):
        javascript = (Path(__file__).resolve().parents[1] / "static/js/tro-ly.js").read_text()

        self.assertIn('if (m.who === "me") div.textContent = m.text;', javascript)
        self.assertIn("else div.innerHTML = format(m.text);", javascript)
        self.assertIn("function esc(s)", javascript)
        self.assertIn("function inline(s) { return esc(s)", javascript)
        self.assertLess(javascript.index("function esc(s)"), javascript.index("div.innerHTML = format(m.text)"))


class FileUploadSecurityTests(SecurityTestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=3, topics=6, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        run_allocation(cls.period, algorithm="GREEDY")
        publish_allocations(cls.period)
        cls.allocation = (
            Allocation.objects.filter(topic__isnull=False)
            .select_related("student__user", "topic__lecturer__user")
            .first()
        )
        cls.khoa = User.objects.get(username="khoa01")

    def setUp(self):
        super().setUp()
        self.client.force_login(self.allocation.student.user)

    def submission_post(self, report=None, slides=None, source=None, source_url="https://example.test/source"):
        data = {"report": report or self.upload("bao-cao.pdf", PDF, "application/pdf"), "source_url": source_url}
        if slides is not None:
            data["slides"] = slides
        if source is not None:
            data["source"] = source
            data["source_url"] = ""
        with mock.patch("thesis.services.start_check"):
            return self.client.post("/nop-bai/", data)

    def assert_submission_rejected(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Submission.objects.exists())
        self.assertTrue(response.context["form"].errors)

    def test_submission_rejects_wrong_extensions(self):
        cases = [
            {"report": self.upload("bao-cao.txt", PDF, "application/pdf")},
            {"slides": self.upload("slide.docx", PPTX, "application/vnd.ms-powerpoint")},
            {"source": self.upload("source.rar", ZIP, "application/zip"), "source_url": ""},
        ]
        for data in cases:
            with self.subTest(data=tuple(data)):
                response = self.submission_post(**data)
                self.assert_submission_rejected(response)

    def test_submission_rejects_fake_content_even_with_valid_mime(self):
        cases = [
            {"report": self.upload("bao-cao.pdf", b"not-pdf", "application/pdf")},
            {"slides": self.upload("slide.pdf", b"not-pdf", "application/pdf")},
            {"slides": self.upload("slide.ppt", b"not-ppt", "application/vnd.ms-powerpoint")},
            {
                "slides": self.upload(
                    "slide.pptx",
                    b"not-pptx",
                    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                )
            },
            {"source": self.upload("source.zip", b"not-zip", "application/zip"), "source_url": ""},
        ]
        for data in cases:
            with self.subTest(data=tuple(data)):
                response = self.submission_post(**data)
                self.assert_submission_rejected(response)

    def test_submission_size_boundaries(self):
        def sized(name, head, size, content_type):
            uploaded = self.upload(name, head, content_type)
            uploaded.size = size
            return uploaded

        valid_cases = [
            {
                "data": {"source_url": "https://example.test/source"},
                "files": {"report": sized("bao-cao.pdf", PDF, 30 * MB, "application/pdf")},
            },
            {
                "data": {"source_url": "https://example.test/source"},
                "files": {
                    "report": self.upload("bao-cao.pdf", PDF, "application/pdf"),
                    "slides": sized("slide.pptx", PPTX, 30 * MB, "application/vnd.ms-powerpoint"),
                },
            },
            {
                "data": {},
                "files": {
                    "report": self.upload("bao-cao.pdf", PDF, "application/pdf"),
                    "source": sized("source.zip", ZIP, 50 * MB, "application/zip"),
                },
            },
        ]
        for case in valid_cases:
            with self.subTest(valid=tuple(case["files"])):
                form = SubmissionForm(data=case["data"], files=case["files"])
                self.assertTrue(form.is_valid(), form.errors)

        invalid_cases = [
            {
                "data": {"source_url": "https://example.test/source"},
                "files": {"report": sized("bao-cao.pdf", PDF, 30 * MB + 1, "application/pdf")},
            },
            {
                "data": {"source_url": "https://example.test/source"},
                "files": {
                    "report": self.upload("bao-cao.pdf", PDF, "application/pdf"),
                    "slides": sized("slide.pdf", PDF, 30 * MB + 1, "application/pdf"),
                },
            },
            {
                "data": {},
                "files": {
                    "report": self.upload("bao-cao.pdf", PDF, "application/pdf"),
                    "source": sized("source.zip", ZIP, 50 * MB + 1, "application/zip"),
                },
            },
        ]
        for case in invalid_cases:
            with self.subTest(invalid=tuple(case["files"])):
                form = SubmissionForm(data=case["data"], files=case["files"])
                self.assertFalse(form.is_valid())

    def test_submission_rejects_traversal_filename(self):
        outside_before = sorted(self.media_root.parent.iterdir())

        response = self.raw_upload(
            "/nop-bai/",
            "report",
            "../",
            PDF,
            {"source_url": "https://example.test/source"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Submission.objects.exists())
        self.assertEqual(sorted(self.media_root.parent.iterdir()), outside_before)
        self.assertFalse(any(self.media_root.rglob("*")))

    def test_valid_submission_control(self):
        response = self.submission_post(
            slides=self.upload(
                "slide.pptx",
                PPTX,
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            ),
            source=self.upload("source.zip", ZIP, "application/zip"),
            source_url="",
        )

        self.assertEqual(response.status_code, 302)
        submission = Submission.objects.get()
        self.assertTrue(submission.report.name.endswith("/bao-cao.pdf"))
        self.assertTrue(submission.slides.name.endswith("/slide.pptx"))
        self.assertTrue(submission.source.name.endswith("/ma-nguon.zip"))

    def import_snapshot(self):
        """Dữ liệu nghiệp vụ trước/sau một lần nhập. Không tính AuditLog: nhập hỏng vẫn phải để lại nhật ký."""
        return (
            User.objects.count(),
            Student.objects.count(),
            Topic.objects.count(),
            tuple(RegistrationPeriod.objects.values_list("pk", "status")),
        )

    def assert_import_rejected(self, response, before):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.import_snapshot(), before)

    def test_excel_import_rejects_unsafe_files_and_accepts_valid_workbook(self):
        self.client.force_login(self.khoa)
        invalid = [
            self.upload("du-lieu.txt", create_sample_excel(), "application/vnd.ms-excel"),
            self.upload(
                "du-lieu.xlsx",
                b"not-an-xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ),
            self.upload(
                "qua-lon.xlsx",
                b"x" * (5 * MB + 1),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ),
        ]
        for uploaded in invalid:
            with self.subTest(name=uploaded.name):
                before = self.import_snapshot()
                response = self.client.post("/khoa/nhap-excel/", {"file": uploaded})
                self.assert_import_rejected(response, before)

        before = self.import_snapshot()
        response = self.raw_upload("/khoa/nhap-excel/", "file", "../", create_sample_excel())
        self.assert_import_rejected(response, before)
        self.assertEqual(sorted(self.media_root.parent.iterdir()), [self.media_root])

        before_log = AuditLog.objects.count()
        response = self.client.post(
            "/khoa/nhap-excel/",
            {
                "file": self.upload(
                    "mau.xlsx",
                    create_sample_excel(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["result"]["ok"], response.context["result"]["errors"])
        self.assertGreater(sum(response.context["result"]["stats"].values()), 0)
        self.assertEqual(AuditLog.objects.count(), before_log + 1)
        self.assertTrue(AuditLog.objects.filter(action="import_excel", detail__ok=True).exists())


class FileDownloadSecurityTests(SecurityTestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=4, topics=6, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        run_allocation(cls.period, algorithm="GREEDY")
        publish_allocations(cls.period)
        cls.allocation = (
            Allocation.objects.filter(topic__isnull=False)
            .select_related("student__user", "topic__lecturer__user")
            .first()
        )
        cls.other_student = Student.objects.exclude(pk=cls.allocation.student_id).select_related("user").first()
        cls.other_lecturer = (
            Lecturer.objects.exclude(pk=cls.allocation.topic.lecturer_id).select_related("user").first()
        )
        cls.khoa = User.objects.get(username="khoa01")

    def test_submission_download_permissions(self):
        submission = Submission.objects.create(
            allocation=self.allocation,
            version=1,
            report=ContentFile(PDF, name="bao-cao.pdf"),
            slides=ContentFile(PPTX, name="slide.pptx"),
            source=ContentFile(ZIP, name="ma-nguon.zip"),
        )
        files = {"bao-cao": PDF, "slide": PPTX, "ma-nguon": ZIP}
        allowed = [self.allocation.student.user, self.allocation.topic.lecturer.user, self.khoa]
        denied = [self.other_student.user, self.other_lecturer.user]

        for user in allowed:
            self.client.force_login(user)
            for kind, expected in files.items():
                with self.subTest(user=user.username, kind=kind, allowed=True):
                    response = self.client.get(f"/bai-nop/{submission.pk}/tep/{kind}/")
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(b"".join(response.streaming_content), expected)
                    response.close()

        for user in denied:
            self.client.force_login(user)
            for kind in files:
                with self.subTest(user=user.username, kind=kind, allowed=False):
                    response = self.client.get(f"/bai-nop/{submission.pk}/tep/{kind}/")
                    self.assertEqual(response.status_code, 403)

        self.client.logout()
        for kind in files:
            with self.subTest(kind=kind, guest=True):
                response = self.client.get(f"/bai-nop/{submission.pk}/tep/{kind}/")
                self.assertEqual(response.status_code, 302)
                self.assertIn("/dang-nhap/", response["Location"])
                self.assertNotIn(PDF, response.content)


class CSRFSecurityTests(SecurityTestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=8, lecturers=4, topics=8, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        cls.student = Student.objects.get(user__username="sv001")
        cls.khoa = User.objects.get(username="khoa01")
        cls.field = Field.objects.first()
        cls.lecturer = Lecturer.objects.get(user__username="gv001")

    def setUp(self):
        super().setUp()
        self.client = Client(enforce_csrf_checks=True)

    def csrf_triplet(self, url, data_factory, snapshot, success_codes):
        before = snapshot()

        response = self.client.post(url, data_factory())
        self.assertEqual(response.status_code, 403)
        self.assertEqual(snapshot(), before)

        response = self.client.post(url, data_factory(), HTTP_X_CSRFTOKEN="A" * 32)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(snapshot(), before)

        get_response = self.client.get(url)
        self.assertLess(get_response.status_code, 400)
        token = self.client.cookies["csrftoken"].value
        data = data_factory()
        data["csrfmiddlewaretoken"] = token
        response = self.client.post(url, data)
        self.assertIn(response.status_code, success_codes)
        return response, before

    def test_proposal_requires_csrf(self):
        Preference.objects.filter(student=self.student).delete()
        self.client.force_login(self.student.user)

        def data():
            return {
                "lecturer": self.lecturer.pk,
                "title": "Đề xuất kiểm tra CSRF",
                "description": ("Ứng dụng kiểm tra CSRF với mô tả đủ dài để biểu mẫu chấp nhận và lưu dữ liệu."),
                "fields": [self.field.pk],
            }

        def snapshot():
            return (
                Topic.objects.filter(proposed_by=self.student).count(),
                Preference.objects.filter(student=self.student).count(),
                AuditLog.objects.count(),
            )

        self.csrf_triplet("/de-xuat-de-tai/", data, snapshot, (302,))
        self.assertTrue(Topic.objects.filter(proposed_by=self.student, title="Đề xuất kiểm tra CSRF").exists())

    def test_preference_registration_requires_csrf(self):
        topic_id = Preference.objects.filter(student=self.student).values_list("topic_id", flat=True).first()
        Preference.objects.filter(student=self.student).delete()
        topic = Topic.objects.get(pk=topic_id)
        self.client.force_login(self.student.user)

        def data():
            return {"nv1": topic.pk, "action": "submit"}

        def snapshot():
            return (
                tuple(Preference.objects.filter(student=self.student).values_list("topic_id", "submitted")),
                AuditLog.objects.count(),
            )

        self.csrf_triplet("/nguyen-vong/", data, snapshot, (302,))
        self.assertTrue(Preference.objects.filter(student=self.student, topic=topic, submitted=True).exists())

    def test_submission_requires_csrf(self):
        run_allocation(self.period, algorithm="GREEDY")
        publish_allocations(self.period)
        allocation = Allocation.objects.filter(topic__isnull=False).select_related("student__user").first()
        self.client.force_login(allocation.student.user)

        def data():
            return {
                "report": self.upload("bao-cao.pdf", PDF, "application/pdf"),
                "source_url": "https://example.test/source",
            }

        def snapshot():
            files = [str(p.relative_to(self.media_root)) for p in self.media_root.rglob("*") if p.is_file()]
            return Submission.objects.count(), AuditLog.objects.count(), tuple(sorted(files))

        with mock.patch("thesis.services.start_check"):
            self.csrf_triplet("/nop-bai/", data, snapshot, (302,))
        self.assertTrue(Submission.objects.filter(allocation=allocation).exists())

    def test_submission_review_requires_csrf(self):
        run_allocation(self.period, algorithm="GREEDY")
        publish_allocations(self.period)
        allocation = Allocation.objects.filter(topic__isnull=False).select_related("topic__lecturer__user").first()
        submission = Submission.objects.create(
            allocation=allocation,
            version=1,
            report="bai-nop/bao-cao.pdf",
            source_url="https://example.test/source",
            check_status=Submission.Check.DONE,
            similarity=0,
        )
        self.client.force_login(allocation.topic.lecturer.user)

        def data():
            return {"action": "duyet", "comment": "Đạt yêu cầu", "diem": "8"}

        def review_snapshot():
            current = Submission.objects.get(pk=submission.pk)
            return current.status, current.lecturer_comment, current.advisor_score, AuditLog.objects.count()

        self.csrf_triplet(f"/bai-nop/{submission.pk}/", data, review_snapshot, (302,))
        submission.refresh_from_db()
        self.assertEqual(submission.status, Submission.Status.APPROVED)

    def test_excel_import_requires_csrf(self):
        self.client.force_login(self.khoa)

        def data():
            return {
                "file": self.upload(
                    "mau.xlsx",
                    create_sample_excel(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            }

        def snapshot():
            return (
                Student.objects.count(),
                Topic.objects.count(),
                User.objects.count(),
                AuditLog.objects.count(),
            )

        response, _ = self.csrf_triplet("/khoa/nhap-excel/", data, snapshot, (200,))
        self.assertTrue(response.context["result"]["ok"], response.context["result"]["errors"])

    def test_allocation_publish_requires_csrf(self):
        run_allocation(self.period, algorithm="GREEDY")
        self.client.force_login(self.khoa)
        url = f"/khoa/phan-cong/?period_id={self.period.pk}"

        def data():
            return {"action": "publish"}

        def snapshot():
            period = RegistrationPeriod.objects.get(pk=self.period.pk)
            return (
                period.status,
                tuple(Allocation.objects.filter(period=period).values_list("pk", "status")),
                AuditLog.objects.count(),
            )

        self.csrf_triplet(url, data, snapshot, (302,))
        self.period.refresh_from_db()
        self.assertEqual(self.period.status, RegistrationPeriod.Status.PUBLISHED)

    def test_sus_requires_csrf(self):
        user = User.objects.get(username="gv002")
        self.client.force_login(user)

        def data():
            answers = {f"cau_{i}": "3" for i in range(1, 11)}
            answers["gop_y"] = "Dễ sử dụng"
            return answers

        def snapshot():
            return SusResponse.objects.filter(user=user).count(), AuditLog.objects.count()

        self.csrf_triplet("/khao-sat-sus/", data, snapshot, (302,))
        self.assertTrue(SusResponse.objects.filter(user=user, note="Dễ sử dụng").exists())
