"""Phiếu SUS trong hệ thống: cách tính điểm, lưu phiếu, tổng hợp."""

import io

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from reports.models import SusResponse
from reports.sus import SUS_QUESTIONS, parse_answers, sus_score


class SusScoreTests(SimpleTestCase):
    def test_moc_quen_thuoc(self):
        self.assertEqual(sus_score([3] * 10), 50.0)
        self.assertEqual(sus_score([5, 1] * 5), 100.0)
        self.assertEqual(sus_score([1, 5] * 5), 0.0)
        self.assertEqual(sus_score([4, 2] * 5), 75.0)

    def test_phieu_thieu_hoac_sai_bi_tu_choi(self):
        with self.assertRaises(ValueError):
            sus_score([3] * 9)
        with self.assertRaises(ValueError):
            sus_score([3] * 9 + [6])
        self.assertIsNone(parse_answers({f"cau_{i}": "3" for i in range(1, 10)}))
        self.assertIsNone(parse_answers({**{f"cau_{i}": "3" for i in range(1, 10)}, "cau_10": "0"}))
        self.assertEqual(parse_answers({f"cau_{i}": "2" for i in range(1, 11)}), [2] * 10)

    def test_du_10_cau(self):
        self.assertEqual(len(SUS_QUESTIONS), 10)


class SusSurveyViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("sv_sus", password="x", role="STUDENT")

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse("sus_survey")

    def test_can_dang_nhap(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_trang_hien_10_cau(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        for q in SUS_QUESTIONS:
            self.assertContains(r, q)
        self.assertContains(r, 'class="sus-option"', count=50)
        self.assertContains(r, 'class="visually-hidden"', count=50)

    def test_gui_phieu_luu_diem_va_vai(self):
        data = {f"cau_{i}": ("4" if i % 2 else "2") for i in range(1, 11)}
        r = self.client.post(self.url, {**data, "gop_y": "Dễ dùng"})
        self.assertRedirects(r, self.url, fetch_redirect_response=False)
        resp = SusResponse.objects.get(user=self.user)
        self.assertEqual((resp.score, resp.role, resp.note), (75.0, "sinh_vien", "Dễ dùng"))

    def test_gui_lai_thi_ghi_de(self):
        self.client.post(self.url, {f"cau_{i}": "3" for i in range(1, 11)})
        self.client.post(self.url, {f"cau_{i}": ("5" if i % 2 else "1") for i in range(1, 11)})
        self.assertEqual(SusResponse.objects.count(), 1)
        self.assertEqual(SusResponse.objects.get().score, 100.0)

    def test_thieu_cau_thi_khong_luu_va_bao_loi(self):
        r = self.client.post(self.url, {f"cau_{i}": "3" for i in range(1, 10)})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "đủ 10 câu")
        self.assertFalse(SusResponse.objects.exists())

    def test_lenh_tong_hop(self):
        self.client.post(self.url, {f"cau_{i}": "3" for i in range(1, 11)})
        out = io.StringIO()
        call_command("tong_hop_sus", stdout=out)
        self.assertIn("n=1, trung bình 50.0", out.getvalue())
