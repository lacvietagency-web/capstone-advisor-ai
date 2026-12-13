"""Sao lưu CSDL (và tệp tải lên khi có --tep). Cron: hằng đêm `sao_luu`, Chủ nhật `sao_luu --tep`."""

from django.core.management.base import BaseCommand

from catalog.models import AuditLog
from reports import sao_luu


class Command(BaseCommand):
    help = "Sao lưu CSDL (+ tệp tải lên với --tep), giữ --giu bản mới nhất mỗi loại."

    def add_arguments(self, parser):
        parser.add_argument("--tep", action="store_true", help="sao lưu cả tệp tải lên (bài nộp, tài liệu…)")
        parser.add_argument("--giu", type=int, default=sao_luu.GIU, help="số bản giữ lại mỗi loại")

    def handle(self, tep, giu, **opts):
        made = [sao_luu.backup_db()] + ([sao_luu.backup_media()] if tep else [])
        removed = sao_luu.prune(giu)
        AuditLog.objects.create(action="sao_luu", entity="CSDL", entity_id="*", detail=[p.name for p in made])
        for p in made:
            self.stdout.write(f"Đã sao lưu {p.name} ({p.stat().st_size // 1024} KB)")
        self.stdout.write(f"Xoá {removed} bản cũ, giữ {giu} bản mỗi loại.")
