"""Đợt "Đăng ký GVHD trước" + menu Khoa tuỳ biến."""

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings

from accounts.models import MenuOverride
from catalog.forms import PreferenceForm
from catalog.models import AdvisorRequest, Lecturer, RegistrationPeriod, Student, Topic, accepted_lecturer_ids


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False, NOTIFY_EMAIL_TO="hop-chung@example.com")
class AdvisorFirstTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=3, topics=6, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        cls.period.advisor_first = True
        cls.period.save()
        cls.st = Student.objects.get(user__username="sv001")
        cls.gv1, cls.gv2 = Lecturer.objects.get(user__username="gv001"), Lecturer.objects.get(user__username="gv002")

    def _nav(self, resp):
        return [m["label"] for m in resp.context["menu"]]

    def test_xin_gvhd_dong_y_moi_chon_duoc_de_tai_cua_gv_do(self):
        self.client.login(username="sv001", password="123456")
        self.assertIn("Đăng ký GVHD", self._nav(self.client.get("/trang-chu/")))
        self.assertEqual(set(PreferenceForm(student=self.st, lecturers=set()).fields["nv1"].queryset), set())
        self.client.post("/dang-ky-gvhd/", {"lecturer": self.gv1.pk, "message": "Em thích AI"})
        self.client.post("/dang-ky-gvhd/", {"lecturer": self.gv1.pk})  # trùng GV → không tạo thêm
        self.client.post("/dang-ky-gvhd/", {"lecturer": self.gv2.pk})
        r1, r2 = AdvisorRequest.objects.order_by("rank")
        self.assertEqual((r1.lecturer, r1.rank, r2.lecturer, r2.rank), (self.gv1, 1, self.gv2, 2))
        self.assertEqual(len(mail.outbox), 2)  # mỗi GV một thư

        self.client.login(username="gv001", password="123456")
        self.assertIn("SV xin hướng dẫn", self._nav(self.client.get("/trang-chu/")))
        self.client.post("/gv/sv-xin-huong-dan/", {"id": r1.pk, "action": "dong_y"})
        self.client.login(username="gv002", password="123456")
        self.client.post("/gv/sv-xin-huong-dan/", {"id": r2.pk, "action": "tu_choi"})  # thiếu lý do → không đổi
        self.assertEqual(AdvisorRequest.objects.get(pk=r2.pk).status, "PENDING")
        self.client.post("/gv/sv-xin-huong-dan/", {"id": r2.pk, "action": "tu_choi", "reason": "Đủ chỉ tiêu"})
        self.assertEqual(AdvisorRequest.objects.get(pk=r2.pk).status, "REJECTED")
        self.client.post("/gv/sv-xin-huong-dan/", {"id": r1.pk, "action": "tu_choi", "reason": "x"})  # GV khác: 404
        self.assertEqual(AdvisorRequest.objects.get(pk=r1.pk).status, "ACCEPTED")

        self.assertEqual(accepted_lecturer_ids(self.st, self.period), {self.gv1.pk})
        self.client.login(username="sv001", password="123456")
        qs = self.client.get("/nguyen-vong/").context["form"].fields["nv1"].queryset
        self.assertTrue(qs.exists())
        self.assertEqual({t.lecturer_id for t in qs}, {self.gv1.pk})
        other = Topic.objects.filter(lecturer=self.gv2, status="OPEN").first()
        resp = self.client.post("/nguyen-vong/", {"nv1": other.pk, "action": "submit"})
        self.assertFalse(self.st.preferences.filter(topic=other).exists())  # đề tài GV chưa nhận: bị chặn
        self.assertEqual(resp.status_code, 200)

    def test_dot_thuong_khong_hien_muc_gvhd(self):
        RegistrationPeriod.objects.update(advisor_first=False)
        self.client.login(username="sv001", password="123456")
        self.assertNotIn("Đăng ký GVHD", self._nav(self.client.get("/trang-chu/")))
        self.assertIsNone(accepted_lecturer_ids(self.st, RegistrationPeriod.objects.get()))
        response = self.client.get("/dang-ky-gvhd/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["off"])
        self.assertContains(response, 'class="at-panel at-empty-panel"')

    def test_dien_thoai_moi_vai_deu_mo_duoc_menu_day_du(self):
        """Thanh dưới trên điện thoại chỉ có vài mục: mọi vai phải có nút "Thêm" mở ngăn kéo menu (lỗi 14/12)."""
        for username in ("sv001", "gv001", "khoa01"):
            self.client.login(username=username, password="123456")
            html = self.client.get("/trang-chu/").content.decode()
            bottom = html[html.index('class="at-bottomnav"') :].split("</nav>")[0]
            self.assertIn('data-bs-target="#atNavDrawer"', bottom, username)

    def test_khoa_tuy_bien_menu_doi_ten_an_sap_xep(self):
        self.client.login(username="sv001", password="123456")
        self.assertEqual(self.client.get("/khoa/phan-quyen/menu/").status_code, 403)
        self.client.login(username="khoa01", password="123456")
        self.assertContains(self.client.get("/khoa/phan-quyen/menu/"), "Tuỳ biến menu")
        data = {"label-topic_list": "Kho đề tài", "order-topic_list": "5", "an-student_propose": "on", "an-home": "on"}
        self.client.post("/khoa/phan-quyen/menu/", data)
        self.assertEqual(MenuOverride.objects.count(), 2)  # Tổng quan không ẩn được
        self.client.login(username="sv001", password="123456")
        nav = self._nav(self.client.get("/trang-chu/"))
        self.assertEqual(nav[0], "Kho đề tài")  # thứ tự 5 < Tổng quan (10)
        self.assertNotIn("Đề xuất đề tài", nav)
        self.assertIn("Tổng quan", nav)
        self.assertEqual(self.client.get("/de-xuat-de-tai/").status_code, 200)  # ẩn khỏi menu, không thu quyền
        self.client.login(username="khoa01", password="123456")
        self.client.post("/khoa/phan-quyen/menu/", {"action": "mac_dinh"})
        self.assertFalse(MenuOverride.objects.exists())
