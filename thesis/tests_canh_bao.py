"""Kiểm thử đơn vị cho cảnh báo sớm (thesis/canh_bao.py): forecast() và assess().

Dùng đối tượng giả (SimpleNamespace) nên không cần CSDL.
"""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from django.test import SimpleTestCase

from thesis import canh_bao

T0 = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)


def bao_cao(ngay, phan_tram):
    """Báo cáo tiến độ giả: gửi sau T0 `ngay` ngày, tự báo `phan_tram` %."""
    return SimpleNamespace(created_at=T0 + timedelta(days=ngay), percent=phan_tram)


def phan_cong(bat_dau=0, han_nop=100):
    """Phân công giả: làm đồ án từ T0 + bat_dau ngày, hạn nộp T0 + han_nop ngày."""
    period = SimpleNamespace(end_at=T0 + timedelta(days=bat_dau), submit_deadline=T0 + timedelta(days=han_nop))
    return SimpleNamespace(period=period)


def moc(trang_thai, ten="Mốc"):
    """Một dòng của milestone_rows(): trạng thái và mốc (chỉ cần tiêu đề)."""
    return {"state": trang_thai, "m": SimpleNamespace(title=ten)}


class ForecastTests(SimpleTestCase):
    def test_duoi_hai_ngay_bao_cao_khac_nhau(self):
        self.assertEqual(canh_bao.forecast([], T0), (None, None))
        self.assertEqual(canh_bao.forecast([bao_cao(0, 10)], T0), (None, None))
        cung_ngay = [bao_cao(0, 10), SimpleNamespace(created_at=T0 + timedelta(hours=5), percent=30)]
        self.assertEqual(canh_bao.forecast(cung_ngay, T0 + timedelta(days=1)), (None, None))

    def test_phan_tram_khong_tang_hoac_giam(self):
        now = T0 + timedelta(days=20)
        self.assertEqual(canh_bao.forecast([bao_cao(0, 40), bao_cao(10, 40)], now), (None, 0))
        self.assertEqual(canh_bao.forecast([bao_cao(0, 50), bao_cao(10, 30)], now), (None, 0))

    def test_toc_do_duong_cho_ngay_du_kien(self):
        reports = [bao_cao(0, 20), bao_cao(10, 40)]  # 2 %/ngày
        last = reports[-1].created_at
        eta, speed = canh_bao.forecast(reports, last)
        self.assertAlmostEqual(speed, 2.0)
        expected = last + timedelta(days=(100 - 40) / speed)
        self.assertLess(abs((eta - expected).total_seconds()), 86400)

    def test_toc_do_hoi_quy_qua_nhieu_diem(self):
        reports = [bao_cao(0, 10), bao_cao(5, 20), bao_cao(10, 30), bao_cao(15, 40)]  # đều 2 %/ngày
        eta, speed = canh_bao.forecast(reports, reports[-1].created_at)
        self.assertAlmostEqual(speed, 2.0)
        self.assertLess(abs((eta - (reports[-1].created_at + timedelta(days=30))).total_seconds()), 86400)


class AssessTests(SimpleTestCase):
    def test_da_bao_100_khong_co_ly_do_sau_han(self):
        # Tốc độ chậm, đã qua hạn: còn 90 % thì bị báo "sau hạn nộp", 100 % thì không.
        now = T0 + timedelta(days=110)
        chua_xong = canh_bao.assess(phan_cong(), [], [bao_cao(5, 10), bao_cao(105, 90)], now)
        self.assertTrue(any("sau hạn nộp" in r for r in chua_xong["reasons"]))
        xong = canh_bao.assess(phan_cong(), [], [bao_cao(5, 10), bao_cao(105, 100)], now)
        self.assertFalse(any("sau hạn nộp" in r for r in xong["reasons"]))

    def test_lech_ke_hoach_dung_nguong_20_diem(self):
        now = T0 + timedelta(days=50)  # kế hoạch 50 %
        dung_nguong = canh_bao.assess(phan_cong(), [], [bao_cao(49, 30)], now)
        self.assertEqual(dung_nguong["expected"], 50)
        self.assertTrue(any(r.startswith("Mới 30%") for r in dung_nguong["reasons"]))
        duoi_nguong = canh_bao.assess(phan_cong(), [], [bao_cao(49, 31)], now)
        self.assertFalse(any(r.startswith("Mới") for r in duoi_nguong["reasons"]))

    def test_diem_nguy_co_khong_vuot_100(self):
        rows = [moc("tre", "Đề cương"), moc("tre", "Giữa kỳ"), moc("tre", "Bản thảo"), moc("sua")]
        res = canh_bao.assess(phan_cong(), rows, [], T0 + timedelta(days=80))  # cộng thô 60 + 15 + 30 + 20
        self.assertEqual(res["score"], 100)
        self.assertEqual(res["level"], "cao")

    def test_muc_nguy_co_theo_nguong(self):
        now = T0 + timedelta(days=50)  # kế hoạch 50 %, một báo cáo mới gửi: chỉ có tín hiệu lệch kế hoạch
        cases = [(26, 24, "thap"), (25, 25, "tb"), (1, 30, "tb")]
        for actual, score, level in cases:
            res = canh_bao.assess(phan_cong(), [], [bao_cao(49, actual)], now)
            self.assertEqual((res["score"], res["level"]), (score, level), actual)
        cao = canh_bao.assess(phan_cong(), [moc("tre")], [bao_cao(49, 30)], now)  # 30 (1 mốc trễ) + 20 (lệch)
        self.assertEqual((cao["score"], cao["level"]), (50, "cao"))
        self.assertEqual(cao["label"], canh_bao.LEVELS["cao"])
