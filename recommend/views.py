"""Màn hình của phần gợi ý: SV chấm sao đề tài trong Top 5 (nhãn thật cho RQ1)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from recommend.danh_gia import parse_stars, rate_recommendation


def _back(request):
    """Quay lại trang SV vừa đứng (chỉ trong cùng site), mặc định trang nguyện vọng."""
    nxt = request.POST.get("next") or ""
    if url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(nxt)
    return redirect("student_preferences")


@login_required
@require_POST
def rate_topic(request, topic_id):
    """SV bấm 1–5 sao cho một đề tài trong Top 5 của mình. Gọi bằng fetch thì trả JSON, gửi form thì quay lại trang."""
    if not getattr(request.user, "is_student", False) or not hasattr(request.user, "student"):
        raise PermissionDenied
    wants_json = "application/json" in request.headers.get("Accept", "")
    stars = parse_stars(request.POST.get("sao"))
    try:
        if stars is None:
            raise ValueError("Số sao phải từ 1 đến 5.")
        rating = rate_recommendation(request.user.student, topic_id, stars)
    except ValueError as e:
        if wants_json:
            return JsonResponse({"loi": str(e)}, status=400)
        messages.error(request, str(e))
        return _back(request)
    if wants_json:
        return JsonResponse({"ok": True, "sao": rating.stars})
    messages.success(request, f"Đã ghi {rating.stars} sao. Cảm ơn bạn đã giúp hệ thống gợi ý tốt hơn.")
    return _back(request)
