"""Nhắc mốc tiến độ qua email — chạy mỗi ngày (cron): python manage.py nhac_tien_do"""

from django.core.management.base import BaseCommand

from thesis.services import remind_progress


class Command(BaseCommand):
    help = "Nhắc SV sắp tới hạn / quá hạn mốc tiến độ (mỗi lời nhắc gửi một lần)."

    def add_arguments(self, parser):
        parser.add_argument("--ngay", type=int, default=3, help="nhắc trước hạn bao nhiêu ngày (mặc định 3)")

    def handle(self, ngay, **opts):
        self.stdout.write(f"Đã gửi {remind_progress(days=ngay)} thư nhắc.")
