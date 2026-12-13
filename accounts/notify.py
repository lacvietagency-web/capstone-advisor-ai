"""Thư thông báo + thông báo đẩy về điện thoại (SV nộp NV → GV; GV duyệt → SV; Khoa công bố → SV).

Gửi tới email người dùng tự nhập ở trang Cài đặt; chưa nhập thì gửi về NOTIFY_EMAIL_TO (hộp chung của bản demo),
tiêu đề ghi người nhận thật. Không có cả hai thì bỏ qua. Lỗi SMTP không làm hỏng thao tác của người dùng.
"""

import threading

from django.conf import settings
from django.core.mail import send_mail
from django.db import connection

from . import push

SEED_DOMAIN = "@sv.capstone.edu.vn"  # email giả của seed_demo: gửi thật sẽ bị trả về, coi như chưa nhập


def _run(fn, *args, **kwargs):
    if settings.EMAIL_BACKEND.endswith("locmem.EmailBackend"):  # test: chạy ngay để kiểm mail.outbox / lệnh gửi
        fn(*args, **kwargs)
    else:  # ponytail: luồng nền mỗi việc, đủ cho vài chục thư/đợt; nhiều hơn thì dùng hàng đợi (Celery/cron)

        def job():
            try:
                fn(*args, **kwargs)
            finally:
                connection.close()  # luồng nền có thể đã mở kết nối CSDL (xoá thiết bị hết hạn)

        threading.Thread(target=job, daemon=True).start()


def notify(user, subject, body):
    """Thư + thông báo đẩy (nếu người nhận đã bật trên điện thoại). Tiêu đề thư = nội dung thông báo đẩy."""
    subs = push.subscriptions(user)
    if subs:
        _run(push.send, subs, "Đồ Án LV", subject)
    own = "" if user.email.endswith(SEED_DOMAIN) else user.email
    to = own or settings.NOTIFY_EMAIL_TO
    if not to:
        return
    if not own:
        subject = f"[gửi {user.get_full_name() or user.username} · {user.username}] {subject}"
    body = f"{body}\n\nXem trên hệ thống: {settings.SITE_URL}\n— Đồ Án LV (thư tự động, không cần trả lời)"
    testing = settings.EMAIL_BACKEND.endswith("locmem.EmailBackend")
    _run(send_mail, "Đồ Án LV: " + subject, body, None, [to], fail_silently=not testing)
