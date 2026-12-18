"""Quản lý người dùng, phân quyền theo nhóm, danh mục, tài liệu tham khảo, xuất Excel, quên mật khẩu."""

import io
import re
import shutil
import tempfile

from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from openpyxl import load_workbook

from accounts.models import User
from allocate.services import run_allocation
from catalog.models import Field, Lecturer, Major, Reference, RegistrationPeriod, Skill, Student, Topic

TMP = tempfile.mkdtemp(prefix="dalv-ql-")


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False, MEDIA_ROOT=TMP)
class QuanLyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=3, topics=6, verbosity=0)
        cls.khoa = User.objects.get(username="khoa01")
        cls.gv = User.objects.get(username="gv001")
        cls.sv = User.objects.get(username="sv001")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TMP, ignore_errors=True)
        super().tearDownClass()

    # ---------------------------------------------------------- người dùng
    def test_create_student_shows_password_once_and_can_login(self):
        self.client.force_login(self.khoa)
        resp = self.client.post(
            "/khoa/nguoi-dung/them/",
            {
                "role": "STUDENT",
                "username": "sv900",
                "last_name": "Trần Văn",
                "first_name": "Mới",
                "email": "",
                "student_code": "20239900",
                "major": Major.objects.first().pk,
                "gpa": "3.10",
            },
            follow=True,
        )
        msg = [str(m) for m in resp.context["messages"]][0]
        pw = re.search(r"Mật khẩu ban đầu: (\S+)", msg).group(1)
        u = User.objects.get(username="sv900")
        self.assertEqual(u.student.student_code, "20239900")
        self.assertTrue(u.check_password(pw))
        # trùng MSSV bị chặn
        resp = self.client.post(
            "/khoa/nguoi-dung/them/",
            {
                "role": "STUDENT",
                "username": "sv901",
                "last_name": "A",
                "first_name": "B",
                "student_code": "20239900",
                "major": Major.objects.first().pk,
                "gpa": "3",
            },
        )
        self.assertIn("student_code", resp.context["form"].errors)

    def test_lock_reset_delete_rules(self):
        self.client.force_login(self.khoa)
        self.client.post(f"/khoa/nguoi-dung/{self.sv.pk}/", {"action": "khoa"})
        self.sv.refresh_from_db()
        self.assertFalse(self.sv.is_active)
        self.assertFalse(self.client.login(username="sv001", password="123456"))
        self.client.force_login(self.khoa)
        self.client.post(f"/khoa/nguoi-dung/{self.sv.pk}/", {"action": "dat-lai-mk"})
        self.sv.refresh_from_db()
        self.assertFalse(self.sv.check_password("123456"))
        # GV có đề tài → không xoá được
        self.client.post(f"/khoa/nguoi-dung/{self.gv.pk}/", {"action": "xoa"})
        self.assertTrue(User.objects.filter(pk=self.gv.pk).exists())
        # không tự khoá mình
        self.client.post(f"/khoa/nguoi-dung/{self.khoa.pk}/", {"action": "khoa"})
        self.khoa.refresh_from_db()
        self.assertTrue(self.khoa.is_active)

    def test_students_and_lecturers_cannot_open_management(self):
        for u in (self.sv, self.gv):
            self.client.force_login(u)
            for url in (
                "/khoa/nguoi-dung/",
                "/khoa/phan-quyen/",
                "/khoa/danh-muc/",
                "/khoa/hoi-dong/",
                "/khoa/bai-nop/",
            ):
                self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_faculty_admin_can_open_permission_and_user_forms(self):
        self.client.force_login(self.khoa)
        for url in ("/khoa/phan-quyen/", "/khoa/phan-quyen/them/", "/khoa/nguoi-dung/them/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    # ---------------------------------------------------------- phân quyền
    def test_group_grants_permission_and_menu(self):
        self.client.force_login(self.khoa)
        p = Permission.objects.get(codename="hoi_dong")
        self.client.post(
            "/khoa/phan-quyen/them/", {"name": "Thư ký hội đồng", "perms": [p.pk], "members": [self.gv.pk]}
        )
        g = Group.objects.get(name="Thư ký hội đồng")
        self.assertEqual(list(g.user_set.all()), [self.gv])
        self.client.force_login(User.objects.get(pk=self.gv.pk))
        self.assertEqual(self.client.get("/khoa/hoi-dong/").status_code, 200)
        self.assertEqual(self.client.get("/khoa/nguoi-dung/").status_code, 403)
        self.assertContains(self.client.get("/trang-chu/"), "Hội đồng bảo vệ")
        # GV có quyền vẫn không vào được trang Phân quyền (chỉ Khoa)
        self.assertEqual(self.client.get("/khoa/phan-quyen/").status_code, 403)

    def test_user_manager_cannot_touch_khoa_or_create_khoa(self):
        p = Permission.objects.get(codename="nguoi_dung")
        g = Group.objects.create(name="Giáo vụ")
        g.permissions.add(p)
        self.gv.groups.add(g)
        self.client.force_login(User.objects.get(pk=self.gv.pk))
        self.assertEqual(self.client.get(f"/khoa/nguoi-dung/{self.khoa.pk}/").status_code, 403)
        resp = self.client.post(
            "/khoa/nguoi-dung/them/", {"role": "ADMIN", "username": "kh2", "last_name": "A", "first_name": "B"}
        )
        self.assertIn("role", resp.context["form"].errors)
        self.assertFalse(User.objects.filter(username="kh2").exists())

    # ---------------------------------------------------------- danh mục
    def test_catalog_add_rename_and_block_delete_in_use(self):
        self.client.force_login(self.khoa)
        self.client.post("/khoa/danh-muc/?loai=linh-vuc", {"dm-name": "Thị giác máy tính"})
        f = Field.objects.get(name="Thị giác máy tính")
        self.client.post("/khoa/danh-muc/?loai=linh-vuc", {"action": "xoa", "pk": f.pk})
        self.assertFalse(Field.objects.filter(pk=f.pk).exists())
        used = Topic.objects.first().fields.first()
        self.client.post("/khoa/danh-muc/?loai=linh-vuc", {"action": "xoa", "pk": used.pk})
        self.assertTrue(Field.objects.filter(pk=used.pk).exists())  # lĩnh vực đang gắn đề tài: không xoá
        sk = Skill.objects.first()
        self.client.post(f"/khoa/danh-muc/?loai=ky-nang&sua={sk.pk}", {"dm-name": "Tên mới", "dm-field": ""})
        sk.refresh_from_db()
        self.assertEqual(sk.name, "Tên mới")

    # ---------------------------------------------------------- tài liệu
    def test_reference_add_permissions_and_topic_panel(self):
        topic = Topic.objects.filter(status=Topic.Status.OPEN).first()
        self.client.force_login(self.gv)
        self.client.post(
            "/tai-lieu/them/",
            {
                "title": "Django for Professionals",
                "authors": "W. Vincent",
                "year": 2024,
                "kind": "BOOK",
                "fields": [topic.fields.first().pk],
                "file": SimpleUploadedFile("sach.pdf", b"%PDF-1.4", content_type="application/pdf"),
            },
        )
        ref = Reference.objects.get()
        self.assertEqual(ref.created_by, self.gv)
        self.client.force_login(self.sv)
        self.assertEqual(self.client.get("/tai-lieu/").status_code, 200)
        self.assertEqual(self.client.get(f"/tai-lieu/{ref.pk}/sua/").status_code, 403)
        self.assertEqual(self.client.get(f"/tai-lieu/{ref.pk}/tep/").status_code, 200)
        self.assertIn(ref, self.client.get(f"/danh-sach-de-tai/{topic.pk}/").context["references"])
        other_gv = Lecturer.objects.exclude(user=self.gv).first().user
        self.client.force_login(other_gv)
        self.assertEqual(self.client.get(f"/tai-lieu/{ref.pk}/sua/").status_code, 403)
        self.client.force_login(self.khoa)
        self.client.post(f"/tai-lieu/{ref.pk}/sua/", {"action": "xoa"})
        self.assertFalse(Reference.objects.exists())

    # ---------------------------------------------------------- Excel
    def test_excel_exports_open_and_have_rows(self):
        period = RegistrationPeriod.objects.get()
        run_allocation(period, algorithm="GREEDY")
        self.client.force_login(self.khoa)
        sv_gv = User.objects.filter(role__in=["STUDENT", "LECTURER"]).count()  # trang Người dùng của Khoa: chỉ SV, GV
        for url, sheet, min_rows in (
            (f"/khoa/phan-cong/?period_id={period.pk}&xuat=xlsx", "Phân công", Student.objects.count()),
            (f"/khoa/thong-ke/?period_id={period.pk}&xuat=xlsx", "Tổng quan", 6),
            ("/khoa/nguoi-dung/?xuat=xlsx", "Người dùng", sv_gv),
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
            ws = load_workbook(io.BytesIO(resp.content))[sheet]
            self.assertGreaterEqual(ws.max_row - 1, min_rows, url)

    # ---------------------------------------------------------- quên mật khẩu
    def test_password_reset_by_email(self):
        self.sv.email = "sv001@truong.edu.vn"
        self.sv.save()
        resp = self.client.post("/quen-mat-khau/", {"email": "sv001@truong.edu.vn"})
        self.assertRedirects(resp, "/quen-mat-khau/da-gui/")
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(re.escape(settings.SITE_URL) + r"(/dat-lai-mat-khau/\S+)", mail.outbox[0].body).group(1)
        resp = self.client.get(link, follow=True)
        self.client.post(resp.redirect_chain[-1][0], {"new_password1": "Moi@2026xyz", "new_password2": "Moi@2026xyz"})
        self.assertTrue(self.client.login(username="sv001", password="Moi@2026xyz"))

    @override_settings(ALLOWED_HOSTS=[".ts.net", "testserver"])
    def test_password_reset_link_ignores_request_host(self):
        # Host giả (tên miền ai cũng tạo được) không được lọt vào link gửi cho nạn nhân
        self.sv.email = "sv001@truong.edu.vn"
        self.sv.save()
        self.client.post("/quen-mat-khau/", {"email": "sv001@truong.edu.vn"}, HTTP_HOST="ke-xau.tail00000.ts.net")
        self.assertIn(settings.SITE_URL + "/dat-lai-mat-khau/", mail.outbox[0].body)
        self.assertNotIn("ke-xau", mail.outbox[0].body)

    def test_period_submit_deadline_must_follow_registration(self):
        self.client.force_login(self.khoa)
        p = RegistrationPeriod.objects.get()
        data = {
            "name": p.name,
            "start_at": "2026-12-01T08:00",
            "end_at": "2026-12-20T08:00",
            "status": "OPEN",
            "submit_deadline": "2026-12-10T08:00",
        }
        resp = self.client.post(f"/khoa/dot-dang-ky/{p.pk}/sua/", data)
        self.assertIn("submit_deadline", resp.context["form"].errors)

    # ---------------------------------------------------------- xoá đề tài / đợt, xuất danh sách đợt
    def test_delete_topic_period_only_when_unused_and_period_list_export(self):
        from catalog.models import Preference

        lec = Lecturer.objects.get(user=self.gv)
        used = Topic.objects.filter(lecturer=lec, preference__isnull=False).first()
        free = Topic.objects.create(lecturer=lec, title="Đề tài thử xoá", description="x" * 60)
        self.client.force_login(self.gv)
        self.client.post(f"/de-tai/{free.pk}/sua/", {"action": "xoa"})
        self.assertFalse(Topic.objects.filter(pk=free.pk).exists())
        if used:
            self.client.post(f"/de-tai/{used.pk}/sua/", {"action": "xoa"})
            self.assertTrue(Topic.objects.filter(pk=used.pk).exists())
        other = Topic.objects.exclude(lecturer=lec).first()  # GV khác: 404, không xoá được
        self.assertEqual(self.client.post(f"/de-tai/{other.pk}/sua/", {"action": "xoa"}).status_code, 404)
        self.client.force_login(self.khoa)
        empty = RegistrationPeriod.objects.create(
            name="Đợt tạo nhầm", start_at="2027-01-01T00:00Z", end_at="2027-02-01T00:00Z"
        )
        self.client.post(f"/khoa/dot-dang-ky/{empty.pk}/sua/", {"action": "xoa"})
        self.assertFalse(RegistrationPeriod.objects.filter(pk=empty.pk).exists())
        main = RegistrationPeriod.objects.get(pk=Preference.objects.first().period_id)
        self.client.post(f"/khoa/dot-dang-ky/{main.pk}/sua/", {"action": "xoa"})
        self.assertTrue(RegistrationPeriod.objects.filter(pk=main.pk).exists())
        resp = self.client.get("/khoa/dot/xuat.xlsx")
        self.assertEqual(
            load_workbook(io.BytesIO(resp.content))["Các đợt"].max_row, 1 + RegistrationPeriod.objects.count()
        )

    # ---------------------------------------------------------- app trên điện thoại (PWA)
    def test_push_bat_gui_va_xoa_thiet_bi_het_han(self):
        """Thông báo đẩy: chỉ nhận máy chủ đẩy thật; notify() đẩy kèm thư; thiết bị hết hạn (410) bị xoá."""
        import base64
        import json as _json
        from unittest import mock

        from accounts import notify as nt
        from accounts import push
        from accounts.models import PushSubscription

        with override_settings(VAPID_KEY_FILE=f"{TMP}/vapid.pem"):
            self.client.force_login(self.sv)
            page = self.client.get(reverse("password_change"))
            self.assertContains(page, "Thông báo trên điện thoại")
            key = page.context["push_key"]
            self.assertEqual(len(base64.urlsafe_b64decode(key + "=" * (-len(key) % 4))), 65)  # điểm P-256 không nén

            def bat(endpoint):
                body = {"endpoint": endpoint, "keys": {"p256dh": "BPk", "auth": "xyz"}}
                return self.client.post(reverse("push_subscribe"), _json.dumps(body), content_type="application/json")

            self.assertEqual(bat("https://127.0.0.1:8788/api").status_code, 400)  # không cho gọi vào mạng nội bộ
            self.assertEqual(bat("http://web.push.apple.com/x").status_code, 400)
            self.assertEqual(bat("https://web.push.apple.com/QGuQyavXut").status_code, 200)
            self.assertEqual(PushSubscription.objects.get().user, self.sv)
            with mock.patch.object(push, "webpush") as wp:
                nt.notify(self.sv, "GV đã duyệt bài nộp", "chi tiết")
            self.assertEqual(_json.loads(wp.call_args.args[1])["body"], "GV đã duyệt bài nộp")
            gone = push.WebPushException("gone", response=mock.Mock(status_code=410))
            with mock.patch.object(push, "webpush", side_effect=gone):
                self.assertEqual(self.client.post(reverse("push_test")).json(), {"sent": 0})
            self.assertFalse(PushSubscription.objects.exists())

    def test_pwa_manifest_service_worker_offline_install(self):
        import json as _json

        m = self.client.get("/manifest.webmanifest")
        data = _json.loads(m.content)
        self.assertEqual((data["display"], data["scope"], data["short_name"]), ("standalone", "/", "Đồ Án LV"))
        self.assertTrue(any(i.get("purpose") == "maskable" for i in data["icons"]))
        sw = self.client.get("/sw.js")
        self.assertEqual(sw["Content-Type"], "application/javascript")
        self.assertEqual(sw["Service-Worker-Allowed"], "/")
        self.assertContains(self.client.get("/offline/"), "Chưa có kết nối mạng")
        self.assertContains(self.client.get("/cai-app/"), "Thêm vào MH chính")  # không cần đăng nhập
        self.client.force_login(self.sv)
        home = self.client.get("/trang-chu/")
        self.assertContains(home, 'rel="manifest"')
        self.assertContains(home, "apple-touch-icon")
