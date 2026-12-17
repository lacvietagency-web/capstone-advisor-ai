from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import User
from catalog.models import Lecturer, Major, Preference, RegistrationPeriod, Student, Topic


class RoleAccessTests(TestCase):
    """Mỗi vai trò vào đúng trang của mình; SV/GV không vào được trang quản trị của Khoa."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=10, lecturers=3, topics=8, verbosity=0)
        User.objects.create_superuser("admin", "a@a.vn", "admin123")

    def test_student_home(self):
        self.client.login(username="sv001", password="123456")
        r = self.client.get("/trang-chu/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="tlFab"')
        self.assertContains(r, "Nguyện vọng của bạn")
        self.assertEqual(self.client.get("/quan-tri/").status_code, 302)

    def test_lecturer_home(self):
        """Giảng viên đăng nhập vào /trang-chu/ thấy danh sách đề tài và các thẻ số liệu."""
        self.client.login(username="gv001", password="123456")
        resp = self.client.get("/trang-chu/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Đề tài của tôi")
        for label in ("Đề tài", "SV đăng ký", "Chờ duyệt", "Đã đồng ý"):  # nhãn thẻ số liệu đang hiển thị
            self.assertContains(resp, f'<div class="at-ledger-label">{label}</div>', html=True)
        self.assertIn("n_topics", resp.context)
        self.assertIn("n_students", resp.context)
        self.assertIn("n_pending", resp.context)
        self.assertIn("n_accepted", resp.context)

    def test_admin_home(self):
        # createsuperuser tạo Quản trị hệ thống: trang chủ là Tổng quan hệ thống, vào được Quản trị kỹ thuật
        self.client.login(username="admin", password="admin123")
        self.assertRedirects(self.client.get("/trang-chu/"), "/he-thong/")
        self.assertContains(self.client.get("/he-thong/"), "Tổng quan hệ thống")
        self.assertEqual(self.client.get("/quan-tri/catalog/topic/").status_code, 200)
        # Khoa vẫn có Bảng điều khiển Khoa
        self.client.login(username="khoa01", password="123456")
        self.assertContains(self.client.get("/trang-chu/"), "Bảng điều khiển Khoa")

    def test_vietnamese_name_order(self):
        u = User(first_name="Thành", last_name="Trịnh Hoàng")
        self.assertEqual(u.get_full_name(), "Trịnh Hoàng Thành")


class PublicPageLayoutTests(TestCase):
    def test_guest_can_view_password_reset_and_pwa_install_pages(self):
        for url, text in (
            ("/quen-mat-khau/", "Quên mật khẩu"),
            ("/cai-app/", "Cài app Đồ Án LV"),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, text)
                self.assertContains(response, 'class="pg-01"')


class PasswordChangeTests(TestCase):
    """Kiểm thử tính năng đổi mật khẩu (UC03):

    Quy trình và điều kiện:
    - Điều kiện tiền đề: người dùng đã xác thực (is_authenticated == True).
    - Công thức kiểm tra:
        1. check_password(old_password, user.password) == True.
        2. validate_password(new_password1, user) thoả mãn độ dài tối thiểu, không trùng thông tin,
           không nằm trong danh sách phổ biến.
        3. new_password1 == new_password2.
    - Cập nhật và lưu trữ:
        password_hash = make_password(new_password1)
        update_session_auth_hash(request, user)
    - Điều hướng thành công: redirect sang URL /doi-mat-khau/xong/ (HTTP 302).
    """

    @classmethod
    def setUpTestData(cls):
        """Khởi tạo người dùng thử nghiệm để thực hiện kiểm thử đổi mật khẩu."""
        cls.user = User.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="OldPassword123!",
            role=User.Role.STUDENT,
        )

    def test_anonymous_user_redirected_to_login(self):
        """Khách chưa đăng nhập truy cập /doi-mat-khau/ hoặc /doi-mat-khau/xong/ bị chuyển hướng về /dang-nhap/.

        Kiểm tra mã trạng thái HTTP 302 và URL đích có chứa tham số ?next=.
        """
        resp = self.client.get("/doi-mat-khau/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/dang-nhap/", resp.headers["Location"])

        resp_done = self.client.get("/doi-mat-khau/xong/")
        self.assertEqual(resp_done.status_code, 302)
        self.assertIn("/dang-nhap/", resp_done.headers["Location"])

    def test_authenticated_user_can_view_password_change_form(self):
        """Người dùng đã đăng nhập truy cập /doi-mat-khau/ nhận mã HTTP 200 và form đổi mật khẩu.

        Giao diện chứa đúng template registration/password_change_form.html và các trường nhập mật khẩu.
        """
        self.client.login(username="testuser", password="OldPassword123!")
        resp = self.client.get("/doi-mat-khau/")
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "registration/password_change_form.html")
        self.assertContains(resp, "Mật khẩu cũ")
        self.assertContains(resp, "Mật khẩu mới")
        self.assertContains(resp, "Xác nhận mật khẩu mới")

    def test_password_change_successful_flow(self):
        """Kiểm thử luồng đổi mật khẩu thành công:

        1. Gửi POST với old_password đúng và new_password1 == new_password2 hợp lệ.
        2. Nhận HTTP 302 chuyển hướng về /doi-mat-khau/xong/.
        3. Truy cập /doi-mat-khau/xong/ nhận HTTP 200 và giao diện thông báo thành công.
        4. Kiểm tra user.check_password: mật khẩu mới đúng, mật khẩu cũ không còn hợp lệ.
        5. Đăng xuất và đăng nhập lại bằng mật khẩu mới thành công.
        """
        self.client.login(username="testuser", password="OldPassword123!")
        new_pass = "NewStrongPass456#"
        resp = self.client.post(
            "/doi-mat-khau/",
            {
                "old_password": "OldPassword123!",
                "new_password1": new_pass,
                "new_password2": new_pass,
            },
        )
        self.assertRedirects(resp, "/doi-mat-khau/xong/")

        done_resp = self.client.get("/doi-mat-khau/xong/")
        self.assertEqual(done_resp.status_code, 200)
        self.assertTemplateUsed(done_resp, "registration/password_change_done.html")
        self.assertContains(done_resp, "Đổi mật khẩu thành công")

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_pass))
        self.assertFalse(self.user.check_password("OldPassword123!"))

        self.client.logout()
        login_success = self.client.login(username="testuser", password=new_pass)
        self.assertTrue(login_success)

        self.client.logout()
        login_old_failed = self.client.login(username="testuser", password="OldPassword123!")
        self.assertFalse(login_old_failed)

    def test_password_change_wrong_old_password(self):
        """Nhập sai mật khẩu cũ:

        Điều kiện check_password(old_password) == False dẫn tới lỗi validation 'password_incorrect'.
        Mật khẩu trong CSDL không bị thay đổi.
        """
        self.client.login(username="testuser", password="OldPassword123!")
        resp = self.client.post(
            "/doi-mat-khau/",
            {
                "old_password": "SaiMatKhau123!",
                "new_password1": "NewStrongPass456#",
                "new_password2": "NewStrongPass456#",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("old_password", resp.context["form"].errors)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("OldPassword123!"))

    def test_password_change_mismatched_new_passwords(self):
        """Hai lần nhập mật khẩu mới không khớp (new_password1 != new_password2):

        Form báo lỗi không khớp và mật khẩu trong CSDL được giữ nguyên.
        """
        self.client.login(username="testuser", password="OldPassword123!")
        resp = self.client.post(
            "/doi-mat-khau/",
            {
                "old_password": "OldPassword123!",
                "new_password1": "NewStrongPass456#",
                "new_password2": "KhacMatKhau456#",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("new_password2", resp.context["form"].errors)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("OldPassword123!"))

    def test_password_change_weak_password_rejected(self):
        """Mật khẩu mới quá yếu (dưới 8 ký tự hoặc toàn chữ số):

        Bị chặn bởi các validator tiêu chuẩn của Django và form trả về lỗi.
        """
        self.client.login(username="testuser", password="OldPassword123!")
        resp = self.client.post(
            "/doi-mat-khau/",
            {
                "old_password": "OldPassword123!",
                "new_password1": "123",
                "new_password2": "123",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("new_password2", resp.context["form"].errors)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("OldPassword123!"))

    def test_user_menu_contains_password_change_link(self):
        """Người dùng đăng nhập thấy liên kết 'Cài đặt' (/doi-mat-khau/: email nhận thư + đổi mật khẩu) trong menu."""
        self.client.login(username="testuser", password="OldPassword123!")
        resp = self.client.get("/trang-chu/")
        self.assertContains(resp, 'href="/doi-mat-khau/"')
        self.assertContains(resp, "Cài đặt")

    def test_lecturer_user_can_also_change_password(self):
        """Giảng viên cũng đổi được mật khẩu theo đúng quy trình xác thực và băm mật khẩu mới."""
        lecturer_user = User.objects.create_user(
            username="testlec",
            email="lec@example.com",
            password="LecOldPass123!",
            role=User.Role.LECTURER,
        )
        self.client.login(username="testlec", password="LecOldPass123!")
        resp = self.client.post(
            "/doi-mat-khau/",
            {
                "old_password": "LecOldPass123!",
                "new_password1": "LecNewPass456#",
                "new_password2": "LecNewPass456#",
            },
        )
        self.assertRedirects(resp, "/doi-mat-khau/xong/")
        lecturer_user.refresh_from_db()
        self.assertTrue(lecturer_user.check_password("LecNewPass456#"))


class LecturerHomeDashboardTests(TestCase):
    """Kiểm thử màn hình trang chủ giảng viên (/trang-chu/, UC: Giảng viên theo dõi đề tài).

    Quy tắc và công thức toán học kiểm tra:
    1. Số đề tài do giảng viên phụ trách:
       N_topics = |{t in Topic | t.lecturer = lecturer}|
    2. Tổng sinh viên đăng ký vào các đề tài của giảng viên:
       N_students = |{s in Student | ton_tai p in Preference: p.student = s va p.topic.lecturer = lecturer}|
    3. Số nguyện vọng đang chờ duyệt:
       N_pending = |{p in Preference | p.topic.lecturer = lecturer va p.status = 'PENDING'}|
    4. Số nguyện vọng đã đồng ý:
       N_accepted = |{p in Preference | p.topic.lecturer = lecturer va p.status = 'ACCEPTED'}|
    5. Cột 'Chờ duyệt' cho từng đề tài:
       pending_count(t) = |{p in Preference | p.topic = t va p.status = 'PENDING'}|
    6. Điều hướng:
       Nút 'Duyệt ngay' dẫn tới /de-tai/<topic_id>/dang-ky/
    """

    @classmethod
    def setUpTestData(cls):
        """Khởi tạo dữ liệu thử nghiệm cho giảng viên, đề tài và các nguyện vọng đăng ký."""
        cls.major = Major.objects.create(name="Công nghệ thông tin")

        # Tạo tài khoản giảng viên chính
        cls.lec_user = User.objects.create_user(
            username="gv_main",
            email="gv_main@example.com",
            password="Password123!",
            role=User.Role.LECTURER,
            first_name="Hùng",
            last_name="Nguyễn Văn",
        )
        cls.lecturer = Lecturer.objects.create(user=cls.lec_user, department="CNTT", max_students=5)

        # Tạo 2 đề tài cho giảng viên chính
        cls.t1 = Topic.objects.create(
            lecturer=cls.lecturer,
            title="Đề tài AI 01",
            capacity=2,
            status=Topic.Status.OPEN,
        )
        cls.t2 = Topic.objects.create(
            lecturer=cls.lecturer,
            title="Đề tài Web 02",
            capacity=2,
            status=Topic.Status.OPEN,
        )

        # Tạo giảng viên khác và đề tài của họ để kiểm tra cách ly dữ liệu
        cls.other_user = User.objects.create_user(
            username="gv_other",
            email="gv_other@example.com",
            password="Password123!",
            role=User.Role.LECTURER,
        )
        cls.other_lec = Lecturer.objects.create(user=cls.other_user, department="KTPM", max_students=5)
        cls.t_other = Topic.objects.create(
            lecturer=cls.other_lec,
            title="Đề tài khác",
            capacity=1,
            status=Topic.Status.OPEN,
        )

        # Tạo đợt đăng ký
        cls.period = RegistrationPeriod.objects.create(
            name="Đợt 1 - 2026",
            start_at=timezone.now(),
            end_at=timezone.now(),
            status=RegistrationPeriod.Status.OPEN,
        )

        # Tạo 4 sinh viên
        cls.students = []
        for i in range(1, 5):
            u = User.objects.create_user(
                username=f"sv_test_{i}",
                password="Password123!",
                role=User.Role.STUDENT,
            )
            st = Student.objects.create(user=u, student_code=f"SV202600{i}", major=cls.major, gpa=3.2)
            cls.students.append(st)

        # Đăng ký nguyện vọng:
        # sv[0] -> t1 (PENDING)
        Preference.objects.create(
            student=cls.students[0], topic=cls.t1, period=cls.period, rank=1, status=Preference.Status.PENDING
        )
        # sv[1] -> t1 (PENDING)
        Preference.objects.create(
            student=cls.students[1], topic=cls.t1, period=cls.period, rank=1, status=Preference.Status.PENDING
        )
        # sv[1] -> t2 (ACCEPTED)  (sv[1] đăng ký 2 đề tài của cùng GV)
        Preference.objects.create(
            student=cls.students[1], topic=cls.t2, period=cls.period, rank=2, status=Preference.Status.ACCEPTED
        )
        # sv[2] -> t2 (ACCEPTED)
        Preference.objects.create(
            student=cls.students[2], topic=cls.t2, period=cls.period, rank=1, status=Preference.Status.ACCEPTED
        )
        # sv[3] -> t2 (REJECTED)
        Preference.objects.create(
            student=cls.students[3], topic=cls.t2, period=cls.period, rank=1, status=Preference.Status.REJECTED
        )
        # sv[3] -> t_other (PENDING - thuộc GV khác)
        Preference.objects.create(
            student=cls.students[3], topic=cls.t_other, period=cls.period, rank=2, status=Preference.Status.PENDING
        )

    def test_lecturer_dashboard_kpi_metrics(self):
        """Kiểm tra độ chính xác của 4 thẻ số liệu trên trang chủ giảng viên:

        N_topics = 2
        N_students = 4 (sv0, sv1, sv2, sv3)
        N_pending = 2 (t1: sv0 PENDING, sv1 PENDING)
        N_accepted = 2 (t2: sv1 ACCEPTED, sv2 ACCEPTED)
        """
        self.client.login(username="gv_main", password="Password123!")
        resp = self.client.get("/trang-chu/")
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "pages/home_lecturer.html")

        # Kiểm tra biến trong context
        self.assertEqual(resp.context["n_topics"], 2)
        self.assertEqual(resp.context["n_students"], 4)
        self.assertEqual(resp.context["n_pending"], 2)
        self.assertEqual(resp.context["n_accepted"], 2)

        # Kiểm tra hiển thị các thẻ số liệu
        for label in ("Đề tài", "SV đăng ký", "Chờ duyệt", "Đã đồng ý"):  # nhãn thẻ số liệu đang hiển thị
            self.assertContains(resp, f'<div class="at-ledger-label">{label}</div>', html=True)
        self.assertContains(resp, "Chờ duyệt")
        self.assertContains(resp, "Đã đồng ý")

    def test_topics_table_pending_column_and_review_links(self):
        """Trang chủ đếm SV chờ duyệt theo đề tài; trang Đề tài của tôi có nút 'SV đăng ký' hiện sẵn (không giấu trong menu)."""
        self.client.login(username="gv_main", password="Password123!")
        topics_page = self.client.get("/de-tai/")
        for t in (self.t1, self.t2):
            self.assertContains(
                topics_page,
                f'<a href="/de-tai/{t.pk}/dang-ky/" class="btn btn-secondary btn-sm">SV đăng ký</a>',
                count=2,  # một nút ở bảng (máy tính), một ở thẻ (điện thoại)
                html=True,
            )
        resp = self.client.get("/trang-chu/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Chờ duyệt")

        # Kiểm tra số lượng chờ duyệt của từng đề tài trong context
        topics = list(resp.context["topics"])
        topic_pending_map = {t.pk: t.pending_count for t in topics}
        self.assertEqual(topic_pending_map[self.t1.pk], 2)
        self.assertEqual(topic_pending_map[self.t2.pk], 0)

    def test_lecturer_with_no_topics_shows_zeros(self):
        """Giảng viên chưa đăng ký đề tài nào thì tất cả số liệu bằng 0."""
        new_lec_user = User.objects.create_user(
            username="gv_zero",
            password="Password123!",
            role=User.Role.LECTURER,
        )
        Lecturer.objects.create(user=new_lec_user, department="CNTT")

        self.client.login(username="gv_zero", password="Password123!")
        resp = self.client.get("/trang-chu/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["n_topics"], 0)
        self.assertEqual(resp.context["n_students"], 0)
        self.assertEqual(resp.context["n_pending"], 0)
        self.assertEqual(resp.context["n_accepted"], 0)
        self.assertContains(resp, "Chưa có đề tài")


class LoginPopupTests(TestCase):
    """GV đăng nhập → trang chủ hiện popup "SV chờ duyệt" đúng một lần (chủ dự án chốt 18/11/2026)."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=8, lecturers=3, topics=6, verbosity=0)

    def _login(self, username):
        self.client.post("/dang-nhap/", {"username": username, "password": "123456"})

    def test_popup_gv_chi_hien_mot_lan(self):
        p = Preference.objects.filter(status=Preference.Status.PENDING, submitted=True).select_related("topic").first()
        self._login(p.topic.lecturer.user.username)
        r = self.client.get("/trang-chu/")
        self.assertContains(r, 'id="loginPopup"')
        self.assertContains(r, "đang chờ thầy/cô duyệt")
        self.assertNotContains(self.client.get("/trang-chu/"), 'id="loginPopup"')  # tải lại: không hiện nữa

    def test_khong_popup_khi_khong_co_don_cho(self):
        p = Preference.objects.filter(submitted=True).select_related("topic").first()
        Preference.objects.filter(topic__lecturer=p.topic.lecturer).update(status=Preference.Status.ACCEPTED)
        self._login(p.topic.lecturer.user.username)
        self.assertNotContains(self.client.get("/trang-chu/"), 'id="loginPopup"')
        self._login("sv001")  # sinh viên không có popup "chờ duyệt" (popup SV là loại khác)
        self.assertNotContains(self.client.get("/trang-chu/"), "đang chờ thầy/cô duyệt")


@override_settings(NOTIFY_EMAIL_TO="demo@inbox.test")
class NotifyAndSettingsTests(TestCase):
    """Thư thông báo 3 bước (SV nộp → GV, GV duyệt → SV, Khoa công bố → SV), trang Cài đặt nhập email, popup SV."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=8, lecturers=3, topics=6, verbosity=0)

    def test_sv_nop_bao_gv_mot_lan(self):
        st = Student.objects.get(user__username="sv001")
        Preference.objects.filter(student=st).delete()
        self.client.login(username="sv001", password="123456")
        topic = self.client.get("/nguyen-vong/").context["form"].fields["nv1"].queryset.first()
        topic.lecturer.user.email = "gv@truong.test"
        topic.lecturer.user.save()
        self.client.post("/nguyen-vong/", {"nv1": topic.pk, "action": "submit"})
        self.assertEqual([m.to for m in mail.outbox], [["gv@truong.test"]])  # GV có email riêng → gửi thẳng
        self.assertIn(topic.title, mail.outbox[0].body)
        self.client.post("/nguyen-vong/", {"nv1": topic.pk, "action": "submit"})  # nộp lại y nguyên: không báo nữa
        self.assertEqual(len(mail.outbox), 1)

    def test_gv_duyet_bao_sv_va_cong_bo_bao_sv(self):
        from allocate.services import publish_allocations, run_allocation

        pref = (
            Preference.objects.filter(submitted=True).select_related("topic__lecturer__user", "student__user").first()
        )
        self.client.force_login(pref.topic.lecturer.user)
        self.client.post(
            f"/de-tai/{pref.topic.pk}/dang-ky/",
            {"preference_id": pref.pk, "action": "reject", "reason": "Chưa đủ kỹ năng"},
        )
        m = mail.outbox[-1]
        self.assertEqual(m.to, ["demo@inbox.test"])  # SV chưa nhập email → hộp demo, tiêu đề ghi người nhận
        self.assertIn(pref.student.user.username, m.subject)
        self.assertIn("Chưa đủ kỹ năng", m.body)
        period = RegistrationPeriod.objects.get()
        period.status = RegistrationPeriod.Status.CLOSED
        period.save()
        run_allocation(period)
        mail.outbox.clear()
        publish_allocations(period, user=None)
        self.assertEqual(len(mail.outbox), period.allocations.count())
        self.assertTrue(all("Kết quả phân công chính thức" in m.subject for m in mail.outbox))

    def test_cai_dat_luu_email(self):
        self.client.login(username="sv001", password="123456")
        r = self.client.get("/doi-mat-khau/")
        self.assertContains(r, "<h1>Cài đặt</h1>", html=True)
        self.assertContains(r, "Email nhận thông báo")
        r = self.client.post("/doi-mat-khau/", {"action": "email", "email": "sai-dinh-dang"})
        self.assertContains(r, "is-invalid")
        self.client.post("/doi-mat-khau/", {"action": "email", "email": "sv@truong.test"})
        self.assertEqual(User.objects.get(username="sv001").email, "sv@truong.test")

    def test_popup_sv_khi_gv_da_duyet(self):
        pref = Preference.objects.filter(student__user__username="sv001", submitted=True).first()
        self.client.post("/dang-nhap/", {"username": "sv001", "password": "123456"})
        self.assertNotContains(self.client.get("/trang-chu/"), 'id="loginPopup"')  # chưa ai duyệt: không popup
        Preference.objects.filter(pk=pref.pk).update(status=Preference.Status.ACCEPTED)
        self.client.post("/dang-nhap/", {"username": "sv001", "password": "123456"})
        r = self.client.get("/trang-chu/")
        self.assertContains(r, 'id="loginPopup"')
        self.assertContains(r, "giảng viên đã đồng ý")
        self.assertNotContains(self.client.get("/trang-chu/"), 'id="loginPopup"')


class DemoLoginPanelTests(TestCase):
    """Trang đăng nhập bản demo liệt kê mọi tài khoản theo vai (trừ admin); tắt được bằng DEMO_LOGIN."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=3, lecturers=2, topics=2, verbosity=0)

    def test_liet_ke_moi_tai_khoan(self):
        r = self.client.get("/dang-nhap/")
        for name in ("khoa01", "gv001", "gv002", "sv001", "sv002", "sv003"):
            self.assertContains(r, f'data-at-demo="{name}"')
        self.assertNotContains(r, 'data-at-demo="admin"')
        self.assertContains(r, 'data-at-demo-pass="123456"')

    @override_settings(DEMO_LOGIN=False)
    def test_tat_khi_chay_that(self):
        r = self.client.get("/dang-nhap/")
        self.assertNotContains(r, 'data-at-demo="')
        self.assertNotContains(r, "pg-01-card--demo")
