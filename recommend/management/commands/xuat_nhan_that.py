"""Xuất nhãn thật RQ1 (số sao SV chấm trong Top 5) ra CSV và in tổng hợp sơ bộ.

    python manage.py xuat_nhan_that --out experiments/nhan-that/nhan-that.csv

Không ghi tên hay mã SV: cột nguoi_tham_gia là số thứ tự ẩn danh theo khoá chính.
"""

import csv
import sys

from django.core.management.base import BaseCommand

from recommend.danh_gia import summarize
from recommend.models import RecommendationRating

FIELDS = ["nguoi_tham_gia", "ma_de_tai", "hang_hien_thi", "diem_hien_thi", "so_sao", "phien_ban_mo_hinh", "luc_cham"]


class Command(BaseCommand):
    help = "Xuất số sao SV chấm cho Top 5 gợi ý (nhãn thật RQ1) ra CSV và in Precision@5, NDCG@5 sơ bộ."

    def add_arguments(self, parser):
        parser.add_argument("--out", help="Đường dẫn tệp CSV; bỏ trống thì in ra màn hình.")

    def _write(self, out, ratings, alias):
        w = csv.writer(out)
        w.writerow(FIELDS)
        for r in ratings:
            score = "" if r.score_shown is None else f"{r.score_shown:.2f}"
            w.writerow(
                [
                    alias[r.student_id],
                    r.topic.code or r.topic_id,
                    r.rank_shown,
                    score,
                    r.stars,
                    r.model_version,
                    r.updated_at.isoformat(timespec="seconds"),
                ]
            )

    def handle(self, *args, **opts):
        ratings = list(RecommendationRating.objects.select_related("topic").order_by("student_id", "rank_shown"))
        alias = {sid: f"P{i:03d}" for i, sid in enumerate(sorted({r.student_id for r in ratings}), start=1)}
        if opts.get("out"):
            with open(opts["out"], "w", newline="", encoding="utf-8") as f:
                self._write(f, ratings, alias)
        else:
            self._write(sys.stdout, ratings, alias)
        s = summarize(ratings)
        self.stderr.write(f"{s['ratings']} lượt chấm của {s['students']} SV.")
        if s["students"]:
            by_rank = ", ".join(f"hạng {k}: {v:.2f}" for k, v in s["mean_stars_by_rank"].items())
            self.stderr.write(f"Sao trung bình theo hạng: {by_rank}")
            self.stderr.write(f"Precision@5 (≥4 sao): {s['precision_at_5']:.3f}")
            if s["ndcg_at_5"] is not None:
                self.stderr.write(f"NDCG@5 nhị phân (≥4 sao): {s['ndcg_at_5']:.3f}")
            self.stderr.write("Số liệu sơ bộ; cần đủ người chấm trước khi đưa vào báo cáo.")
