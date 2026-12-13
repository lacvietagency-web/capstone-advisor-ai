"""Tổng hợp phiếu SUS người dùng đã điền trong hệ thống.

python manage.py tong_hop_sus [--out sus.csv]
"""

import csv

from django.core.management.base import BaseCommand

from reports.models import SusResponse
from reports.sus import summarize

ROLE_LABELS = {"sinh_vien": "Sinh viên", "giang_vien": "Giảng viên", "khoa": "Khoa", "": "Khác"}


class Command(BaseCommand):
    help = "In điểm SUS trung bình và độ lệch chuẩn theo vai; --out ghi từng phiếu (ẩn danh) ra CSV."

    def add_arguments(self, parser):
        parser.add_argument("--out", help="Ghi từng phiếu ra CSV (không có tên người điền).")

    def handle(self, *args, **opts):
        rows = list(SusResponse.objects.order_by("pk"))
        if opts.get("out"):
            with open(opts["out"], "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["phieu", "vai", *[f"cau_{i}" for i in range(1, 11)], "diem_sus"])
                for i, r in enumerate(rows, start=1):
                    w.writerow([f"S{i:03d}", r.role, *r.answers, r.score])
        s = summarize(rows)

        def line(label, st):
            if not st["n"]:
                return f"{label}: chưa có phiếu"
            return f"{label}: n={st['n']}, trung bình {st['mean']:.1f}, độ lệch chuẩn {st['sd']:.1f}"

        self.stdout.write(line("Tất cả", s["all"]))
        for role, st in s["by_role"].items():
            self.stdout.write(line(ROLE_LABELS.get(role, role), st))
        if s["all"]["n"]:
            self.stdout.write("Mốc tham chiếu thường dùng là 68. Ít phiếu thì chỉ là kết quả sơ bộ.")
