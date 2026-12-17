"""Nhắc mốc tiến độ + cảnh báo sớm SV nguy cơ trễ — chạy mỗi ngày (cron): python manage.py nhac_tien_do"""

import threading

from django.core.management.base import BaseCommand

from thesis.canh_bao import warn_high_risk
from thesis.services import recover_stale_jobs, remind_progress


class Command(BaseCommand):
    help = "Nhắc SV sắp tới hạn / quá hạn mốc tiến độ (mỗi lời nhắc gửi một lần)."

    def add_arguments(self, parser):
        parser.add_argument("--ngay", type=int, default=3, help="nhắc trước hạn bao nhiêu ngày (mặc định 3)")

    def handle(self, ngay, **opts):
        try:
            recover_stale_jobs()
        except Exception as exc:  # phục hồi lỗi không được chặn nhắc tiến độ và cảnh báo sớm
            self.stderr.write(f"Không thể phục hồi việc nền: {exc}")
        n = remind_progress(days=ngay)
        w = warn_high_risk()  # cảnh báo sớm: SV nguy cơ cao → GVHD + SV, mỗi tuần tối đa 1 lần
        # notify() gửi thư bằng luồng nền: chờ gửi xong rồi mới thoát, không thì tiến trình tắt làm mất thư
        for t in threading.enumerate():
            if t is not threading.current_thread() and t.daemon:
                t.join(timeout=60)
        self.stdout.write(f"Đã gửi {n} thư nhắc, {w} thư cảnh báo sớm.")
