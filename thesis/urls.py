from django.urls import path

from . import views as v

urlpatterns = [
    path("nop-bai/", v.student_thesis, name="student_thesis"),
    path("bai-nop/<int:pk>/", v.submission_detail, name="submission_detail"),
    path("bai-nop/<int:pk>/tep/<slug:kind>/", v.submission_file, name="submission_file"),
    path("huong-dan/", v.lecturer_advisees, name="lecturer_advisees"),
    path("hoi-dong-cua-toi/", v.my_councils, name="my_councils"),
    path("hoi-dong-cua-toi/<int:pk>/", v.council_grade, name="council_grade"),
    path("khoa/bai-nop/", v.faculty_submissions, name="faculty_submissions"),
    path("khoa/hoi-dong/", v.council_list, name="council_list"),
    path("khoa/hoi-dong/them/", v.council_edit, name="council_new"),
    path("khoa/hoi-dong/<int:pk>/", v.council_detail, name="council_detail"),
    path("khoa/hoi-dong/<int:pk>/sua/", v.council_edit, name="council_edit"),
]
