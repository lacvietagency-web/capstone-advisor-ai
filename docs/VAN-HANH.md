# Vận hành Đồ Án LV

Tài liệu cho người quản trị máy chủ: cấu hình, chạy thật, lệnh quản trị, lịch chạy định kỳ, sao lưu và khôi phục, cập nhật phiên bản, xử lý sự cố. Cài đặt lần đầu xem `docs/CAI-DAT.md`.

## 1. Biến môi trường

Đặt trong tệp `.env` ở gốc dự án (mẫu: `.env.example`) hoặc biến môi trường của tiến trình.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `DJANGO_DEBUG` | `1` | Chạy thật phải đặt `0`. |
| `DJANGO_SECRET_KEY` | tự tạo | Không đặt thì hệ thống tự tạo một lần và lưu ở `.secret_key`. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Tên miền được phục vụ, cách nhau dấu phẩy. |
| `DJANGO_CSRF_ORIGINS` | trống | Địa chỉ đầy đủ khi chạy sau cổng riêng, ví dụ `https://ten-mien:8443`. |
| `DJANGO_HTTPS` | tắt | `1` khi chạy sau HTTPS: chuyển hướng SSL, cookie chỉ qua HTTPS, HSTS. |
| `DJANGO_DEMO_LOGIN`, `DJANGO_DEMO_PASSWORD` | `1`, `123456` | Khung tài khoản demo ở trang đăng nhập. Triển khai thật cho trường thì đặt `DJANGO_DEMO_LOGIN=0`. |
| `SQLITE_PATH`, `SQLITE_TIMEOUT` | `db.sqlite3`, `20` | Đường dẫn CSDL SQLite và số giây chờ khoá ghi. |
| `DB_ENGINE=mysql`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | SQLite | Dùng MySQL thay SQLite (cài thêm `mysqlclient`). |
| `MEDIA_ROOT` | `media/` | Thư mục tệp tải lên (bài nộp, tài liệu). |
| `BACKUP_DIR` | `sao-luu/` | Thư mục bản sao lưu. Không đặt trong `MEDIA_ROOT`. |
| `SERVE_STATIC` | tắt | `1` để Django tự phục vụ `/static/` khi chạy gunicorn không có máy chủ web phía trước. |
| `ASSETS_FROM_CDN` | `1` | Lấy Bootstrap, Chart.js từ CDN, lỗi thì dùng bản trong dự án. |
| `VECTOR_CACHE_DIR` | trong dự án | Nơi lưu vector câu dùng chung giữa các tiến trình. |
| `RECOMMEND_SEMANTIC`, `RECOMMEND_LLM` | `1`, `1` | Bật M4 (ngữ nghĩa) và M5 (LLM chấm) trong gợi ý. |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL`, `GROQ_API_KEY`, `GEMINI_API_KEY` | `groq` | Mô hình chấm M5. |
| `CHAT_PROVIDER`, `CHAT_MODELS`, `CHAT_API_KEY`, `CHAT_TIMEOUT` | | Trợ lý ảo (chatbot RAG). |
| `THESIS_CHECK_BACKGROUND`, `THESIS_AI_REVIEW`, `PLAGIARISM_WARN` | `1`, `1`, `30` | Kiểm trùng chạy nền, AI chấm sơ bộ, ngưỡng cảnh báo trùng (%). |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `NOTIFY_EMAIL_TO`, `SITE_URL` | Gmail SMTP | Thư thông báo, đặt lại mật khẩu. `SITE_URL` là địa chỉ ghi trong thư. |
| `VAPID_KEY_FILE` | | Khoá riêng VAPID cho thông báo đẩy. |

Kiểm tra cấu hình chạy thật: `DJANGO_DEBUG=0 DJANGO_HTTPS=1 python manage.py check --deploy` phải ra "no issues" (đã kiểm ngày 17/12/2026).

## 2. Chạy thật bằng gunicorn

```bash
python manage.py migrate --noinput
DJANGO_DEBUG=0 DJANGO_HTTPS=1 DJANGO_ALLOWED_HOSTS=ten-mien SERVE_STATIC=1 \
  gunicorn config.wsgi:application -b 127.0.0.1:8100 -w 12 -k gthread --threads 2
```

Cấu hình 12 tiến trình × 2 luồng đã đo 10.085 lượt truy cập trong 10 phút, 0 lỗi, với SQLite chế độ WAL. Đặt một máy chủ HTTPS (Nginx, Caddy, Cloudflare Tunnel, Tailscale Funnel) phía trước cổng 8100.

## 3. Lệnh quản trị

Chạy bằng `python manage.py <lệnh>`.

| Lệnh | Dùng khi | Tham số |
|---|---|---|
| `sao_luu` | Sao lưu CSDL (và tệp tải lên). | `--tep` thêm tệp tải lên; `--giu N` giữ N bản mới nhất mỗi loại (mặc định 14). |
| `khoi_phuc` | Khôi phục CSDL SQLite từ bản sao lưu. | `<tệp .sqlite3.gz> --dong-y` |
| `nhac_tien_do` | Nhắc SV sắp tới hạn hoặc quá hạn mốc tiến độ, chạy cảnh báo sớm, chạy lại kiểm trùng hoặc AI chấm sơ bộ bị kẹt quá 15 phút. Mỗi lời nhắc gửi một lần. | `--ngay N` nhắc trước N ngày (mặc định 3). |
| `recommend_all` | Tính lại Top 5 gợi ý cho mọi sinh viên (sau khi đổi trọng số hay nạp nhiều đề tài). | |
| `allocate_period` | Chạy phân công từ dòng lệnh. | `--algorithm ILP` hoặc `GREEDY`; `--period <mã đợt>`. |
| `ahp_weights` | Tính trọng số AHP và tỉ số nhất quán CR từ ma trận so sánh cặp. | `--matrix <tệp JSON>`; `--name`; `--active` đặt làm bộ đang dùng. |
| `cham_m5_claude` | Xuất đề bài và nạp điểm M5 chấm sẵn vào bộ nhớ đệm. | `<việc> <tệp>` |
| `import_excel` | Nhập SV, GV, đề tài, kỹ năng từ Excel. | `<tệp .xlsx>` |
| `nap_kho_van_ban` | Nạp toàn văn đồ án khoá trước để kiểm trùng bài nộp. | `<thư mục>` |
| `them_de_tai_khoa_truoc` | Thêm đề tài khoá trước, không tạo trùng. | `--tu-file <JSONL>` |
| `tong_hop_sus` | Điểm SUS trung bình theo vai. | `--out <CSV>` ghi từng phiếu ẩn danh. |
| `xuat_nhan_that` | Xuất số sao SV chấm cho Top 5, tính Precision@5, NDCG@5. | `--out <CSV>` |
| `seed_demo` | Tạo dữ liệu mô phỏng. Xoá dữ liệu nghiệp vụ cũ, chỉ dùng cho máy thử. | `--students --lecturers --topics --seed` |

## 4. Lịch chạy định kỳ

Ví dụ crontab (giờ máy chủ):

```cron
0 2 * * *  cd /duong-dan/du-an && .venv/bin/python manage.py sao_luu >> sao-luu.log 2>&1
0 3 * * 0  cd /duong-dan/du-an && .venv/bin/python manage.py sao_luu --tep >> sao-luu.log 2>&1
0 7 * * *  cd /duong-dan/du-an && .venv/bin/python manage.py nhac_tien_do >> nhac-tien-do.log 2>&1
```

Nhớ đặt cùng biến môi trường như tiến trình web (ít nhất `SQLITE_PATH`, `MEDIA_ROOT`, `BACKUP_DIR`, cấu hình email).

## 5. Sao lưu và khôi phục

- Bản sao lưu CSDL là tệp `csdl-<ngày>-<giờ>.sqlite3.gz` trong `BACKUP_DIR`, tạo bằng API sao lưu của SQLite nên an toàn khi web đang chạy (chế độ WAL). Quản trị hệ thống xem danh sách ở `/he-thong/sao-luu/`.
- Khôi phục:
  1. Tắt tiến trình web.
  2. `python manage.py khoi_phuc sao-luu/csdl-20261217-020002.sqlite3.gz --dong-y`. CSDL hiện tại được giữ lại thành `db.sqlite3.truoc-khoi-phuc-<thời điểm>`.
  3. `python manage.py migrate` nếu bản sao lưu cũ hơn mã nguồn, rồi bật lại web.
- Diễn tập ngày 17/12/2026: khôi phục bản sao lưu 02:00 cùng ngày vào một CSDL riêng, 49/49 bảng khớp số dòng với bản gốc, `integrity_check` đạt, không thiếu migration.
- Tệp tải lên (`--tep`) là tệp `.tar.gz`, giải nén vào `MEDIA_ROOT` khi cần.

## 6. Cập nhật phiên bản

```bash
python manage.py sao_luu
git pull
pip install -r requirements.txt
python manage.py migrate --noinput
python manage.py check --deploy
# khởi động lại gunicorn
```

Sau khi cập nhật, mở trang đăng nhập và một trang của từng vai để kiểm tra.

## 7. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân và cách xử lý |
|---|---|
| Lỗi `database is locked` | Nhiều tiến trình ghi cùng lúc. Hệ thống đã chờ khoá `SQLITE_TIMEOUT` giây với giao dịch IMMEDIATE và chế độ WAL. Còn gặp thì tăng `SQLITE_TIMEOUT`, giảm số tiến trình, hoặc chuyển MySQL. |
| Trợ lý ảo chỉ trả về các đoạn tài liệu, không viết câu trả lời | Thiếu `CHAT_API_KEY` hoặc nhà cung cấp mô hình lỗi. Trợ lý vẫn trả các đoạn tìm được để không ngừng hoạt động. |
| Gợi ý thiếu điểm M5 | `RECOMMEND_LLM=0` hoặc chưa có khoá mô hình. Chấm sẵn bằng `cham_m5_claude` rồi `recommend_all`. |
| Thông báo đẩy không đến | Thiếu `VAPID_KEY_FILE`, trang không chạy HTTPS, hoặc người dùng chưa bật trong Cài đặt. Trên iPhone phải cài ứng dụng ra màn hình chính. |
| Không gửi được thư | Kiểm tra `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (Gmail cần mật khẩu ứng dụng). |
| Trang mất CSS khi chạy gunicorn | Đặt `SERVE_STATIC=1` hoặc cho máy chủ web phía trước phục vụ `/static/`. |
| Kiểm trùng bài nộp không chạy sau khi máy khởi động lại | Kiểm trùng chạy luồng nền trong tiến trình web, việc đang dở bị mất. Nộp lại phiên bản hoặc đặt `THESIS_CHECK_BACKGROUND=0` để chạy ngay khi nộp. |

## 8. Phương án dự phòng khi trình bày

| Tình huống | Làm gì |
|---|---|
| Link công khai không vào được | Chạy bản trên máy cá nhân đã cài sẵn theo `docs/CAI-DAT.md`, dùng bản sao CSDL lấy trước buổi trình bày: `python manage.py sao_luu` trên máy chủ, chép tệp `.sqlite3.gz` về, rồi `python manage.py khoi_phuc <tệp> --dong-y` và `python manage.py runserver`. |
| Không có Internet | Đặt `ASSETS_FROM_CDN=0` (giao diện dùng thư viện lưu sẵn trong dự án). Gợi ý M4 cần mô hình ngôn ngữ đã tải về máy từ trước (chạy `python manage.py recommend_all` một lần khi còn mạng). M5 dùng điểm đã chấm sẵn trong CSDL. Trợ lý ảo tự chuyển chế độ dự phòng, trả các đoạn tài liệu tìm được. |
| Dịch vụ AI hết lượt hoặc lỗi | Như trên: gợi ý vẫn chạy bằng M1, M3, M4 và điểm M5 đã lưu; trợ lý ảo trả đoạn tìm được; AI chấm sơ bộ chỉ là tham khảo, không ảnh hưởng điểm chính thức. |
| Mọi cách đều hỏng | Trình chiếu video demo và ảnh chụp các màn hình chính đã chuẩn bị sẵn. |

Trước buổi trình bày một ngày: lấy bản sao lưu mới nhất về máy cá nhân, chạy thử bản trên máy cá nhân một lần, đăng nhập thử đủ 4 vai.
