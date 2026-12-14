"""UI-2: trên điện thoại bảng thành thẻ; mỗi ô mang tên cột của nó (data-label) để hiện trong thẻ."""

import re
from datetime import date, time
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from allocate.models import Allocation
from allocate.services import publish_allocations, run_allocation
from catalog.models import Lecturer, RegistrationPeriod

from . import services
from .models import Council, CouncilMember


def _flat(text):
    return re.sub(r"\s+", "", text)


class _Cards(HTMLParser):
    """Đọc các bảng có lớp at-table--cards: tiêu đề cột, từng ô (thuộc tính và chữ), số form lồng nhau."""

    def __init__(self):
        super().__init__()
        self.tables, self.cur, self.cell, self.forms, self.nested = [], None, None, 0, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.nested += bool(self.forms)
            self.forms += 1
        if tag == "table" and "at-table--cards" in (a.get("class") or "").split():
            self.cur = {"heads": [], "rows": []}
            self.tables.append(self.cur)
        elif self.cur is None:
            return
        elif tag == "tr":
            self.cur["rows"].append([])
        elif tag in ("th", "td"):
            self.cell = {"tag": tag, "attrs": a, "text": ""}

    def handle_endtag(self, tag):
        if tag == "form":
            self.forms -= 1
        if self.cur is None:
            return
        if tag == "table":
            self.cur = None
        elif tag in ("th", "td") and self.cell:
            if tag == "th":
                self.cur["heads"].append(_flat(self.cell["text"]))
            else:
                self.cur["rows"][-1].append(self.cell)
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell["text"] += data


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class CardTableTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=4, topics=6, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        run_allocation(cls.period, algorithm="GREEDY")
        publish_allocations(cls.period)
        cls.khoa = get_user_model().objects.get(username="khoa01")
        cls.alloc = Allocation.objects.filter(topic__isnull=False).select_related("topic__lecturer__user").first()
        lecs = list(Lecturer.objects.exclude(pk=cls.alloc.topic.lecturer_id).select_related("user")[:3])
        cls.member = lecs[0].user
        cls.council = Council.objects.create(
            period=cls.period,
            name="HĐ Thẻ",
            room="P.204",
            date=date(2027, 1, 24),
            start_time=time(8, 0),
            published_at=timezone.now(),
        )
        for lec, role in zip(lecs, ["CHAIR", "SECRETARY", "REVIEWER"], strict=True):
            CouncilMember.objects.create(council=cls.council, lecturer=lec, role=role)
        services.add_defense(cls.council, cls.alloc)

    def check(self, user, url):
        """Trang có đúng một bảng thẻ, có ít nhất một hàng dữ liệu, mọi ô dữ liệu có tên cột trùng tiêu đề."""
        self.client.force_login(user)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200, url)
        p = _Cards()
        p.feed(resp.content.decode())
        self.assertEqual(p.nested, 0, f"form lồng nhau ở {url}")
        self.assertEqual(len(p.tables), 1, url)
        t = p.tables[0]
        rows = [r for r in t["rows"] if r and not any("colspan" in c["attrs"] for c in r)]
        self.assertTrue(rows, f"bảng ở {url} không có hàng dữ liệu")
        for row in rows:
            for i, c in enumerate(row):
                classes = (c["attrs"].get("class") or "").split()
                if i == len(row) - 1 and "text-end" in classes and not t["heads"][-1]:
                    self.assertNotIn("data-label", c["attrs"])  # ô hành động: nằm cuối thẻ, không cần nhãn
                    continue
                self.assertIn("data-label", c["attrs"], f"{url}: ô {i} thiếu data-label")
                self.assertIn(_flat(c["attrs"]["data-label"]), t["heads"], url)
        return resp, t

    def test_council_grade_score_and_comment_labelled(self):
        resp, t = self.check(self.member, f"/hoi-dong-cua-toi/{self.council.pk}/")
        labels = [c["attrs"].get("data-label") for c in t["rows"][1]]
        self.assertIn("Điểm (0–10)", labels)
        self.assertIn("Nhận xét", labels)

    def test_advisees(self):
        self.check(self.alloc.topic.lecturer.user, "/huong-dan/")

    def test_faculty_submissions(self):
        self.check(self.khoa, "/khoa/bai-nop/")

    def test_council_detail_member_columns(self):
        resp, t = self.check(self.khoa, f"/khoa/hoi-dong/{self.council.pk}/")
        self.assertEqual(len(t["rows"][1]), len(t["heads"]))

    def test_users(self):
        self.check(self.khoa, "/khoa/nguoi-dung/")

    def test_menu(self):
        self.check(self.khoa, "/khoa/phan-quyen/menu/")

    def test_backups(self):
        fake = [{"name": "csdl-20261214.sqlite3.gz", "size": 2048, "at": timezone.now()}]
        qt = get_user_model().objects.create_superuser("quantri", "qt@truong.edu.vn", "123456")
        with mock.patch("reports.sao_luu.list_backups", return_value=fake):
            self.check(qt, "/he-thong/sao-luu/")  # trang Sao lưu thuộc Quản trị hệ thống


class PhoneCssTests(TestCase):
    """Quy tắc CSS cho điện thoại: bảng thành thẻ, vùng bấm sao 44×44, nhãn thanh dưới một dòng."""

    css = (Path(settings.BASE_DIR) / "static/css/atlas.css").read_text(encoding="utf-8")

    def test_card_table_rule_on_phones_only(self):
        phone = self.css[self.css.index("/* Bảng thành thẻ trên điện thoại") :]
        self.assertIn("@media (max-width: 767.98px)", phone[:400])
        self.assertIn("content: attr(data-label)", phone)

    def test_star_tap_area_44(self):
        rule = re.search(r"\.at-rating-star \{([^}]*)\}", self.css).group(1)
        self.assertIn("width: 44px", rule)
        self.assertIn("height: 44px", rule)
        self.assertIn("font-size: 18px", rule)  # giữ cỡ ngôi sao
        self.assertIn("flex-wrap: wrap", re.search(r"\.at-rating \{([^}]*)\}", self.css).group(1))

    def test_bottom_nav_labels_one_line(self):
        rule = r"\.at-bottomnav a, \.at-bottomnav button \{ flex: 1 1 auto; white-space: nowrap; \}"
        self.assertRegex(self.css, rule)
