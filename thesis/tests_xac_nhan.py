"""UI-1: hỏi lại trước thao tác không gỡ được (chốt điểm, gửi lịch, bỏ SV, xoá, về mặc định menu)."""

import json
from datetime import date, time
from html.parser import HTMLParser

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from allocate.models import Allocation
from allocate.services import publish_allocations, run_allocation
from catalog.models import Field, Lecturer, RegistrationPeriod

from . import services
from .models import Council, CouncilMember, Defense


class _Page(HTMLParser):
    """Ghi lại: số form lồng nhau, ô ẩn action theo hộp thoại chứa nó, nút mở hộp thoại và dữ liệu data-at-fill."""

    def __init__(self):
        super().__init__()
        self.forms, self.nested, self.modal, self.depth = 0, 0, [], 0
        self.actions, self.triggers, self.confirm_texts, self.disabled_submit = [], [], {}, {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "div":
            self.depth += 1
            if "modal" in (a.get("class") or "").split():
                self.modal.append((a.get("id"), self.depth))
        cur = self.modal[-1][0] if self.modal else None
        if tag == "form":
            self.nested += bool(self.forms)
            self.forms += 1
        elif tag == "input" and a.get("name") == "action":
            self.actions.append((a.get("value"), cur))
        elif tag == "input" and "data-at-confirm-text" in a:
            self.confirm_texts[cur] = a["data-at-confirm-text"]
        elif tag == "button" and a.get("type") == "submit" and cur:
            self.disabled_submit[cur] = "disabled" in a
        if a.get("data-bs-toggle") == "modal":
            fill = json.loads(a["data-at-fill"]) if a.get("data-at-fill") else None
            self.triggers.append((a.get("data-bs-target"), fill))

    def handle_endtag(self, tag):
        if tag == "form":
            self.forms -= 1
        elif tag == "div":
            if self.modal and self.modal[-1][1] == self.depth:
                self.modal.pop()
            self.depth -= 1


def parse(resp):
    p = _Page()
    p.feed(resp.content.decode())
    return p


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class ConfirmDialogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=4, topics=6, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        run_allocation(cls.period, algorithm="GREEDY")
        publish_allocations(cls.period)
        cls.khoa = get_user_model().objects.get(username="khoa01")
        cls.alloc = Allocation.objects.filter(topic__isnull=False).select_related("student__user", "topic").first()
        lecs = list(Lecturer.objects.exclude(pk=cls.alloc.topic.lecturer_id)[:3])
        cls.council = Council.objects.create(
            period=cls.period, name="HĐ Thử", room="P.203", date=date(2027, 1, 23), start_time=time(8, 0)
        )
        for lec, role in zip(lecs, ["CHAIR", "SECRETARY", "REVIEWER"], strict=True):
            CouncilMember.objects.create(council=cls.council, lecturer=lec, role=role)
        cls.defense = services.add_defense(cls.council, cls.alloc)

    def setUp(self):
        self.client.force_login(self.khoa)

    def page(self, url):
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        p = parse(resp)
        self.assertEqual(p.nested, 0, "form lồng nhau")
        return resp, p

    def test_publish_and_remove_go_through_dialogs(self):
        resp, p = self.page(f"/khoa/hoi-dong/{self.council.pk}/")
        actions = dict(p.actions)
        self.assertEqual(actions["gui-lich"], "atConfirmPublish")  # ô action chỉ nằm trong hộp thoại
        self.assertEqual(actions["bo-sv"], "atConfirmRemove")
        self.assertNotIn("chot-diem", actions)  # chưa gửi lịch thì chưa có Chốt điểm
        self.assertContains(resp, "1 sinh viên và 3 thành viên hội đồng")  # số người sẽ nhận thông báo
        self.assertContains(resp, "08:00 ngày 23/01/2027, phòng P.203")
        fills = [f for t, f in p.triggers if t == "#atConfirmRemove"]
        self.assertEqual(
            fills,
            [{"defense_id": str(self.defense.pk), "ten": str(self.alloc.student), "chi_tiet": self.alloc.topic.title}],
        )

    def test_lock_needs_typed_text(self):
        Council.objects.filter(pk=self.council.pk).update(published_at=timezone.now())
        resp, p = self.page(f"/khoa/hoi-dong/{self.council.pk}/")
        self.assertEqual(dict(p.actions)["chot-diem"], "atConfirmLock")
        self.assertEqual(p.confirm_texts["atConfirmLock"], "CHỐT ĐIỂM")
        self.assertTrue(p.disabled_submit["atConfirmLock"])  # nút gửi khoá tới khi gõ đúng chữ
        self.assertContains(resp, "Gửi lại lịch")

    def test_empty_council_delete_dialog_and_server_rules_unchanged(self):
        self.client.post(f"/khoa/hoi-dong/{self.council.pk}/", {"action": "bo-sv", "defense_id": self.defense.pk})
        self.assertFalse(Defense.objects.filter(pk=self.defense.pk).exists())
        resp, p = self.page(f"/khoa/hoi-dong/{self.council.pk}/")
        self.assertEqual(dict(p.actions)["xoa"], "atConfirmDelete")
        self.assertIn(("#atConfirmDelete", None), p.triggers)

    def test_menu_reset_dialog(self):
        resp, p = self.page("/khoa/phan-quyen/menu/")
        self.assertEqual(dict(p.actions)["mac_dinh"], "atConfirmReset")
        self.assertIn(("#atConfirmReset", None), p.triggers)

    def test_catalog_and_milestone_delete_dialogs(self):
        f = Field.objects.create(name='Thị giác "máy" tính')  # dấu nháy trong tên: data-at-fill vẫn là JSON hợp lệ
        resp, p = self.page("/khoa/danh-muc/?loai=linh-vuc")
        self.assertEqual(dict(p.actions)["xoa"], "atConfirmDelete")
        self.assertIn(("#atConfirmDelete", {"pk": str(f.pk), "ten": str(f)}), p.triggers)
        services.default_milestones(self.period)
        m = self.period.milestones.first()
        resp, p = self.page(f"/khoa/tien-do/?dot={self.period.pk}")
        self.assertEqual(dict(p.actions)["xoa"], "atConfirmDelete")
        self.assertIn(("#atConfirmDelete", {"pk": str(m.pk), "ten": m.title}), p.triggers)
