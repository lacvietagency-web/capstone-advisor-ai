"""Ứng dụng trên điện thoại dạng PWA: iPhone (Safari → Chia sẻ → Thêm vào MH chính) và Android (Chrome → Cài đặt
ứng dụng). Không qua App Store / CH Play: dùng chính giao diện web, mở toàn màn hình như app."""

import json
from urllib.parse import urlsplit

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_POST

from accounts import push
from accounts.models import PushSubscription

VERSION = "20261214"  # đổi khi sửa sw.js hoặc trang ngoại tuyến → máy người dùng tự cập nhật


@cache_control(max_age=3600)
def manifest(request):
    data = {
        "name": "Đồ Án LV — Tư vấn và phân công đề tài tốt nghiệp",
        "short_name": "Đồ Án LV",
        "description": "Gợi ý đề tài, nguyện vọng, tiến độ, nộp bài, kiểm tra trùng, hội đồng bảo vệ.",
        "lang": "vi",
        "id": "/",
        "start_url": "/trang-chu/?nguon=app",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#142B4B",
        "theme_color": "#142B4B",
        "icons": [
            {"src": static("brand/app-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("brand/app-512.png"), "sizes": "512x512", "type": "image/png"},
            {
                "src": static("brand/app-maskable-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
        "shortcuts": [
            {"name": "Tiến độ đồ án", "url": "/tien-do/"},
            {"name": "Nộp bài", "url": "/nop-bai/"},
            {"name": "Hướng dẫn đồ án", "url": "/huong-dan/"},
        ],
    }
    return HttpResponse(json.dumps(data, ensure_ascii=False), content_type="application/manifest+json; charset=utf-8")


SW = """// Đồ Án LV — service worker (bản {v}). Chỉ lưu sẵn trang ngoại tuyến và tệp tĩnh; KHÔNG lưu trang có dữ liệu
// cá nhân (trang đã đăng nhập luôn lấy mới từ máy chủ).
const CACHE = "dalv-{v}";
const OFFLINE = "/offline/";
self.addEventListener("install", (e) => {{
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll([OFFLINE, "{icon}"])));
  self.skipWaiting();
}});
self.addEventListener("activate", (e) => {{
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))));
  self.clients.claim();
}});
self.addEventListener("fetch", (e) => {{
  const r = e.request;
  if (r.method !== "GET") return;
  const url = new URL(r.url);
  if (url.origin !== location.origin) return;
  if (r.mode === "navigate") {{
    e.respondWith(fetch(r).catch(() => caches.match(OFFLINE)));
    return;
  }}
  if (url.pathname.startsWith("/static/")) {{
    e.respondWith(caches.match(r).then((hit) => hit || fetch(r).then((res) => {{
      if (res.ok) {{ const cp = res.clone(); caches.open(CACHE).then((c) => c.put(r, cp)); }}
      return res;
    }})).catch(() => Response.error()));  // mạng rớt / trang đã chuyển: trả lỗi mạng bình thường, không ném lỗi trong SW
  }}
}});
self.addEventListener("push", (e) => {{
  let d = {{}};
  try {{ d = e.data ? e.data.json() : {{}}; }} catch (_) {{ d = {{ body: e.data.text() }}; }}
  e.waitUntil(self.registration.showNotification(d.title || "Đồ Án LV", {{
    body: d.body || "", icon: "{icon}", badge: "{icon}", data: {{ url: d.url || "/trang-chu/" }},
  }}));
}});
self.addEventListener("notificationclick", (e) => {{
  e.notification.close();
  const url = new URL(e.notification.data.url, location.origin).href;
  e.waitUntil(clients.matchAll({{ type: "window", includeUncontrolled: true }}).then((ws) => {{
    const w = ws.find((c) => "focus" in c);
    if (!w) return clients.openWindow(url);
    return w.focus().then(() => w.navigate(url)).catch(() => clients.openWindow(url));
  }}));
}});
"""


def service_worker(request):
    resp = HttpResponse(SW.format(v=VERSION, icon=static("brand/app-192.png")), content_type="application/javascript")
    resp["Cache-Control"] = "no-cache"  # trình duyệt luôn hỏi lại → bản mới có hiệu lực ngay
    resp["Service-Worker-Allowed"] = "/"
    return resp


def offline(request):
    return render(request, "pwa/offline.html")


def install(request):
    return render(request, "pwa/install.html")


# Máy chủ đẩy thật của trình duyệt. Địa chỉ khác bị từ chối: máy chủ sẽ gửi POST tới đó (chặn gọi vào mạng nội bộ).
PUSH_HOSTS = ("fcm.googleapis.com", "push.services.mozilla.com", "web.push.apple.com", "notify.windows.com")


def _push_endpoint(url):
    parts = urlsplit(url or "")
    host = parts.hostname or ""
    ok = parts.scheme == "https" and any(host == h or host.endswith("." + h) for h in PUSH_HOSTS)
    return url if ok and len(url) <= 800 else None


@login_required
@require_POST
def push_subscribe(request):
    """Trình duyệt gửi PushSubscription.toJSON() sau khi người dùng bấm Bật thông báo."""
    try:
        data = json.loads(request.body)
        endpoint, keys = _push_endpoint(data["endpoint"]), data["keys"]
        p256dh, auth = str(keys["p256dh"])[:200], str(keys["auth"])[:60]
    except (ValueError, KeyError, TypeError):
        endpoint = None
    if not endpoint or not push.ENABLED:
        return JsonResponse({"ok": False}, status=400)
    PushSubscription.objects.update_or_create(
        endpoint=endpoint,
        defaults={
            "user": request.user,
            "p256dh": p256dh,
            "auth": auth,
            "user_agent": request.headers.get("User-Agent", "")[:200],
        },
    )
    return JsonResponse({"ok": True})


@login_required
@require_POST
def push_unsubscribe(request):
    try:
        endpoint = json.loads(request.body)["endpoint"]
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"ok": False}, status=400)
    PushSubscription.objects.filter(user=request.user, endpoint=endpoint).delete()
    return JsonResponse({"ok": True})


@login_required
@require_POST
def push_test(request):
    sent = push.send(push.subscriptions(request.user), "Đồ Án LV", "Thông báo thử: thiết bị này đã nhận được.")
    return JsonResponse({"sent": sent})
