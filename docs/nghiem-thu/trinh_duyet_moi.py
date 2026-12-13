"""Nghiệm thu 13/12 — các trang mới (đề xuất, tiến độ, nộp bài, kiểm trùng, hội đồng, quản trị) trên nhiều trình duyệt
và 3 cỡ màn hình (điện thoại 390, máy tính bảng 768, máy tính 1440).

  python docs/nghiem-thu/trinh_duyet_moi.py <địa chỉ bản sao> <thư mục kết quả> [chromium,firefox]

Chạy vào BẢN SAO CSDL (không chạy vào máy thật). Mỗi trang: mở được (HTTP 200), không lỗi JavaScript, không tràn
ngang cả trang (bảng rộng được phép cuộn trong khung riêng). Ghi <out>/ket-qua.json (mã T34) + ảnh chụp.
"""

import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/")
OUT = Path(sys.argv[2]).resolve()
BROWSERS = (sys.argv[3] if len(sys.argv) > 3 else "chromium,firefox,webkit").split(",")
OUT.mkdir(parents=True, exist_ok=True)
SIZES = {"dien-thoai": (390, 844), "may-tinh-bang": (768, 1024), "may-tinh": (1440, 900)}
PAGES = {
    None: ["/quen-mat-khau/", "/cai-app/", "/offline/"],
    "sv002": ["/de-xuat-de-tai/", "/tien-do/", "/nop-bai/", "/tai-lieu/", "/dang-ky-gvhd/", "/doi-mat-khau/"],
    "gv001": ["/huong-dan/", "/hoi-dong-cua-toi/", "/gv/sv-xin-huong-dan/"],
    "khoa01": ["/khoa/bai-nop/", "/khoa/tien-do/", "/khoa/hoi-dong/", "/khoa/dot/7/", "/khoa/nguoi-dung/",
               "/khoa/phan-quyen/", "/khoa/phan-quyen/menu/", "/khoa/sao-luu/", "/khoa/danh-muc/", "/khoa/thong-ke/", "/tai-lieu/them/"],
}
# Trang phụ thuộc dữ liệu của bản sao (VD bài nộp có AI chấm): TRANG_THEM="gv014:/bai-nop/1/,khoa01:/bai-nop/1/"
for item in filter(None, os.environ.get("TRANG_THEM", "").split(",")):
    who, path = item.split(":", 1)
    PAGES.setdefault(who, []).append(path)
results = []


def login(page, user):
    page.context.clear_cookies()
    if user is None:
        return
    page.goto(BASE + "/dang-nhap/")
    page.fill("#id_username", user)
    page.fill("#id_password", "123456")
    page.click("button.pg-01-submit-btn")
    page.wait_for_load_state("networkidle")


with sync_playwright() as p:
    for bname in BROWSERS:
        browser = getattr(p, bname).launch()
        for size, (w, h) in SIZES.items():
            page = browser.new_page(viewport={"width": w, "height": h})
            errs = []
            page.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
            for user, urls in PAGES.items():
                login(page, user)
                for url in urls:
                    errs.clear()
                    resp = page.goto(BASE + url)
                    page.wait_for_load_state("networkidle")
                    over = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                    ok = resp.status == 200 and not errs and over <= 1
                    detail = f"{url} {size} HTTP {resp.status}" + (f", tràn ngang {over}px" if over > 1 else "") + (
                        f", lỗi JS: {errs[0][:80]}" if errs else ""
                    )
                    shot = None
                    if not ok or url in ("/nop-bai/", "/khoa/hoi-dong/", "/khoa/tien-do/"):
                        shot = f"{bname}-{size}-{url.strip('/').replace('/', '_') or 'goc'}.png"
                        page.screenshot(path=str(OUT / shot), full_page=True)
                    results.append({"ma": "T34", "trinh_duyet": bname, "ket_qua": "ĐẠT" if ok else "KHÔNG ĐẠT",
                                    "chi_tiet": detail, "anh": shot})
            page.close()
        browser.close()

(OUT / "ket-qua.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
bad = [r for r in results if r["ket_qua"] != "ĐẠT"]
print(f"{len(results)} lượt trang, {len(bad)} không đạt")
for r in bad:
    print(" ", r["trinh_duyet"], r["chi_tiet"])
