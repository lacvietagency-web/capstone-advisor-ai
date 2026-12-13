from django import template
from django.conf import settings

register = template.Library()


@register.filter
def muc_trung(v):
    """Màu nhãn % trùng: từ ngưỡng cảnh báo → đỏ, từ nửa ngưỡng → vàng, còn lại xanh."""
    if v is None:
        return ""
    warn = settings.PLAGIARISM_WARN
    return "danger" if v >= warn else "warning" if v * 2 >= warn else "success"
