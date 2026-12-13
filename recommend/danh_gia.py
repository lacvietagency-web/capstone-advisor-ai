"""Nhãn thật cho RQ1: sinh viên chấm 1–5 sao các đề tài trong Top 5 gợi ý.

Chỉ lưu sao cho đề tài đang nằm trong Top 5 của chính SV đó (Recommendation có rank), kèm thứ hạng và điểm lúc chấm.
"""

from recommend.models import Recommendation, RecommendationRating

STARS_MIN, STARS_MAX = 1, 5
GOOD_STARS = 4  # từ 4 sao trở lên coi là "phù hợp" khi tính Precision@5 và NDCG@5 nhị phân


def parse_stars(value) -> int | None:
    """Đọc số sao từ form ("4" hoặc "sao4" từ nút sao); trả None nếu không phải số nguyên trong [1, 5]."""
    try:
        stars = int(str(value).removeprefix("sao"))
    except (TypeError, ValueError):
        return None
    return stars if STARS_MIN <= stars <= STARS_MAX else None


def rate_recommendation(student, topic_id, stars: int) -> RecommendationRating:
    """Lưu (hoặc ghi đè) số sao SV chấm cho một đề tài trong Top 5.

    Raise ValueError nếu đề tài không nằm trong Top 5 hiện tại của SV, hoặc số sao không hợp lệ.
    """
    if parse_stars(stars) is None:
        raise ValueError("Số sao phải từ 1 đến 5.")
    rec = Recommendation.objects.filter(student=student, topic_id=topic_id, rank__isnull=False).first()
    if rec is None:
        raise ValueError("Chỉ chấm được đề tài đang nằm trong Top 5 gợi ý của bạn.")
    rating, _ = RecommendationRating.objects.update_or_create(
        student=student,
        topic_id=topic_id,
        defaults={
            "stars": int(stars),
            "rank_shown": rec.rank,
            "score_shown": rec.final_score,
            "model_version": rec.model_version,
        },
    )
    return rating


def ratings_map(student) -> dict[int, int]:
    """{topic_id: số sao} của một SV, để trang Top 5 tô sẵn số sao đã chấm."""
    return dict(RecommendationRating.objects.filter(student=student).values_list("topic_id", "stars"))


def summarize(ratings) -> dict:
    """Tổng hợp sơ bộ nhãn thật theo từng SV rồi lấy trung bình.

    - Sao trung bình theo thứ hạng 1..5.
    - Precision@5 = (số đề tài ≥ 4 sao) / (số đề tài SV đã chấm).
    - NDCG@5 nhị phân (relevant = ≥ 4 sao) theo thứ tự hệ thống đã hiển thị, dùng experiments.metrics.
    """
    from experiments.metrics import compute_ndcg_at_k

    by_student: dict[int, list] = {}
    for r in ratings:
        by_student.setdefault(r.student_id, []).append(r)
    by_rank: dict[int, list[int]] = {}
    precisions, ndcgs = [], []
    for rows in by_student.values():
        rows = sorted(rows, key=lambda r: r.rank_shown or 99)
        for r in rows:
            by_rank.setdefault(r.rank_shown, []).append(r.stars)
        good = {r.topic_id for r in rows if r.stars >= GOOD_STARS}
        precisions.append(len(good) / len(rows))
        if good:  # NDCG không xác định khi SV không thấy đề tài nào phù hợp
            ndcgs.append(compute_ndcg_at_k([r.topic_id for r in rows], good, k=5))
    return {
        "students": len(by_student),
        "ratings": sum(len(v) for v in by_student.values()),
        "mean_stars_by_rank": {k: sum(v) / len(v) for k, v in sorted(by_rank.items(), key=lambda kv: kv[0] or 99)},
        "precision_at_5": sum(precisions) / len(precisions) if precisions else None,
        "ndcg_at_5": sum(ndcgs) / len(ndcgs) if ndcgs else None,
    }
