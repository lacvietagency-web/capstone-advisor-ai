"""Ứng dụng trên điện thoại dạng PWA: iPhone (Safari → Chia sẻ → Thêm vào MH chính) và Android (Chrome → Cài đặt
ứng dụng). Không qua App Store / CH Play: dùng chính giao diện web, mở toàn màn hình như app."""

import json

from django.http import HttpResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.cache import cache_control

VERSION = "20261213"  # đổi khi sửa sw.js hoặc trang ngoại tuyến → máy người dùng tự cập nhật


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
    }})));
  }}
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
