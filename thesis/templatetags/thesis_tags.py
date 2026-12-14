from datetime import datetime

from django import template
from django.conf import settings
from django.utils import timezone

register = template.Library()


@register.filter
def muc_trung(v):
    """Màu nhãn % trùng: từ ngưỡng cảnh báo → đỏ, từ nửa ngưỡng → vàng, còn lại xanh."""
    if v is None:
        return ""
    warn = settings.PLAGIARISM_WARN
    return "danger" if v >= warn else "warning" if v * 2 >= warn else "success"


@register.filter
def nghin(n):
    """23487 → "23.487"."""
    try:
        return f"{int(n):,}".replace(",", ".")
    except (TypeError, ValueError):
        return n


@register.filter
def get_label(d, key):
    return d.get(key, key)


@register.filter
def gio_vn(iso):
    """Giờ lưu trong JSON dạng ISO (UTC) → giờ địa phương "11:00 14/12/2026"."""
    try:
        return f"{timezone.localtime(datetime.fromisoformat(iso)):%H:%M %d/%m/%Y}"
    except (TypeError, ValueError):
        return ""
