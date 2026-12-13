"""Thông báo đẩy về điện thoại (Web Push, chuẩn VAPID): iPhone iOS 16.4+ đã cài app vào MH chính, Android Chrome,
máy tính. Khoá VAPID tạo một lần, lưu ngoài mã nguồn (VAPID_KEY_FILE); chưa cài pywebpush thì tắt lặng lẽ."""

import base64
import json
import os
from functools import cache

from django.conf import settings

try:
    from cryptography.hazmat.primitives import serialization
    from py_vapid import Vapid
    from pywebpush import WebPushException, webpush

    ENABLED = True
except ImportError:  # máy chưa cài gói → web vẫn chạy, chỉ không có thông báo đẩy
    ENABLED = False


@cache
def _vapid(path):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        v = Vapid()
        v.generate_keys()
        v.save_key(path)
        os.chmod(path, 0o600)
    return Vapid.from_file(path)


def public_key():
    """Khoá công khai cho trình duyệt (applicationServerKey), base64url không đệm."""
    if not ENABLED:
        return ""
    raw = _vapid(settings.VAPID_KEY_FILE).public_key.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def subscriptions(user):
    """Danh sách thiết bị (dữ liệu thuần) — đọc ở luồng gọi, gửi ở luồng nền."""
    if not ENABLED:
        return []
    return list(user.push_subscriptions.values("id", "endpoint", "p256dh", "auth"))


def send(subs, title, body, url="/trang-chu/"):
    """Đẩy tới từng thiết bị; thiết bị hết hạn thì xoá. Trả về số thiết bị gửi được. Lỗi mạng không ném ra ngoài."""
    from .models import PushSubscription

    data = json.dumps({"title": title, "body": body, "url": url}, ensure_ascii=False)
    claims = {"sub": settings.VAPID_SUBJECT}
    sent, dead = 0, []
    for s in subs:
        info = {"endpoint": s["endpoint"], "keys": {"p256dh": s["p256dh"], "auth": s["auth"]}}
        try:
            webpush(
                info,
                data,
                vapid_private_key=_vapid(settings.VAPID_KEY_FILE),
                vapid_claims=dict(claims),
                ttl=86400,
                timeout=10,
            )
            sent += 1
        except WebPushException as e:
            if e.response is not None and e.response.status_code in (404, 410):
                dead.append(s["id"])
        except Exception:  # noqa: BLE001 — mạng chập chờn: bỏ qua, lần sau gửi tiếp
            pass
    if dead:
        PushSubscription.objects.filter(id__in=dead).delete()
    return sent
