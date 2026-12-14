"""bảng phân quyền tổng (bật/tắt có hỏi lại, ghi nhật ký, máy chủ kiểm lại)
và khối Cần xử lý ở trang chủ Khoa (mỗi số khớp với trang đã lọc mà nút Mở dẫn tới)."""

from datetime import date, time, timedelta

from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.models import User
from allocate.models import Allocation
from allocate.services import publish_allocations, run_allocation
from catalog.models import AuditLog, Lecturer, Preference, RegistrationPeriod
from thesis import services as tsv
from thesis.models import Council, CouncilMember, Submission


def perm(code):
    return Permission.objects.get(content_type__app_label="accounts", codename=code)


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class MatrixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=4, lecturers=4, topics=4, verbosity=0)
        cls.khoa = User.objects.get(username="khoa01")
        cls.gv = User.objects.get(username="gv001")
        cls.gv2 = User.objects.get(username="gv002")
        cls.group = Group.objects.create(name="Thư ký")
        cls.group.permissions.add(perm("hoi_dong"))
        cls.group.user_set.add(cls.gv)
        cls.gv.user_permissions.add(perm("thong_ke"))

    def post(self, ma, user=None):
        self.client.force_login(user or self.khoa)
        return self.client.post("/khoa/phan-quyen/", {"action": "doi-quyen", "ma": ma})

    def test_matrix_shows_roles_groups_and_people(self):
        self.client.force_login(self.khoa)
        resp = self.client.get("/khoa/phan-quyen/")
        m = resp.context["matrix"]
        self.assertEqual(len(m["cols"]), 9)
        self.assertEqual([r["name"] for r in m["roles"]], ["Sinh viên", "Giảng viên", "Khoa"])
        self.assertTrue(all(c["on"] for c in m["roles"][2]["cells"]))
        self.assertFalse(any(c["on"] for c in m["roles"][0]["cells"]))
        [person] = m["people"]  # chỉ gv001 có quyền ngoài mặc định
        self.assertEqual(person["user"], self.gv)
        cells = {c["label"]: c for c in person["cells"]}
        self.assertEqual(cells["Quản lý hội đồng bảo vệ, chốt điểm"]["via"], "Thư ký")
        self.assertTrue(cells["Xem thống kê, rà soát trùng, xuất báo cáo"]["on"])
        self.assertContains(resp, "Nhóm Thư ký")
        self.assertContains(resp, "Riêng")
        self.assertContains(resp, "Chỉ Khoa")  # cột Phân quyền của nhóm không bấm được
        self.assertContains(resp, 'id="doiQuyen"')

    def test_matrix_queries_do_not_grow_with_rows(self):
        self.client.force_login(self.khoa)
        with CaptureQueriesContext(connection) as few:
            self.client.get("/khoa/phan-quyen/")
        for i in range(3):
            g = Group.objects.create(name=f"Nhóm {i}")
            g.permissions.add(perm("tai_lieu"))
            g.user_set.add(self.gv2)
            User.objects.get(username=f"gv00{i + 3}" if i < 2 else "sv001").user_permissions.add(perm("danh_muc"))
        with CaptureQueriesContext(connection) as many:
            self.client.get("/khoa/phan-quyen/")
        self.assertEqual(len(few), len(many))

    def test_toggle_group_and_personal_permissions_with_log(self):
        self.post(f"nhom:{self.group.pk}:bai_nop:1")
        self.assertTrue(self.group.permissions.filter(codename="bai_nop").exists())
        self.post(f"nhom:{self.group.pk}:hoi_dong:0")
        self.assertFalse(self.group.permissions.filter(codename="hoi_dong").exists())
        resp = self.post(f"nguoi:{self.gv2.pk}:tai_lieu:1")
        self.assertRedirects(resp, "/khoa/phan-quyen/#ma-tran", fetch_redirect_response=False)
        self.assertTrue(User.objects.get(pk=self.gv2.pk).has_perm("accounts.tai_lieu"))
        self.post(f"nguoi:{self.gv.pk}:thong_ke:0")
        self.assertFalse(User.objects.get(pk=self.gv.pk).has_perm("accounts.thong_ke"))
        logs = list(AuditLog.objects.filter(action__in=["group_perm", "user_perm"]).order_by("pk"))
        self.assertEqual(
            [(lg.action, lg.detail) for lg in logs][:2],
            [
                ("group_perm", {"quyen": "bai_nop", "bat": True}),
                ("group_perm", {"quyen": "hoi_dong", "bat": False}),
            ],
        )
        self.assertEqual(len(logs), 4)

    def test_server_rejects_bad_requests(self):
        self.assertEqual(self.post(f"nhom:{self.group.pk}:phan_quyen:1").status_code, 403)
        self.assertEqual(self.post(f"nguoi:{self.gv2.pk}:phan_quyen:1").status_code, 403)
        self.assertFalse(Permission.objects.filter(codename="phan_quyen", group__isnull=False).exists())
        other_khoa = User.objects.create_user("khoa02", password="x", role=User.Role.ADMIN)
        qt = User.objects.create_superuser("quantri", "qt@truong.edu.vn", "x")
        for target in (other_khoa, qt, self.khoa):
            self.assertEqual(self.post(f"nguoi:{target.pk}:thong_ke:1").status_code, 403)
        for bad in ("nhom:x:thong_ke:1", f"nhom:{self.group.pk}:khong_co:1", f"nhom:{self.group.pk}:thong_ke:2", ""):
            self.post(bad)
        self.assertFalse(self.group.permissions.filter(codename="thong_ke").exists())
        self.assertEqual(self.post("nhom:99999:thong_ke:1").status_code, 404)
        # người trong nhóm, kể cả nhóm có quyền khác, không tự đổi quyền được; Quản trị hệ thống cũng không
        self.assertEqual(self.post(f"nguoi:{self.gv.pk}:bai_nop:1", user=self.gv).status_code, 403)
        self.assertEqual(self.post(f"nguoi:{self.gv2.pk}:bai_nop:1", user=qt).status_code, 403)
        self.assertFalse(AuditLog.objects.filter(action__in=["group_perm", "user_perm"]).exists())


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class NeedsActionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=4, topics=6, verbosity=0)
        cls.khoa = User.objects.get(username="khoa01")
        cls.period = RegistrationPeriod.objects.get()

    def home_rows(self):
        self.client.force_login(self.khoa)
        return {r["label"]: r for r in self.client.get("/trang-chu/").context["can_xu_ly"]}

    def shown(self, url):
        """Số dòng trang đích hiện ra sau khi lọc."""
        ctx = self.client.get(url).context
        for key in ("shown", "page_obj", "rows"):
            if key in ctx:
                return ctx[key].paginator.count if key == "page_obj" else len(ctx[key])
        raise AssertionError(url)

    def assert_links_match(self, rows):
        for label, r in rows.items():
            self.assertGreater(r["n"], 0, label)  # số 0 thì ẩn dòng
            self.assertEqual(self.shown(r["url"]), r["n"], f"{label}: {r['url']}")

    def test_open_period_students_without_preferences(self):
        self.period.status = RegistrationPeriod.Status.OPEN
        self.period.save()
        st = Preference.objects.values_list("student_id", flat=True).first()
        Preference.objects.filter(student_id=st).delete()
        rows = self.home_rows()
        self.assertIn("Sinh viên chưa có nguyện vọng", rows)
        self.assert_links_match(rows)
        resp = self.client.get(rows["Sinh viên chưa có nguyện vọng"]["url"])
        self.assertContains(resp, "Đang lọc: Sinh viên chưa có nguyện vọng")

    def test_published_period_rows_match_filtered_pages(self):
        run_allocation(self.period, algorithm="GREEDY")
        publish_allocations(self.period)
        allocs = list(Allocation.objects.filter(period=self.period, topic__isnull=False).select_related("topic"))
        Submission.objects.create(allocation=allocs[0], version=1, report="a.pdf", status="APPROVED")
        Submission.objects.create(allocation=allocs[0], version=2, report="b.pdf", status="PENDING")
        Submission.objects.create(allocation=allocs[1], version=1, report="c.pdf", status="PENDING")
        Submission.objects.create(allocation=allocs[2], version=1, report="d.pdf", status="PENDING")
        Submission.objects.create(allocation=allocs[2], version=2, report="e.pdf", status="APPROVED")
        Council.objects.create(period=self.period, name="Nháp", room="A", date=date(2027, 1, 20), start_time=time(8))
        past = Council.objects.create(
            period=self.period,
            name="Đã họp",
            room="B",
            date=timezone.localdate() - timedelta(days=1),
            start_time=time(8),
            published_at=timezone.now(),
        )
        lecs = list(Lecturer.objects.exclude(pk=allocs[0].topic.lecturer_id)[:2])
        members = [
            CouncilMember.objects.create(council=past, lecturer=lec, role=r)
            for lec, r in zip(lecs, ["CHAIR", "SECRETARY"], strict=True)
        ]
        d = tsv.add_defense(past, allocs[0])
        d.grades.create(member=members[0], score=8)  # thư ký chưa chấm
        Allocation.objects.filter(pk=allocs[3].pk).update(topic=None)  # một SV chưa được xếp
        rows = self.home_rows()
        self.assertEqual(rows["Bài nộp chờ duyệt"]["n"], 2)
        self.assertEqual(rows["Hội đồng chưa gửi lịch"]["n"], 1)
        self.assertEqual(rows["Hội đồng thiếu điểm"]["n"], 1)
        self.assertGreaterEqual(rows["Sinh viên chưa được xếp đề tài"]["n"], 1)
        self.assertNotIn("Sinh viên chưa có nguyện vọng", rows)  # không có đợt đang mở
        self.assert_links_match(rows)
        d.grades.create(member=members[1], score=7)
        self.assertNotIn("Hội đồng thiếu điểm", self.home_rows())
        resp = self.client.get(f"/khoa/hoi-dong/?dot={self.period.pk}&loc=thieu-diem")
        self.assertContains(resp, "Không có hội đồng nào.")

    def test_block_hidden_when_nothing_to_do(self):
        Preference.objects.all().update(submitted=True)
        self.period.status = RegistrationPeriod.Status.CLOSED
        self.period.save()
        self.client.force_login(self.khoa)
        resp = self.client.get("/trang-chu/")
        self.assertEqual(resp.context["can_xu_ly"], [])
        self.assertNotContains(resp, "Cần xử lý")


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class SystemAdminPolishTests(TestCase):
    """Hai điểm phát hiện sau khi thử #15: thanh trên của Quản trị hệ thống không hiện đợt; nhật ký bỏ "#*"."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=2, lecturers=2, topics=2, verbosity=0)
        cls.qt = User.objects.create_superuser("quantri", "qt@truong.edu.vn", "x")
        cls.period = RegistrationPeriod.objects.get()

    def test_topbar_hides_period_for_system_admin(self):
        self.client.force_login(self.qt)
        self.assertNotContains(self.client.get("/he-thong/nhat-ky/"), self.period.name)
        self.client.force_login(User.objects.get(username="khoa01"))
        self.assertContains(self.client.get("/trang-chu/"), self.period.name)

    def test_log_entity_without_id(self):
        AuditLog.objects.all().delete()
        for eid in ("*", "", "7"):
            AuditLog.objects.create(user=self.qt, action="backup", entity="CSDL", entity_id=eid)
        self.client.force_login(self.qt)
        entities = [r["entity"] for r in self.client.get("/he-thong/nhat-ky/").context["rows"]]
        self.assertEqual(sorted(entities), ["CSDL", "CSDL", "CSDL #7"])
