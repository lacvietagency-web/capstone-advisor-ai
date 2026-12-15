"""Sao lưu tự động (lệnh `sao_luu`, cron mỗi đêm) + khôi phục (lệnh `khoi_phuc`).

CSDL: SQLite dùng backup API (chép an toàn khi web đang chạy) rồi PRAGMA integrity_check bản chép trước khi nén;
CSDL khác (MySQL) dùng dumpdata JSON. Tệp tải lên (bài nộp, tiến độ, tài liệu, ảnh): nén tar, trừ kho văn bản khoá
trước (nạp lại được bằng nap_kho_van_ban). Giữ GIU bản mới nhất mỗi loại, bản cũ hơn tự xoá.
"""

import gzip
import io
import shutil
import sqlite3
import tarfile
import tempfile
import time
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.utils import timezone

GIU = 14
SKIP_MEDIA = {"kho-van-ban"}


def backup_dir():
    d = Path(settings.BACKUP_DIR)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _stamp():
    return timezone.localtime().strftime("%Y%m%d-%H%M%S")


def backup_db():
    """→ đường dẫn tệp .sqlite3.gz (hoặc .json.gz). Bản chép hỏng thì báo lỗi, không ghi tệp."""
    out = backup_dir()
    if connection.vendor == "sqlite":
        target = out / f"csdl-{_stamp()}.sqlite3.gz"
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "csdl.sqlite3"
            connection.ensure_connection()  # chép qua chính kết nối Django: đúng CSDL đang dùng (kể cả CSDL test)
            dst = sqlite3.connect(copy)
            deadline = time.monotonic() + 120  # CSDL bị khoá lâu (giao dịch treo) → báo lỗi, không chờ mãi

            def progress(status, remaining, total):
                if time.monotonic() > deadline:
                    raise TimeoutError("CSDL đang bị khoá, thử sao lưu lại sau")

            with dst:
                connection.connection.backup(dst, pages=256, progress=progress)
            ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
            dst.close()
            if ok != "ok":
                raise RuntimeError(f"Bản chép CSDL không toàn vẹn: {ok}")
            with open(copy, "rb") as f, gzip.open(target, "wb", compresslevel=6) as g:
                shutil.copyfileobj(f, g)
        return target
    target = out / f"csdl-{_stamp()}.json.gz"
    buf = io.StringIO()
    call_command("dumpdata", natural_foreign=True, exclude=["contenttypes", "sessions"], stdout=buf)
    with gzip.open(target, "wt", encoding="utf-8") as g:
        g.write(buf.getvalue())
    return target


def backup_media():
    root = Path(settings.MEDIA_ROOT)
    target = backup_dir() / f"tep-{_stamp()}.tar.gz"
    with tarfile.open(target, "w:gz") as tar:
        if root.exists():
            for p in sorted(root.iterdir()):
                if p.name not in SKIP_MEDIA:
                    tar.add(p, arcname=p.name)
    return target


def prune(keep=GIU):
    """Mỗi loại (csdl-, tep-) giữ `keep` bản mới nhất. Trả số tệp đã xoá."""
    removed = 0
    for prefix in ("csdl-", "tep-"):
        files = sorted(backup_dir().glob(prefix + "*"), key=lambda p: p.name, reverse=True)
        for p in files[keep:]:
            p.unlink()
            removed += 1
    return removed


def list_backups():
    return [
        {
            "name": p.name,
            "size": p.stat().st_size,
            "at": timezone.datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.get_current_timezone()),
        }
        for p in sorted(backup_dir().glob("*-*.*gz"), key=lambda p: p.stat().st_mtime, reverse=True)
    ]


def restore_db(path, db=None):
    """Ghi đè CSDL SQLite bằng bản sao lưu (đã kiểm toàn vẹn). Bản hiện tại được giữ lại cạnh đó.
    Gọi khi máy chủ web ĐÃ TẮT. → đường dẫn bản giữ lại."""
    path = Path(path)
    db = Path(db or settings.DATABASES["default"]["NAME"])
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "khoi-phuc.sqlite3"
        with gzip.open(path, "rb") as g, open(copy, "wb") as f:
            shutil.copyfileobj(g, f)
        con = sqlite3.connect(copy)
        ok = con.execute("PRAGMA integrity_check").fetchone()[0]
        con.close()
        if ok != "ok":
            raise RuntimeError(f"Bản sao lưu không toàn vẹn: {ok}")
        connection.close()
        keep = db.with_name(f"{db.name}.truoc-khoi-phuc-{_stamp()}")
        src, dst = sqlite3.connect(db), sqlite3.connect(keep)
        src.backup(dst)  # chế độ WAL: phần mới có thể còn ở tệp -wal, cp riêng tệp chính sẽ thiếu
        dst.close()
        src.close()
        for ext in ("-wal", "-shm"):  # -wal cũ còn sót sẽ bị SQLite áp vào bản vừa khôi phục → hỏng dữ liệu
            Path(f"{db}{ext}").unlink(missing_ok=True)
        shutil.copy2(copy, db)
    return keep
