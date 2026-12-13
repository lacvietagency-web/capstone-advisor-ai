"""Khôi phục CSDL SQLite từ bản sao lưu. TẮT máy chủ web trước khi chạy:
python manage.py khoi_phuc sao-luu/csdl-20261214-020000.sqlite3.gz --dong-y"""

from django.core.management.base import BaseCommand, CommandError

from reports import sao_luu


class Command(BaseCommand):
    help = "Ghi đè CSDL bằng một bản sao lưu .sqlite3.gz (bản hiện tại được giữ lại)."

    def add_arguments(self, parser):
        parser.add_argument("tep")
        parser.add_argument("--dong-y", action="store_true", help="xác nhận đã tắt máy chủ web và muốn ghi đè")

    def handle(self, tep, dong_y, **opts):
        if not tep.endswith(".sqlite3.gz"):
            raise CommandError("Chỉ khôi phục được bản CSDL SQLite (.sqlite3.gz). Bản .json.gz dùng loaddata.")
        if not dong_y:
            raise CommandError("Tắt máy chủ web trước, rồi chạy lại kèm --dong-y.")
        keep = sao_luu.restore_db(tep)
        self.stdout.write(f"Đã khôi phục từ {tep}. Bản trước khi khôi phục: {keep}")
