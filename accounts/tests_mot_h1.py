from django.test import TestCase


class MotTieuDeH1Tests(TestCase):
    def test_trang_cong_khai_chi_co_mot_h1(self):
        for url in ("/dang-nhap/", "/quen-mat-khau/", "/cai-app/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).content.decode().count("<h1"), 1)
