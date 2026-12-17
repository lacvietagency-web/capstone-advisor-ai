"""Sinh docs/CSDL.md (sơ đồ ERD + bảng trường) từ models thật, để tài liệu không lệch mã nguồn.

Chạy từ gốc repo: python docs/tao_csdl.py > docs/CSDL.md
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.apps import apps  # noqa: E402

APPS = ["accounts", "catalog", "recommend", "allocate", "thesis", "reports", "assistant"]


def ten(m):
    return m.__name__


def kieu(f):
    if f.is_relation:
        return {"ForeignKey": "FK", "OneToOneField": "1-1", "ManyToManyField": "N-N"}.get(f.get_internal_type(), "FK")
    return f.get_internal_type().replace("Field", "")


ds = [m for a in APPS for m in apps.get_app_config(a).get_models()]
co = set(ds)

print("# Thiết kế cơ sở dữ liệu\n")
print("Sinh tự động từ `models.py` bằng `python docs/tao_csdl.py > docs/CSDL.md`. ")
print(f"{len(ds)} bảng nghiệp vụ trong {len(APPS)} ứng dụng (tài khoản dùng `accounts.User`).\n")
print("## Sơ đồ quan hệ\n\n```mermaid\nerDiagram")
for m in ds:
    for f in m._meta.get_fields():
        if not f.is_relation or f.auto_created or not f.concrete and not f.many_to_many:
            continue
        dich = f.related_model
        if dich is None or (dich not in co and dich.__name__ != "User"):
            continue
        quan_he = {"1-1": "||--||", "N-N": "}o--o{"}.get(kieu(f), "}o--||")
        print(f'    {ten(m)} {quan_he} {ten(dich)} : "{f.name}"')
print("```\n")
for a in APPS:
    cfg = apps.get_app_config(a)
    print(f"## {a} — {cfg.verbose_name}\n")
    for m in cfg.get_models():
        print(f"### {ten(m)} ({m._meta.verbose_name}) — bảng `{m._meta.db_table}`\n")
        print("| Trường | Kiểu | Bắt buộc | Ghi chú |\n|---|---|---|---|")
        for f in m._meta.get_fields():
            if f.auto_created and not f.concrete:
                continue  # quan hệ ngược, đã có ở bảng kia
            ghi = []
            if f.is_relation and f.related_model:
                ghi.append(f"→ {ten(f.related_model)}")
            if getattr(f, "unique", False) and not f.primary_key:
                ghi.append("duy nhất")
            if getattr(f, "choices", None):
                ghi.append(", ".join(str(v) for v, _ in f.choices))
            if f.primary_key:
                ghi.append("khoá chính")
            bat_buoc = "" if (getattr(f, "null", False) or getattr(f, "blank", False) or f.many_to_many) else "có"
            nhan = str(getattr(f, "verbose_name", f.name))
            nhan = "" if nhan == f.name.replace("_", " ") else nhan
            print(f"| `{f.name}` {nhan} | {kieu(f)} | {bat_buoc} | {'; '.join(ghi)} |")
        for r in m._meta.constraints:
            print(f"\nRàng buộc `{r.name}`: {type(r).__name__} {getattr(r, 'fields', '') or ''}")
        print()
