"""Nạp kho văn bản đồ án khoá trước cho chức năng kiểm tra trùng nội dung.

  python manage.py nap_kho_van_ban <thư mục>

Thư mục có index.jsonl (mỗi dòng {"file": "kt001.txt", "title": "...", "year": 2025}) và các tệp .txt / .pdf / .docx.
Văn bản nên đã che thông tin cá nhân (tên, MSSV, SĐT). Kết quả ghi vào MEDIA_ROOT/kho-van-ban (ghi đè kho cũ).
"""

import json
import re
import shutil
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from catalog.models import ArchivedTopic
from thesis.plagiarism import build_corpus, corpus_dir, extract_text


def _key(s):
    return re.sub(r"\W+", " ", (s or "").lower()).strip()


class Command(BaseCommand):
    help = "Nạp kho văn bản đồ án khoá trước (toàn văn) để so trùng bài nộp."

    def add_arguments(self, parser):
        parser.add_argument("folder")

    def handle(self, folder, **opts):
        folder = Path(folder)
        index = folder / "index.jsonl"
        if not index.exists():
            raise CommandError(f"Không thấy {index}")
        archived = {_key(a.title): a for a in ArchivedTopic.objects.all()}

        def items():
            for line in index.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                o = json.loads(line)
                a = archived.get(_key(o.get("title")))
                meta = {
                    "title": o.get("title") or (a.title if a else o["file"]),
                    "year": o.get("year") or (a.year if a else None),
                    "archived_id": a.pk if a else None,
                }
                yield extract_text(folder / o["file"]), meta

        out = corpus_dir()
        tmp = out.with_name("kho-van-ban.moi")
        shutil.rmtree(tmp, ignore_errors=True)
        n_docs, n_fp, n_common = build_corpus(items(), tmp)
        if out.exists():
            shutil.rmtree(out)
        tmp.rename(out)
        self.stdout.write(
            self.style.SUCCESS(
                f"Đã nạp {n_docs} đồ án, {n_fp:,} dấu vân tay; loại {n_common:,} cụm câu mẫu (có ở >= 5% đồ án)."
            )
        )
