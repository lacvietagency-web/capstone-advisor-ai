"""Vai Quản trị hệ thống: mỗi vai chỉ vào trang của mình; Quản trị hệ thống không vào phần chuyên môn;
Khoa không tạo, sửa, khoá tài khoản Khoa hay Quản trị hệ thống; data migration chạy lại được."""

import importlib
import io
import re
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.apps import apps
from django.conf import settings
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from openpyxl import load_workbook

from accounts import menu
from accounts.models import User
from allocate.services import run_allocation
from catalog.models import AuditLog, RegistrationPeriod
from thesis.models import Council

SYSTEM_PAGES = [
    "/he-thong/",
    "/he-thong/tai-khoan/",
    "/he-thong/tai-khoan/them/",
    "/he-thong/nhat-ky/",
    "/he-thong/sao-luu/",
]
FACULTY_PAGES = [
    "/khoa/phan-cong/",
    "/khoa/bai-nop/",
    "/khoa/hoi-dong/",
    "/khoa/tien-do/",
    "/khoa/thong-ke/",
    "/khoa/nhap-excel/",
    "/khoa/nguoi-dung/",
    "/khoa/phan-quyen/",
    "/khoa/phan-quyen/menu/",
    "/khoa/danh-muc/",
]
NO_BACKUPS = mock.patch("reports.sao_luu.list_backups", return_value=[])


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class SystemAdminRoleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=3, topics=6, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        run_allocation(cls.period, algorithm="GREEDY")
        cls.council = Council.objects.create(
            period=cls.period, name="HĐ 1", room="A1", date=timezone.localdate(), start_time="08:00"
        )
        cls.qt = User.objects.create_superuser("quantri", "qt@truong.edu.vn", "123456")
        cls.users = {
            "sv": User.objects.get(username="sv001"),
            "gv": User.objects.get(username="gv001"),
            "khoa": User.objects.get(username="khoa01"),
            "qt": cls.qt,
        }

    def codes(self, role, urls):
        self.client.force_login(self.users[role])
        with NO_BACKUPS:
            return {u: self.client.get(u).status_code for u in urls}

    # ------------------------------------------------------------------ ma trận 4 vai
    def test_matrix_each_role_only_its_pages(self):
        council_pages = [f"/khoa/hoi-dong/{self.council.pk}/", f"/khoa/hoi-dong/{self.council.pk}/sua/"]
        expect = {
            "sv": {"system": 403, "faculty": 403},
            "gv": {"system": 403, "faculty": 403},
            "khoa": {"system": 403, "faculty": 200},
            "qt": {"system": 200, "faculty": 403},
        }
        bad = []
        for role, exp in expect.items():
            for kind, urls in (("system", SYSTEM_PAGES), ("faculty", FACULTY_PAGES + council_pages)):
                for url, code in self.codes(role, urls).items():
                    if code != exp[kind]:
                        bad.append(f"{role} {url}: {code}, mong đợi {exp[kind]}")
        self.assertFalse(bad, "\n".join(bad))

    def test_faculty_catalog_and_statistics_pages_and_chip_count_style(self):
        self.client.force_login(self.users["khoa"])
        for url in ("/khoa/danh-muc/", "/khoa/thong-ke/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

        css = (Path(settings.BASE_DIR) / "static/css/atlas.css").read_text(encoding="utf-8")
        chip_count = re.search(r"\.at-chip-count\s*\{([^}]*)\}", css)
        self.assertIsNotNone(chip_count)
        self.assertNotRegex(chip_count.group(1), r"opacity\s*:\s*(?:0(?:\.\d+)?|\.\d+)")

    def test_system_admin_403_on_allocation_submissions_councils(self):
        for url in ("/khoa/phan-cong/", "/khoa/bai-nop/", "/khoa/hoi-dong/", f"/khoa/hoi-dong/{self.council.pk}/"):
            self.assertEqual(self.codes("qt", [url])[url], 403, url)
        self.client.force_login(self.qt)
        self.client.post("/khoa/phan-cong/", {"action": "run", "algorithm": "GREEDY", "period_id": self.period.pk})
        self.assertFalse(AuditLog.objects.filter(user=self.qt).exists())

    def test_superuser_without_faculty_role_has_no_faculty_permission(self):
        su = User.objects.create_user("cu", password="x", role=User.Role.STUDENT, is_superuser=True, is_staff=True)
        self.client.force_login(su)
        for url in ("/khoa/phan-cong/", "/khoa/bai-nop/", "/khoa/hoi-dong/", "/khoa/nguoi-dung/"):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_homes_and_menus(self):
        self.client.force_login(self.qt)
        self.assertRedirects(self.client.get("/trang-chu/"), "/he-thong/")
        labels = [r["label"] for r in menu.build(self.qt)]
        self.assertEqual(
            labels, ["Tổng quan hệ thống", "Tài khoản Khoa", "Nhật ký hoạt động", "Sao lưu", "Quản trị kỹ thuật"]
        )
        khoa_menu = menu.build(self.users["khoa"])
        hrefs = {r["href"] for r in khoa_menu}
        self.assertNotIn("/quan-tri/", hrefs)
        self.assertNotIn("/he-thong/sao-luu/", hrefs)
        self.assertIn("/khoa/phan-cong/", hrefs)  # Khoa giữ phần chuyên môn
        self.client.force_login(self.users["khoa"])
        self.assertContains(self.client.get("/trang-chu/"), "Bảng điều khiển Khoa")
        self.assertEqual(self.client.get("/quan-tri/").status_code, 302)

    # ------------------------------------------------------------------ tài khoản
    def test_faculty_cannot_create_edit_or_lock_faculty_or_system_accounts(self):
        other_khoa = User.objects.create_user("khoa02", password="x", role=User.Role.ADMIN)
        self.client.force_login(self.users["khoa"])
        for role in ("ADMIN", "SYSADMIN"):
            resp = self.client.post(
                "/khoa/nguoi-dung/them/", {"role": role, "username": f"moi_{role}", "last_name": "A", "first_name": "B"}
            )
            self.assertIn("role", resp.context["form"].errors)
            self.assertFalse(User.objects.filter(username=f"moi_{role}").exists())
        for target in (other_khoa, self.qt):
            self.assertEqual(self.client.get(f"/khoa/nguoi-dung/{target.pk}/").status_code, 403)
            self.assertEqual(self.client.post(f"/khoa/nguoi-dung/{target.pk}/", {"action": "khoa"}).status_code, 403)
            target.refresh_from_db()
            self.assertTrue(target.is_active)
        page = self.client.get("/khoa/nguoi-dung/")
        self.assertNotContains(page, "khoa02")
        self.assertNotContains(page, "quantri")
        # Khoa vẫn tạo được giảng viên
        self.client.post(
            "/khoa/nguoi-dung/them/",
            {"role": "LECTURER", "username": "gv_moi", "last_name": "Nguyễn", "first_name": "An", "max_students": 5},
        )
        self.assertTrue(User.objects.filter(username="gv_moi", role=User.Role.LECTURER).exists())

    def test_system_admin_manages_faculty_accounts_only(self):
        self.client.force_login(self.qt)
        resp = self.client.post(
            "/he-thong/tai-khoan/them/",
            {"role": "ADMIN", "username": "khoa09", "last_name": "Cán bộ", "first_name": "Mới"},
            follow=True,
        )
        self.assertContains(resp, "Mật khẩu ban đầu")
        k = User.objects.get(username="khoa09")
        self.assertEqual((k.role, k.is_superuser, k.is_staff), (User.Role.ADMIN, False, False))
        resp = self.client.post(
            "/he-thong/tai-khoan/them/", {"role": "STUDENT", "username": "sv_la", "last_name": "A", "first_name": "B"}
        )
        self.assertIn("role", resp.context["form"].errors)
        khoa = self.users["khoa"]
        self.client.post(f"/he-thong/tai-khoan/{khoa.pk}/", {"action": "khoa"})
        khoa.refresh_from_db()
        self.assertFalse(khoa.is_active)
        self.client.post(f"/he-thong/tai-khoan/{khoa.pk}/", {"action": "dat-lai-mk"})
        khoa.refresh_from_db()
        self.assertFalse(khoa.check_password("123456"))
        self.assertEqual(self.client.get(f"/he-thong/tai-khoan/{self.users['sv'].pk}/").status_code, 403)
        page = self.client.get("/he-thong/tai-khoan/")
        self.assertContains(page, "khoa01")
        self.assertNotContains(page, "sv001")

    # ------------------------------------------------------------------ tổng quan, nhật ký
    def test_overview_counts_backup_and_no_secrets(self):
        self.client.force_login(self.qt)
        with NO_BACKUPS:
            resp = self.client.get("/he-thong/")
        self.assertContains(resp, "Quá 26 giờ")
        roles = {r["label"]: r for r in resp.context["roles"]}
        self.assertEqual(roles["Sinh viên"]["n"], 6)
        self.assertEqual(roles["Quản trị hệ thống"]["n"], 1)
        self.assertLessEqual(len(resp.context["logs"]), 20)
        html = resp.content.decode()
        for secret in (str(settings.BACKUP_DIR), str(settings.BASE_DIR), "API_KEY"):
            self.assertNotIn(secret, html)
        fresh = [{"name": "csdl-x.sqlite3.gz", "size": 1, "at": timezone.now() - timedelta(hours=3)}]
        with mock.patch("reports.sao_luu.list_backups", return_value=fresh):
            self.assertNotContains(self.client.get("/he-thong/"), "Quá 26 giờ")

    def test_audit_log_labels_filters_and_export(self):
        AuditLog.objects.create(
            user=self.users["khoa"], action="ma_la", entity="X", entity_id="1", detail={"bi": "chuoi_bi_mat_xyz"}
        )
        self.client.force_login(self.qt)
        resp = self.client.get("/he-thong/nhat-ky/")
        self.assertContains(resp, "Chạy phân công")  # run_allocation → chữ tiếng Việt
        self.assertContains(resp, "ma_la")  # mã chưa có trong bảng: hiện nguyên mã
        self.assertNotContains(resp, "chuoi_bi_mat_xyz")  # không hiện detail thô
        resp = self.client.get(f"/he-thong/nhat-ky/?nguoi={self.users['khoa'].pk}&viec=ma_la")
        self.assertEqual([r["action"] for r in resp.context["rows"]], ["ma_la"])
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        self.assertEqual(self.client.get(f"/he-thong/nhat-ky/?tu={tomorrow}").context["rows"], [])
        self.assertEqual(self.client.get("/he-thong/nhat-ky/?tu=khong-phai-ngay").status_code, 200)
        resp = self.client.get("/he-thong/nhat-ky/?xuat=xlsx")
        ws = load_workbook(io.BytesIO(resp.content))["Nhật ký"]
        self.assertEqual(ws.max_row - 1, AuditLog.objects.count())


class DataMigrationTests(TestCase):
    def test_split_roles_runs_twice(self):
        mig = importlib.import_module("accounts.migrations.0005_vai_quan_tri_he_thong")
        User.objects.create_user("admin", password="x", role=User.Role.ADMIN, is_superuser=True, is_staff=True)
        User.objects.create_user("khoa01", password="x", role=User.Role.ADMIN, is_superuser=True, is_staff=True)
        User.objects.create_user("gv", password="x", role=User.Role.LECTURER)
        for _ in range(2):
            mig.tach_vai(apps, None)
        a, k, g = (User.objects.get(username=n) for n in ("admin", "khoa01", "gv"))
        self.assertEqual((a.role, a.is_superuser, a.is_staff), (User.Role.SYSADMIN, True, True))
        self.assertEqual((k.role, k.is_superuser, k.is_staff), (User.Role.ADMIN, False, False))
        self.assertEqual(g.role, User.Role.LECTURER)
