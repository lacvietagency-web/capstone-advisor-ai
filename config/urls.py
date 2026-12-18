from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from django.views.generic import RedirectView, TemplateView

from accounts import he_thong, menu
from accounts import quan_ly as aq
from accounts.views import CaiDatView, DangNhapView, home, root
from allocate import views as av
from assistant import views as asv
from catalog import gvhd
from catalog import quan_ly as cq
from catalog import views as cv
from config import pwa
from recommend import views as recv
from reports import views as rv

urlpatterns = [
    path("", root),
    path("manifest.webmanifest", pwa.manifest, name="pwa_manifest"),
    path("sw.js", pwa.service_worker, name="pwa_sw"),
    path("offline/", pwa.offline, name="pwa_offline"),
    path("cai-app/", pwa.install, name="pwa_install"),
    path("thong-bao/bat/", pwa.push_subscribe, name="push_subscribe"),
    path("thong-bao/tat/", pwa.push_unsubscribe, name="push_unsubscribe"),
    path("thong-bao/thu/", pwa.push_test, name="push_test"),
    path("trang-chu/", home, name="home"),
    path("dang-nhap/", DangNhapView.as_view(), name="login"),
    path("trinh-bay/", rv.trinh_bay, name="trinh_bay"),  # trang trình bày cho GVHD, công khai
    path("gop-y/", rv.gop_y, name="gop_y"),
    path("khao-sat-sus/", rv.sus_survey, name="sus_survey"),
    path("goi-y/<int:topic_id>/cham-sao/", recv.rate_topic, name="rate_recommendation"),
    path("dang-xuat/", auth_views.LogoutView.as_view(), name="logout"),
    path(
        "doi-mat-khau/",
        CaiDatView.as_view(),  # trang Cài đặt: email nhận thông báo + đổi mật khẩu
        name="password_change",
    ),
    path(
        "doi-mat-khau/xong/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="registration/password_change_done.html",
        ),
        name="password_change_done",
    ),
    path("ho-so/", cv.student_profile, name="student_profile"),
    path("nguyen-vong/", cv.student_preferences, name="student_preferences"),
    path("de-xuat-de-tai/", cv.student_propose, name="student_propose"),
    path("dang-ky-gvhd/", gvhd.student_advisors, name="student_advisors"),
    path("gv/sv-xin-huong-dan/", gvhd.lecturer_advisor_requests, name="lecturer_advisor_requests"),
    path("ket-qua/", av.student_allocation_result, name="student_allocation_result"),
    path("de-tai/", cv.lecturer_topics, name="lecturer_topics"),
    path("de-tai/them/", cv.lecturer_topic_edit, name="lecturer_topic_new"),
    path("de-tai/nhap-excel/", cv.lecturer_topic_import, name="lecturer_topic_import"),
    path("de-tai/nhap-excel/mau.xlsx", cv.lecturer_import_sample, name="lecturer_import_sample"),
    path("de-tai/<int:pk>/sua/", cv.lecturer_topic_edit, name="lecturer_topic_edit"),
    path("de-tai/<int:pk>/dang-ky/", cv.lecturer_registrations, name="lecturer_registrations"),
    path("khoa/phan-cong/", av.allocation_dashboard, name="allocation_dashboard"),
    path(
        "khoa/phan-cong/<int:period_id>/sinh-vien/<int:student_id>/",
        av.allocation_student_detail,
        name="allocation_student_detail",
    ),
    path("khoa/nhap-excel/", cv.faculty_import, name="faculty_import"),
    path("khoa/dot-dang-ky/moi/", cv.faculty_period_edit, name="faculty_period_new"),
    path("khoa/dot-dang-ky/<int:pk>/sua/", cv.faculty_period_edit, name="faculty_period_edit"),
    path("khoa/nhap-excel/mau.xlsx", cv.faculty_import_sample, name="faculty_import_sample"),
    path("khoa/thong-ke/", rv.faculty_statistics, name="faculty_statistics"),
    # đường dẫn cũ của trang Sao lưu (nay thuộc Quản trị hệ thống)
    path("khoa/sao-luu/", RedirectView.as_view(pattern_name="backups", query_string=True)),
    path("khoa/ra-soat-trung-lap/", cv.faculty_duplicates, name="faculty_duplicates"),
    path("ho-so-giang-vien/", cv.lecturer_profile, name="lecturer_profile"),
    path("ho-so-giang-vien/<int:pk>/", cv.lecturer_profile, name="lecturer_profile_detail"),
    path("danh-sach-de-tai/", cv.topic_list, name="topic_list"),
    path("danh-sach-de-tai/<int:pk>/", cv.topic_detail, name="topic_detail"),
    path("tro-ly/hoi/", asv.ask, name="assistant_ask"),
    path("", include("thesis.urls")),
    # tài liệu tham khảo, danh mục, người dùng, phân quyền
    path("tai-lieu/", cq.reference_list, name="reference_list"),
    path("tai-lieu/them/", cq.reference_edit, name="reference_new"),
    path("tai-lieu/<int:pk>/sua/", cq.reference_edit, name="reference_edit"),
    path("tai-lieu/<int:pk>/tep/", cq.reference_file, name="reference_file"),
    path("khoa/danh-muc/", cq.catalog_manage, name="catalog_manage"),
    path("khoa/dot/<int:pk>/", cq.period_detail, name="period_detail"),
    path("khoa/dot/xuat.xlsx", cq.period_list_xlsx, name="period_list_xlsx"),
    path("khoa/nguoi-dung/", aq.user_list, name="user_list"),
    path("khoa/nguoi-dung/them/", aq.user_edit, name="user_new"),
    path("khoa/nguoi-dung/<int:pk>/", aq.user_edit, name="user_edit"),
    path("khoa/phan-quyen/", aq.group_list, name="group_list"),
    path("khoa/phan-quyen/them/", aq.group_edit, name="group_new"),
    path("khoa/phan-quyen/menu/", menu.menu_manage, name="menu_manage"),
    path("khoa/phan-quyen/<int:pk>/", aq.group_edit, name="group_edit"),
    # Quản trị hệ thống: tài khoản Khoa, nhật ký, sao lưu (không vào phần chuyên môn)
    path("he-thong/", he_thong.overview, name="system_overview"),
    path("he-thong/tai-khoan/", aq.system_accounts, name="system_accounts"),
    path("he-thong/tai-khoan/them/", aq.system_account_edit, name="system_account_new"),
    path("he-thong/tai-khoan/<int:pk>/", aq.system_account_edit, name="system_account_edit"),
    path("he-thong/nhat-ky/", he_thong.audit_log, name="system_log"),
    path("he-thong/sao-luu/", rv.backups, name="backups"),
    # quên mật khẩu: gửi liên kết đặt lại qua email (Django có sẵn)
    path(
        "quen-mat-khau/",
        auth_views.PasswordResetView.as_view(
            template_name="registration/reset_form.html",
            email_template_name="registration/reset_email.txt",
            subject_template_name="registration/reset_subject.txt",
            # link trong thư theo SITE_URL, không theo Host của yêu cầu: Host giả sẽ gửi link về máy kẻ xấu
            extra_email_context={"site_url": settings.SITE_URL.rstrip("/")},
        ),
        name="password_reset",
    ),
    path(
        "quen-mat-khau/da-gui/",
        auth_views.PasswordResetDoneView.as_view(template_name="registration/reset_done.html"),
        name="password_reset_done",
    ),
    path(
        "dat-lai-mat-khau/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(template_name="registration/reset_confirm.html"),
        name="password_reset_confirm",
    ),
    path(
        "dat-lai-mat-khau/xong/",
        auth_views.PasswordResetCompleteView.as_view(template_name="registration/reset_complete.html"),
        name="password_reset_complete",
    ),
    path("quan-tri/", admin.site.urls),
]

if settings.DEBUG:  # trang mẫu thành phần ATLAS cho đội giao diện
    urlpatterns.append(path("mau-giao-dien/", TemplateView.as_view(template_name="styleguide.html")))
