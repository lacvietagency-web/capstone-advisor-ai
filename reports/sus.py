"""Phiếu SUS (System Usability Scale, Brooke 1996) trong hệ thống: 10 câu, thang 1–5.

Cách tính: câu lẻ (1, 3, 5, 7, 9) điểm = trả lời − 1; câu chẵn (2, 4, 6, 8, 10) điểm = 5 − trả lời;
SUS = tổng 10 câu × 2,5 (thang 0–100). Mốc tham chiếu thường dùng là 68, không phải ngưỡng đạt.
"""

from statistics import mean, pstdev

from reports.models import SusResponse

SUS_QUESTIONS = [
    "Tôi nghĩ mình sẽ muốn dùng hệ thống này thường xuyên.",
    "Tôi thấy hệ thống phức tạp một cách không cần thiết.",
    "Tôi thấy hệ thống dễ dùng.",
    "Tôi nghĩ mình cần người hiểu kỹ thuật giúp mới dùng được hệ thống này.",
    "Tôi thấy các chức năng của hệ thống gắn kết tốt với nhau.",
    "Tôi thấy hệ thống có quá nhiều chỗ không nhất quán.",
    "Tôi nghĩ phần lớn mọi người sẽ học dùng hệ thống này rất nhanh.",
    "Tôi thấy hệ thống rất rườm rà khi dùng.",
    "Tôi cảm thấy tự tin khi dùng hệ thống.",
    "Tôi phải học nhiều thứ trước khi dùng được hệ thống này.",
]
SUS_SCALE = [(1, "Hoàn toàn không đồng ý"), (2, ""), (3, ""), (4, ""), (5, "Hoàn toàn đồng ý")]


def parse_answers(data) -> list[int] | None:
    """Đọc 10 câu cau_1..cau_10 từ form; trả None nếu thiếu câu nào hoặc có giá trị ngoài 1–5."""
    answers = []
    for i in range(1, len(SUS_QUESTIONS) + 1):
        try:
            v = int(data.get(f"cau_{i}"))
        except (TypeError, ValueError):
            return None
        if not 1 <= v <= 5:
            return None
        answers.append(v)
    return answers


def sus_score(answers: list[int]) -> float:
    """SUS = 2,5 × Σ_i s_i, với s_i = a_i − 1 nếu i lẻ, s_i = 5 − a_i nếu i chẵn (i đánh số từ 1)."""
    if len(answers) != len(SUS_QUESTIONS) or any(not 1 <= a <= 5 for a in answers):
        raise ValueError("Phiếu SUS cần đủ 10 câu, mỗi câu từ 1 đến 5.")
    total = sum((a - 1) if i % 2 == 1 else (5 - a) for i, a in enumerate(answers, start=1))
    return total * 2.5


def _role(user) -> str:
    if getattr(user, "is_student", False):
        return "sinh_vien"
    if getattr(user, "is_lecturer", False):
        return "giang_vien"
    if getattr(user, "is_faculty_admin", False):
        return "khoa"
    return ""


def save_response(user, answers: list[int], note: str = "") -> SusResponse:
    """Lưu (hoặc ghi đè) phiếu SUS của một tài khoản."""
    resp, _ = SusResponse.objects.update_or_create(
        user=user,
        defaults={"answers": answers, "score": sus_score(answers), "role": _role(user), "note": note[:2000]},
    )
    return resp


def summarize(responses) -> dict:
    """Số phiếu, trung bình và độ lệch chuẩn điểm SUS, tổng và theo vai."""

    def stats(scores):
        return {"n": len(scores), "mean": mean(scores) if scores else None, "sd": pstdev(scores) if scores else None}

    rows = list(responses)
    roles = sorted({r.role for r in rows})
    return {
        "all": stats([r.score for r in rows]),
        "by_role": {role: stats([r.score for r in rows if r.role == role]) for role in roles},
    }
