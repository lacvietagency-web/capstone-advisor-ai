# Cài đặt Đồ Án LV từ đầu

Các bước dưới đây đã diễn tập ngày 17/12/2026 trên thư mục và môi trường Python mới hoàn toàn (Ubuntu 24.04, Python 3.12): cài xong khoảng 1 phút khi đã có sẵn gói torch, 416/416 test đạt, trang chủ trả 200.

## 1. Yêu cầu

- Python 3.12, git.
- Khoảng 3 GB đĩa (torch bản CPU, mô hình ngôn ngữ ~470 MB tải về lần đầu dùng gợi ý M4).
- Không cần cài cơ sở dữ liệu: mặc định dùng SQLite. MySQL là tuỳ chọn (mục 5).

## 2. Cài

```bash
git clone https://github.com/lacvietagency-web/capstone-advisor-ai.git
cd capstone-advisor-ai
python3 -m venv .venv
. .venv/bin/activate                      # Windows: .venv\Scripts\activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # bản CPU, nhẹ hơn nhiều bản GPU
pip install -r requirements.txt
cp .env.example .env                      # sửa nếu cần, mặc định chạy được ngay
```

## 3. Tạo dữ liệu và chạy thử

```bash
python manage.py migrate
python manage.py seed_demo                # 100 SV, 15 GV, 50 đề tài mô phỏng; tài khoản demo hiện ở trang đăng nhập
python manage.py check
python manage.py runserver
```

Mở http://127.0.0.1:8000/ và đăng nhập bằng một tài khoản trong khung "Tài khoản demo".

## 4. Kiểm thử

```bash
python manage.py test --parallel 4        # 416 ca, khoảng 1,5 phút
ruff check . && ruff format --check .
```

Khi chạy song song mà một test hỏng, Django có thể chỉ báo `cannot pickle 'traceback' object` và che mất lỗi thật. Cài thêm `pip install tblib` để thấy lỗi thật, hoặc chạy lại không có `--parallel`.

Kiểm thử nhanh không cần mô hình ngôn ngữ: `RECOMMEND_SEMANTIC=0 python manage.py test`.

## 5. Dùng MySQL (tuỳ chọn)

```bash
sudo apt install libmysqlclient-dev pkg-config     # thư viện để dựng mysqlclient
pip install mysqlclient
```

Trong `.env`: `DB_ENGINE=mysql` và `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`. Rồi `python manage.py migrate`.

## 6. Bước tiếp theo

- Chạy thật, sao lưu, lịch chạy định kỳ: `docs/VAN-HANH.md`.
- Dùng hệ thống theo từng vai: `docs/HUONG-DAN-SU-DUNG.md`.
- Cấu trúc dữ liệu: `docs/CSDL.md`. Kiến trúc và thuật toán: `docs/giai-thich/`.
