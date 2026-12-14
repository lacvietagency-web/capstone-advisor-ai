"""UI-3: đưa việc chính lên gần (duyệt bài, trang chủ SV, danh sách đề tài, nút Từ chối)."""

import tempfile
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import TestCase, override_settings

from allocate.models import Allocation
from allocate.services import publish_allocations, run_allocation
from catalog.models import RegistrationPeriod, Student

from .models import Submission

TMP = tempfile.mkdtemp(prefix="dalv-ui3-")


class _Forms(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth, self.nested = 0, 0

    def handle_starttag(self, tag, attrs):
        if tag == "form":
            self.nested += bool(self.depth)
            self.depth += 1

    def handle_endtag(self, tag):
        if tag == "form":
            self.depth -= 1


def nested_forms(resp):
    p = _Forms()
    p.feed(resp.content.decode())
    return p.nested


def _ok(c):
    return c["ok"] if isinstance(c, dict) else c.ok


@override_settings(MEDIA_ROOT=TMP, RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False, THESIS_CHECK_BACKGROUND=False)
class ReviewJumpBarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=3, topics=6, verbosity=0)
        period = RegistrationPeriod.objects.get()
        run_allocation(period, algorithm="GREEDY")
        publish_allocations(period)
        cls.alloc = Allocation.objects.filter(topic__isnull=False).select_related("topic__lecturer__user").first()
        pdf = SimpleUploadedFile("bao-cao.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        cls.sub = Submission.objects.create(allocation=cls.alloc, version=1, report=pdf)

    def test_advisor_gets_jump_bar_to_review_form(self):
        self.client.force_login(self.alloc.topic.lecturer.user)
        resp = self.client.get(f"/bai-nop/{self.sub.pk}/")
        self.assertContains(resp, '<form class="at-panel" id="duyetBai"')
        self.assertContains(resp, 'data-at-jump="#duyetBai"')
        self.assertContains(resp, "Đến phần duyệt")
        self.assertEqual(nested_forms(resp), 0)

    def test_no_jump_bar_once_reviewed(self):
        Submission.objects.filter(pk=self.sub.pk).update(status="APPROVED")
        self.client.force_login(self.alloc.topic.lecturer.user)
        resp = self.client.get(f"/bai-nop/{self.sub.pk}/")
        self.assertNotContains(resp, "Đến phần duyệt")


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class StudentPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=3, topics=6, verbosity=0)
        cls.student = Student.objects.select_related("user").first()

    def test_waiting_task_is_main_button(self):
        n = {"title": "Đồ án của bạn", "text": "Hạn nộp 20/01.", "url": "/do-an/", "label": "Nộp bài, bảo vệ"}
        html = render_to_string("components/thesis_notice.html", {"n": n, "primary": True})
        self.assertIn('class="btn btn-primary at-banner-action"', html)
        html = render_to_string("components/thesis_notice.html", {"n": n})  # trang chủ GV giữ như cũ
        self.assertIn('class="btn btn-secondary btn-sm"', html)

    def home(self, completeness):
        data = {"completeness": completeness, "completeness_items": [], "completeness_hint": ""}
        self.client.force_login(self.student.user)
        with mock.patch("accounts.views.profile_completeness", return_value=data):
            resp = self.client.get("/trang-chu/")
        self.assertEqual(resp.status_code, 200)
        return resp

    def test_full_profile_becomes_link(self):
        self.assertContains(self.home(100), 'class="pg-07-link-profile"')
        resp = self.home(75)
        self.assertContains(resp, 'class="btn btn-secondary pg-07-btn-profile"')
        self.assertContains(resp, "Hồ sơ năng lực")

    def test_topic_list_filter_toggle_cards_and_reasons(self):
        self.client.force_login(self.student.user)
        resp = self.client.get("/danh-sach-de-tai/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'id="topicFilters"')
        self.assertContains(resp, 'data-at-toggle="#topicFilters"')
        self.assertEqual(nested_forms(resp), 0)
        topics = list(resp.context["topics"])
        eligible = sum(not t.ineligible_reason for t in topics) if resp.context["open_period"] else 0
        self.assertContains(resp, "pg-10-btn-reg", count=eligible)  # Đăng ký là nút chính trên thẻ
        fails = sum(1 for t in topics if t.ineligible_reason for c in getattr(t, "eligibility", []) if not _ok(c))
        self.assertContains(resp, 'class="pg-10-reason"', count=2 * fails)  # bảng và thẻ, mỗi lý do một dòng

    def test_filters_open_when_one_is_chosen(self):
        self.client.force_login(self.student.user)
        resp = self.client.get("/danh-sach-de-tai/?difficulty=1")
        self.assertContains(resp, 'class="pg-10-filter-bar is-open"')


class StaticRulesTests(TestCase):
    base = Path(settings.BASE_DIR)

    def test_reject_uses_x_icon(self):
        html = (self.base / "templates/catalog/lecturer_registrations.html").read_text(encoding="utf-8")
        self.assertNotIn('name="trash-2" size=16 %} Từ chối', html)
        self.assertIn('name="x" size=16 %} Từ chối', html)

    def test_preferences_labels_wrap(self):
        css = (self.base / "static/css/pages/sv-b.css").read_text(encoding="utf-8")
        self.assertIn(".pg-09 .eligibility-label { white-space: normal;", css)
        self.assertNotIn("text-overflow: ellipsis; }\n.pg-09 .eligibility-value", css)
