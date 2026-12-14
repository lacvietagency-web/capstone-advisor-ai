"""Nhãn thật RQ1: SV chấm 1–5 sao đề tài trong Top 5; xuất CSV và tổng hợp sơ bộ."""

import csv
import io
import tempfile
from html.parser import HTMLParser
from types import SimpleNamespace

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from catalog.models import Lecturer, Student
from recommend.danh_gia import parse_stars, rate_recommendation, summarize
from recommend.models import RecommendationRating
from recommend.services import refresh_student


class _Forms(HTMLParser):
    """Đếm form lồng nhau và form mà mỗi nút sao thuộc về (thuộc tính form= hoặc form đang mở)."""

    def __init__(self):
        super().__init__()
        self.open, self.nested, self.ids, self.star_forms = [], 0, set(), []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.nested += bool(self.open)
            self.open.append(a.get("id", ""))
            self.ids.add(a.get("id", ""))
        elif tag == "button" and a.get("name") == "sao":
            self.star_forms.append(a.get("form") or (self.open[-1] if self.open else None))

    def handle_endtag(self, tag):
        if tag == "form" and self.open:
            self.open.pop()


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class RateRecommendationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=5, lecturers=3, topics=20, verbosity=0)
        for st in Student.objects.all():
            refresh_student(st)
        students = [s for s in Student.objects.order_by("pk") if s.recommendations.filter(rank=1).exists()]
        # ưu tiên SV có cả đề tài ngoài Top 5 để kiểm được ca "ngoài Top 5 không chấm được"
        cls.st = next((s for s in students if s.recommendations.filter(rank__isnull=True).exists()), students[0])
        cls.top1 = cls.st.recommendations.get(rank=1)
        cls.outside = cls.st.recommendations.filter(rank__isnull=True).first()

    def setUp(self):
        self.client.force_login(self.st.user)
        self.url = reverse("rate_recommendation", args=[self.top1.topic_id])

    def test_sv_cham_sao_luu_kem_hang_va_diem_luc_cham(self):
        r = self.client.post(self.url, {"sao": "sao4", "next": reverse("student_preferences")})
        self.assertRedirects(r, reverse("student_preferences"), fetch_redirect_response=False)
        rating = RecommendationRating.objects.get(student=self.st, topic=self.top1.topic)
        self.assertEqual((rating.stars, rating.rank_shown), (4, 1))
        self.assertAlmostEqual(rating.score_shown, self.top1.final_score)
        self.assertEqual(rating.model_version, self.top1.model_version)

    def test_trang_nguyen_vong_nut_sao_khong_thuoc_form_nop_nguyen_vong(self):
        """Form lồng nhau: trình duyệt bỏ thẻ form trong, bấm sao đề tài hạng 1 sẽ nộp luôn nguyện vọng (lỗi 14/12)."""
        p = _Forms()
        p.feed(self.client.get(reverse("student_preferences")).content.decode())
        self.assertEqual(p.nested, 0)
        self.assertTrue(p.star_forms)
        self.assertNotIn("preferencesForm", p.star_forms)
        self.assertTrue(all(f and f in p.ids for f in p.star_forms))

    def test_cham_lai_thi_ghi_de_khong_them_dong(self):
        self.client.post(self.url, {"sao": "2"})
        self.client.post(self.url, {"sao": "5"}, HTTP_ACCEPT="application/json")
        self.assertEqual(RecommendationRating.objects.filter(student=self.st).count(), 1)
        self.assertEqual(RecommendationRating.objects.get(student=self.st).stars, 5)

    def test_so_sao_ngoai_1_5_bi_tu_choi(self):
        for bad in ("0", "6", "abc", ""):
            r = self.client.post(self.url, {"sao": bad}, HTTP_ACCEPT="application/json")
            self.assertEqual(r.status_code, 400)
        self.assertFalse(RecommendationRating.objects.exists())

    def test_de_tai_ngoai_top5_khong_cham_duoc(self):
        if self.outside is None:
            self.skipTest("SV mẫu không có đề tài ngoài Top 5")
        with self.assertRaises(ValueError):
            rate_recommendation(self.st, self.outside.topic_id, 3)
        r = self.client.post(
            reverse("rate_recommendation", args=[self.outside.topic_id]), {"sao": "3"}, HTTP_ACCEPT="application/json"
        )
        self.assertEqual(r.status_code, 400)

    def test_giang_vien_khong_cham_duoc(self):
        self.client.force_login(Lecturer.objects.first().user)
        self.assertEqual(self.client.post(self.url, {"sao": "3"}).status_code, 403)

    def test_chi_nhan_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_next_ngoai_site_bi_bo_qua(self):
        r = self.client.post(self.url, {"sao": "3", "next": "https://vi-du.invalid/"})
        self.assertRedirects(r, reverse("student_preferences"), fetch_redirect_response=False)

    def test_trang_de_tai_hien_sao_da_cham(self):
        rate_recommendation(self.st, self.top1.topic_id, 4)
        r = self.client.get(reverse("topic_detail", args=[self.top1.topic_id]))
        self.assertContains(r, "Bạn chấm 4/5")

    def test_xuat_csv_an_danh(self):
        rate_recommendation(self.st, self.top1.topic_id, 5)
        with tempfile.NamedTemporaryFile("r", suffix=".csv", encoding="utf-8") as f:
            call_command("xuat_nhan_that", out=f.name, stderr=io.StringIO())
            with open(f.name, encoding="utf-8") as g:
                rows = list(csv.DictReader(g))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["nguoi_tham_gia"], "P001")
        self.assertEqual(rows[0]["so_sao"], "5")
        self.assertNotIn(self.st.user.username, str(rows))


class SummarizeTests(SimpleTestCase):
    def _r(self, student, topic, rank, stars):
        return SimpleNamespace(student_id=student, topic_id=topic, rank_shown=rank, stars=stars)

    def test_parse_stars(self):
        values = ("1", 5, "sao3", "0", "6", None, "x", "sao")
        self.assertEqual([parse_stars(v) for v in values], [1, 5, 3, None, None, None, None, None])

    def test_precision_va_ndcg(self):
        # SV 1: hạng 1 và 2 được ≥4 sao → Precision 2/5, NDCG = 1; SV 2: chỉ hạng 5 phù hợp → Precision 1/5
        rows = [self._r(1, t, t, s) for t, s in zip(range(1, 6), [5, 4, 2, 1, 3], strict=True)]
        rows += [self._r(2, 10 + t, t, s) for t, s in zip(range(1, 6), [1, 2, 3, 3, 4], strict=True)]
        s = summarize(rows)
        self.assertEqual((s["students"], s["ratings"]), (2, 10))
        self.assertAlmostEqual(s["precision_at_5"], (2 / 5 + 1 / 5) / 2)
        self.assertAlmostEqual(s["mean_stars_by_rank"][1], 3.0)
        self.assertGreater(s["ndcg_at_5"], 0)
        self.assertLess(s["ndcg_at_5"], 1)

    def test_khong_co_de_tai_phu_hop_thi_bo_qua_ndcg(self):
        s = summarize([self._r(1, 1, 1, 2)])
        self.assertEqual(s["precision_at_5"], 0)
        self.assertIsNone(s["ndcg_at_5"])


class MigrationsUpToDateTests(TestCase):
    def test_khong_thieu_migration_cho_recommend_va_reports(self):
        call_command("makemigrations", "recommend", "reports", check=True, dry_run=True, verbosity=0)
