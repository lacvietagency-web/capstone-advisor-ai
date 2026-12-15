"""Đo "10.000 lượt truy cập": mỗi lượt = vào trang đăng nhập, đăng nhập thật, xem trung bình ~7 trang (nghỉ 2–5 s)
rồi rời đi; người dùng ảo đó quay lại như một lượt mới bằng tài khoản khác (xoá cookie như trình duyệt mới).
Số lượt = số yêu cầu "/dang-nhap/ [POST]". Lượt ~25 s → 500 người online cùng lúc ≈ 20 lượt/giây ≈ 10.000 lượt/8 phút:
    locust -f docs/nghiem-thu/locustfile_10k.py --host http://127.0.0.1:8199 --headless -u 500 -r 10 -t 9m
Chạy trên bản sao, KHÔNG chạy vào máy thật. Hành vi từng vai lấy nguyên từ locustfile.py.
"""

import random

import locustfile as base
from locust import task


class SV(base.Student):
    @task(3)  # tổng trọng số việc của SV là 18 → trung bình ~7 trang thì rời đi
    def new_visit(self):
        self.client.cookies.clear()
        base.login(self.client, f"sv{random.randint(1, base.N_STUDENTS):03d}")
        self.topic_ids = []


class GV(base.Lecturer):
    @task(2)
    def new_visit(self):
        self.client.cookies.clear()
        base.login(self.client, f"gv{random.randint(1, base.N_LECTURERS):03d}")
        self.own = []  # đề tài của GV trước không còn là của mình


class Khoa(base.Faculty):
    @task(2)
    def new_visit(self):
        self.client.cookies.clear()
        base.login(self.client, "khoa01")
