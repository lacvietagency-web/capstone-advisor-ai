# Kịch bản kiểm thử toàn hệ thống — Capstone Advisor AI

Phạm vi: toàn bộ giao diện (frontend) và nghiệp vụ, dữ liệu, phân quyền (backend) của ba vai trò Sinh viên, Giảng viên, Khoa.
Mỗi ca ghi **Mã · Vai · Thao tác · Kết quả mong đợi**. Ca nào sai so với "Kết quả mong đợi" là lỗi; ghi lại kèm bước tái hiện,
đường dẫn, tài khoản và ảnh chụp (nếu là lỗi giao diện).

## 0. Môi trường

| Mục | Giá trị |
|---|---|
| Dữ liệu | `python manage.py seed_demo` — 100 SV (`sv001`…`sv100`), 15 GV (`gv001`…`gv015`), `khoa01`; mật khẩu `123456`; 50 đề tài; 1 đợt đang mở |
| Trạng thái đợt | Kiểm hai bộ dữ liệu: đợt **đang mở** (mặc định sau seed) và đợt **đã công bố** (Khoa: chạy ILP → Chốt & công bố) |
| Trình duyệt | Chrome mới nhất; bề rộng 1440, 768, 390 px; chế độ Sáng và Tối |
| Tắt AI nặng khi chạy máy yếu | `RECOMMEND_SEMANTIC=0 RECOMMEND_LLM=0` (M4/M5 hiện "Chưa đánh giá" là đúng) |
| Kiểm tự động có sẵn | `python manage.py test` (156 ca) · `ruff check .` |

Quy ước chung (áp dụng cho MỌI trang, vi phạm ở đâu ghi lỗi ở đó):
- **G1** Không lỗi 500, không lỗi JavaScript trên console, không gọi mạng lỗi (404 tài nguyên tĩnh).
- **G2** Không tràn ngang ở 390/768/1440 px; chữ không chồng, không bị cắt, không dính sát viền khối.
- **G3** Tiếng Việt đủ dấu; không chữ nhỏ hơn 12 px; chế độ Tối đọc rõ (không chữ tối trên nền tối).
- **G4** Mọi biểu mẫu POST có CSRF; bấm nút gửi hai lần nhanh không tạo bản ghi trùng.
- **G5** Mọi nút/liên kết hiển thị đều có chức năng thật (không `href="#"`, không nút "chết").
- **G6** Số liệu trên giao diện khớp CSDL (đếm, điểm, trạng thái).

## 1. Tài khoản và phân quyền

| Mã | Vai | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| A01 | Khách | Mở `/trang-chu/`, `/ho-so/`, `/khoa/phan-cong/` khi chưa đăng nhập | Chuyển về `/dang-nhap/?next=…`; đăng nhập xong quay lại đúng trang |
| A02 | Khách | Đăng nhập sai mật khẩu; sai tên đăng nhập; để trống | Báo "Thông tin đăng nhập không chính xác…", không lộ tài khoản có tồn tại hay không; tên đăng nhập vẫn giữ trong ô |
| A03 | Khách | Bấm "Sử dụng" ở 3 tài khoản demo | Điền đúng `sv001`/`gv001`/`khoa01` vào ô tên, con trỏ sang ô mật khẩu; KHÔNG tự đăng nhập |
| A04 | Khách | Nút mắt ở ô mật khẩu | Hiện/ẩn mật khẩu, giữ nguyên giá trị, dùng được bằng bàn phím |
| A05 | SV/GV/Khoa | Đăng nhập đúng | Về trang chủ đúng vai (SV: hành trình + gợi ý; GV: tổng quan đề tài; Khoa: bảng điều khiển) |
| A06 | Mọi vai | Đổi mật khẩu: sai mật khẩu cũ; mật khẩu mới yếu (toàn số, < 8 ký tự, giống tên); hai ô không khớp; hợp lệ | 3 trường hợp đầu báo lỗi đúng ô; hợp lệ → trang "đã đổi", vẫn đăng nhập, mật khẩu cũ hết dùng được |
| A07 | Mọi vai | Đăng xuất | Hết phiên; bấm "Quay lại" trình duyệt không xem được trang cần đăng nhập |
| A08 | SV | Mở trực tiếp URL của GV/Khoa: `/de-tai/`, `/de-tai/them/`, `/de-tai/<id>/dang-ky/`, `/khoa/phan-cong/`, `/khoa/nhap-excel/`, `/khoa/thong-ke/`, `/ho-so-giang-vien/` | 403 hoặc chuyển hướng, không lộ dữ liệu |
| A09 | GV | Mở URL của SV và Khoa: `/ho-so/`, `/nguyen-vong/`, `/ket-qua/`, `/khoa/*` | 403/chuyển hướng |
| A10 | GV | Sửa/xem đăng ký đề tài của GV KHÁC: `/de-tai/<id của GV khác>/sua/`, `/de-tai/<id>/dang-ky/`; POST duyệt nguyện vọng của đề tài GV khác | 403/404; CSDL không đổi |
| A11 | Khoa | Mở trang SV/GV (`/ho-so/`, `/nguyen-vong/`, `/de-tai/`) | Báo thiếu hồ sơ hoặc 403 rõ ràng, không lỗi 500 |
| A12 | Mọi vai | URL không tồn tại `/abc/`, đề tài không tồn tại `/danh-sach-de-tai/999999/` | Trang 404 tiếng Việt, có nút về trang chủ |
| A13 | SV | Xem chi tiết đề tài đang ở trạng thái nháp; đề tài đã đóng | Nháp → 404. Đã đóng → xem được (SV cần mở lại đề tài được phân sau khi đợt đóng), không có nút đăng ký |
| A14 | Mọi vai | Menu tài khoản → Giao diện Sáng / Tối / Theo hệ thống → tải lại trang | Giữ lựa chọn; mọi trang đổi theo |

## 2. Sinh viên

| Mã | Thao tác | Kết quả mong đợi |
|---|---|---|
| S01 | Trang chủ | Hành trình 4 bước đúng trạng thái theo dữ liệu (hồ sơ / gợi ý / nguyện vọng / kết quả); thẻ đợt có "còn N ngày" khi đang mở; đề tài #1 có điểm + M1–M5 + lý do; #2–#5 dạng hàng gọn |
| S02 | Trang chủ của SV chưa có kỹ năng (xoá hết kỹ năng ở Hồ sơ) | Hiện khối "hồ sơ chưa hoàn tất" chỉ rõ mục còn thiếu, không có gợi ý rỗng/điểm 0 |
| S03 | Hồ sơ: sửa Email, Số điện thoại → Lưu hồ sơ | Lưu đúng; Họ tên, MSSV, Ngành, GPA chỉ đọc (sửa bằng công cụ trình duyệt rồi gửi cũng không đổi CSDL) |
| S04 | Hồ sơ: email sai định dạng; SĐT `12ab`, `0912 345 678`, `+84912345678` | Hai trường hợp đầu báo lỗi đúng ô; SĐT có dấu cách được chấp nhận và lưu dạng liền `0912345678` |
| S05 | Hồ sơ: thêm kỹ năng mới, đổi mức 1–5, xoá kỹ năng, chọn trùng một kỹ năng hai lần | Thêm/sửa/xoá đúng; trùng kỹ năng bị chặn kèm thông báo |
| S06 | Hồ sơ: tick 4 lĩnh vực quan tâm | Bị chặn "Chọn tối đa 3 lĩnh vực", không lưu gì |
| S07 | Hồ sơ: bỏ tick một lĩnh vực cũ, tick một lĩnh vực mới (≤ 3) | Lĩnh vực cũ giữ mức cũ, lĩnh vực mới mức 3; gợi ý được tính lại (điểm M3 đổi theo) |
| S08 | Hồ sơ: giới thiệu 500 ký tự; 501 ký tự (gửi thẳng); chèn `<script>alert(1)</script>` | 500 lưu được, bộ đếm đúng; 501 bị chặn ở cả giao diện và máy chủ; chuỗi script hiển thị dạng chữ (không chạy) |
| S09 | Danh sách đề tài: tab "Đủ điều kiện" / "Chưa đủ điều kiện" | Số đếm trên tab = số dòng; đề tài chưa đủ ghi rõ "cần …, bạn có …" / "bạn chưa có điểm"; nút Đăng ký bị khoá với đề tài chưa đủ |
| S10 | Danh sách: lọc lĩnh vực, giảng viên, độ khó, từ khoá; sắp xếp theo điểm/tên/độ khó/sức chứa/NV1; sang trang 2 | Kết quả đúng; bộ lọc giữ khi chuyển trang; không tìm thấy → minh hoạ "không tìm thấy" + nút Xoá bộ lọc |
| S11 | Từ khoá có dấu, có ký tự đặc biệt `%`, `'`, `"` | Không lỗi 500; tìm có dấu đúng |
| S12 | Chi tiết đề tài | Mã đề tài, GVHD + bộ môn, lĩnh vực, độ khó, chỉ tiêu "x/y — còn z chỗ", thẻ công nghệ, mô tả + mục tiêu, bảng kỹ năng (mức, trọng số dạng 0,xx, bắt buộc), điều kiện tiên quyết, điểm + M1–M5 có trọng số AHP, lý do đánh số, Kiểm tra điều kiện 4 mục |
| S13 | Chi tiết đề tài chưa đủ điều kiện | Không có nút "Đăng ký nguyện vọng"; khối Kiểm tra điều kiện có mục "fail" giải thích lý do |
| S14 | Nguyện vọng: chọn NV1–NV3 khác nhau → Lưu nháp | Báo "Đã lưu nháp…"; GV chưa thấy SV trong danh sách đăng ký; Khoa chạy phân công không tính bản nháp |
| S15 | Nguyện vọng: Nộp nguyện vọng | Báo "Đã lưu nguyện vọng và nộp chính thức"; trang ghi "Đã nộp lúc …"; GV thấy SV |
| S16 | Nguyện vọng: chọn trùng một đề tài ở 2 NV | Bị chặn, báo lỗi; không lưu |
| S17 | Nguyện vọng: Rút về nháp để sửa (khi đợt mở) | Trạng thái về nháp, ghi nhật ký; đề tài GV đã xét giữ trạng thái + nhận xét khi nộp lại |
| S18 | Bấm "Thêm vào nguyện vọng"/"Đăng ký" khi đã đủ 3 NV | Thông báo đã đủ 3 NV, gợi ý thay một ô; không mất NV cũ |
| S19 | Nguyện vọng khi đợt đã đóng/công bố | Chỉ xem; không còn nút lưu/nộp/rút; POST thẳng bị từ chối |
| S20 | Nguyện vọng: GV đã từ chối/đồng ý kèm nhận xét | SV thấy trạng thái, lý do từ chối, "Nhận xét của giảng viên" |
| S21 | Kết quả khi đợt đang mở / chưa có đợt / đã đóng chưa công bố | Câu trạng thái đúng từng trường hợp; KHÔNG lộ kết quả nháp |
| S22 | Kết quả khi đã công bố, SV được xếp | Đề tài, GVHD, NV đạt, nguồn phân công, điểm + M1–M5, thời điểm công bố, bảng NV đã nộp (Đạt/Không đạt), nút Xem chi tiết đề tài, nút In/Tải biên bản (hộp in của trình duyệt) |
| S23 | Kết quả khi đã công bố, SV không được xếp | Thông báo chưa được phân công, hướng dẫn liên hệ Khoa (pha 2) |
| S24 | SV sửa `?period_id=` trên URL kết quả sang đợt khác/không tồn tại | Không lỗi 500; không xem được kết quả nháp |

## 3. Giảng viên

| Mã | Thao tác | Kết quả mong đợi |
|---|---|---|
| L01 | Tổng quan | 4 số liệu (đề tài, SV đăng ký, chờ duyệt, đã đồng ý) khớp CSDL (chỉ tính NV đã nộp); bảng SV chờ duyệt có tên SV, MSSV, điểm AI, NV |
| L02 | Tổng quan: tìm theo MSSV / tên SV / tên đề tài; lọc Chờ duyệt / Đồng ý / Từ chối / Tất cả | Kết quả đúng; tối đa 10 dòng; giữ giá trị ô lọc sau khi tải lại |
| L03 | Tổng quan: bấm "Phân tích" của một SV | Mở trang đăng ký của đề tài đó và TỰ MỞ ngăn kéo đúng SV |
| L04 | Đề tài của tôi | Chỉ đề tài của mình; tìm kiếm + lọc trạng thái; số SV đăng ký đúng |
| L05 | Thêm đề tài: bỏ trống tên; sức chứa 0/âm; điểm sàn GPA > 4; kỹ năng trùng; môn tiên quyết trùng | Báo lỗi đúng ô, không lưu |
| L06 | Thêm đề tài hợp lệ (mục tiêu, công nghệ, ghi chú xét duyệt, kỹ năng, môn tiên quyết) | Lưu; mã `DT-<năm>-<số>` tự sinh, không sửa được; đề tài hiện với SV |
| L07 | Sửa mô tả đề tài | Phiên bản đề tài tăng (gợi ý được tính lại); các trường khác giữ nguyên |
| L08 | Duyệt SV: lọc trạng thái, tìm MSSV | Đúng; mặc định chỉ hiện "Chờ duyệt" |
| L09 | Mở ngăn kéo Phân tích | Điểm + M1–M5 + AHP, Kiểm tra điều kiện 4 mục, giới thiệu bản thân, ô Nhận xét giảng viên; trên 390 px ngăn kéo toàn màn, không tràn |
| L10 | Đồng ý kèm nhận xét | Trạng thái Đồng ý; nhận xét lưu (≤ 1000 ký tự); SV thấy nhận xét; ghi nhật ký |
| L11 | Từ chối: lý do < 5 ký tự; lý do hợp lệ | Lý do ngắn bị chặn; hợp lệ → trạng thái Từ chối, thông báo có lý do; NV bị từ chối không vào bài toán phân công |
| L12 | Hồ sơ giảng viên: sửa học hàm, bộ môn, SĐT, giới thiệu, từ khoá, lĩnh vực, chỉ tiêu | Lưu đúng; SĐT không xuất hiện ở bất kỳ trang nào của SV; khi đợt đã đóng thì chỉ tiêu bị khoá |
| L13 | Thống kê trong hồ sơ GV | Số đề tài, số SV hướng dẫn, phân bố theo lĩnh vực khớp CSDL |

## 4. Khoa

| Mã | Thao tác | Kết quả mong đợi |
|---|---|---|
| K01 | Bảng điều khiển | 5 số liệu (SV, đề tài, đợt, SV có NV, GV) khớp CSDL; bảng đợt; 4 lối tắt đi đúng trang |
| K02 | Nhập Excel: tải tệp mẫu `mau.xlsx` | Tải được, mở bằng Excel, đúng các sheet/cột |
| K03 | Nhập Excel: tệp không phải .xlsx; .xlsx hỏng; .xlsx thiếu cột; dòng sai kiểu dữ liệu | Báo lỗi rõ theo số dòng; KHÔNG ghi gì vào CSDL |
| K04 | Nhập Excel hợp lệ: "Tải lên & kiểm tra" | Hiện số bản ghi sẽ tạo; CSDL CHƯA đổi |
| K05 | Bấm "Xác nhận nhập" | Ghi đúng số bản ghi đã báo; bấm lại lần hai không nhân đôi |
| K06 | Phân công (đợt đang mở/đã đóng): Chạy tối ưu ILP; Chạy Greedy | Bảng + số liệu (đã xếp %, NV1 %, Top 3, điểm TB, chờ pha 2) cập nhật; biểu đồ vẽ được |
| K07 | Kiểm tra ràng buộc ILP trên kết quả | Mỗi SV tối đa 1 đề tài; số SV mỗi đề tài ≤ sức chứa; số SV mỗi GV ≤ chỉ tiêu; không xếp vào NV bị từ chối |
| K08 | Bộ lọc bảng: trạng thái, NV, GV, lĩnh vực, khoảng điểm, từ khoá, sắp xếp, số dòng/trang; sang trang | Kết quả đúng; bộ lọc giữ khi phân trang |
| K09 | Xem chi tiết SV chưa xếp → Xếp tay vào đề tài còn chỗ → Lưu | Cập nhật, nguồn "Khoa xếp"; thông báo thành công |
| K10 | Chốt & công bố: nút xác nhận khi chưa gõ / gõ sai / gõ đúng "CÔNG BỐ" | Khoá đến khi gõ đúng; sau đó đợt "Đã công bố", SV xem được kết quả |
| K11 | Đợt đã công bố: thử Chạy ILP / Greedy / Xếp tay (cả bằng POST trực tiếp) | Bị từ chối "đã công bố — kết quả chính thức không được thay đổi"; kết quả chính thức không đổi; giao diện không còn các nút đó |
| K12 | Công bố lần hai; công bố khi chưa chạy phân công | Bị từ chối kèm thông báo |
| K13 | Thống kê | Các biểu đồ vẽ được, đổi màu theo Sáng/Tối, dưới mỗi biểu đồ có bảng số liệu khớp |
| K14 | Trang quản trị `/quan-tri/` | Chỉ Khoa/siêu người dùng vào được |

## 5. Thuật toán và dữ liệu (backend)

| Mã | Kiểm | Kết quả mong đợi |
|---|---|---|
| B01 | Lọc cứng | Đề tài có điểm sàn GPA > GPA SV, thiếu môn tiên quyết, thiếu kỹ năng bắt buộc → không vào Top 5, nằm ở tab "Chưa đủ" |
| B02 | M1 kỹ năng | = 100·Σ wₖ·min(mức SV/mức yêu cầu, 1)/Σ wₖ; đề tài không yêu cầu kỹ năng → 100 |
| B03 | M3 lĩnh vực | = 100·trung bình (mức quan tâm/3) trên các lĩnh vực của đề tài |
| B04 | Điểm tổng | Tổng có trọng số AHP của các thành phần đã có điểm, chia lại trọng số khi M4/M5 chưa có; trong [0, 100] |
| B05 | AHP | Ma trận 5×5 → vector trọng số tổng = 1; CR ≥ 0,1 bị từ chối; chỉ 1 bộ đang dùng |
| B06 | Lưu hồ sơ | `profile_version` tăng; gợi ý cũ bị xoá và tính lại |
| B07 | Chỗ còn lại | = sức chứa − số NV đã nộp được đồng ý; không âm |
| B08 | Mã đề tài | Duy nhất, dạng `DT-YYYY-NNN`, đề tài cũ đã được điền mã |
| B09 | Giao dịch | Lỗi giữa chừng khi phân công / nhập Excel → CSDL không bị ghi dở |
| B10 | Nhật ký | Duyệt/từ chối, nộp/rút NV, chạy phân công, công bố, sửa hồ sơ đều có dòng AuditLog đúng người, đúng thực thể |
| B11 | Hiệu năng | Mỗi trang chính trả về < 1 giây với dữ liệu demo (không tính lần đầu tải mô hình M4); không truy vấn lặp N+1 rõ rệt |
| B12 | Lệnh quản trị | `seed_demo`, `ahp_weights`, `allocate_period` chạy được; `allocate_period` với đợt đã công bố báo lỗi rõ, không ghi đè |

## 6. Giao diện và khả năng truy cập

| Mã | Kiểm | Kết quả mong đợi |
|---|---|---|
| U01 | Mọi trang ở 390/768/1440 px, Sáng/Tối | Đạt G1–G3 |
| U02 | Điện thoại 390 px | Thanh điều hướng đáy; trang Nguyện vọng khi đang sửa thì thanh Lưu/Nộp thay thanh đáy (không chồng hai thanh); bảng lớn chuyển thành thẻ |
| U03 | Bàn phím | Tab đi hết các nút/ô theo thứ tự hợp lý, có viền focus rõ; Esc đóng ngăn kéo/hộp thoại |
| U04 | Nhãn | Mọi ô nhập có nhãn; nút chỉ có icon có `aria-label` |
| U05 | Trạng thái rỗng | Đề tài chưa có SV đăng ký, SV chưa có NV, chưa có đợt… đều có minh hoạ + câu nói đúng lý do |
| U06 | Không có Internet (`ASSETS_FROM_CDN=0` hoặc chặn CDN) | Giao diện vẫn đủ kiểu, biểu đồ vẫn vẽ (dùng bản lưu sẵn) |
| U07 | Trang lỗi 403/404/500 | Đúng bố cục, tiếng Việt, có đường quay về |

## 8. Đề xuất đề tài, tiến độ, nộp bài, kiểm tra trùng, hội đồng, quản trị (bổ sung 13/12/2026)

| Mã | Vai | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| T01 | SV | Đề xuất đề tài hợp lệ cho gv001 | Thành đề tài Nháp sức chứa 1, vào ô NV trống đầu tiên; GV được đề xuất xem được; SV khác không thấy ở danh sách, mở trực tiếp bị 403/404, không có trong ô chọn NV |
| T02 | SV | Đề xuất với mô tả dưới 50 ký tự | Báo lỗi ở ô Mô tả, không tạo đề tài |
| T03 | SV | Gửi đề xuất thứ hai khi đề xuất trước chưa bị từ chối; đề xuất khi đã đủ 3 NV | Không có form đề xuất thứ hai; đủ 3 NV thì đề tài vẫn tạo nhưng không chen vào NV, có hướng dẫn thay ô |
| T04 | GV, SV | GV đồng ý đề xuất, sau đó SV bấm Rút đề xuất | Không rút được, đề tài còn nguyên |
| T05 | SV | Rút đề xuất chưa duyệt; đề xuất bị từ chối rồi gửi lại | Rút xoá đề tài; bị từ chối thì form đề xuất mới hiện lại |
| T06 | SV khác | POST rút đề xuất của người khác | 404, CSDL không đổi |
| T07 | Hệ thống | Bài chép 300 từ từ một đồ án khoá trước, có câu cam đoan chung | % trùng đúng (≈ 300/tổng số từ), nguồn đầu là đúng đồ án đó, có đoạn bài cạnh đoạn nguồn; câu cam đoan có ở mọi đồ án không tính |
| T08 | Hệ thống | Bài tự viết, phần Tài liệu tham khảo chép từ đồ án khác | Trùng 0% |
| T09 | Hệ thống | Bài chép bài nộp của sinh viên khác trong hệ thống | Nguồn ghi là bài nộp cùng hệ thống, % trùng cao |
| T10 | Hệ thống | Báo cáo gần như không có chữ (PDF scan ảnh) | Báo lỗi rõ "nộp PDF xuất từ Word", không báo 0% |
| T11 | SV, GV | SV nộp bài hợp lệ; SV khác mở bài và tải tệp; GVHD mở bài | Lần 1, kiểm trùng xong; SV khác 403 cả trang lẫn tệp; GVHD xem được |
| T12 | SV | Nộp tệp đổi đuôi .pdf; thiếu cả tệp lẫn liên kết mã nguồn; nộp sau hạn; SV chưa có đề tài chính thức | Báo lỗi định dạng; báo thiếu mã nguồn; báo quá hạn; báo chưa có đề tài; không tạo bài nộp |
| T13 | GV | Yêu cầu sửa không ghi nhận xét; yêu cầu sửa có nhận xét; SV nộp lần 2; GV duyệt; GV không hướng dẫn POST duyệt | Lần đầu bị chặn; lần 2 đúng phiên bản; duyệt xong SV không nộp thêm; GV khác 403 |
| T14 | GV | Duyệt bài trùng từ 30% mà không ghi nhận xét | Bị chặn, yêu cầu ghi lý do |
| T15 | GV | Đợt có trọng số điểm GVHD 30%: duyệt không nhập điểm; duyệt có điểm 8 | Lần đầu bị chặn; lần sau lưu điểm hướng dẫn 8,0 |
| T16 | Khoa, GV, SV | Lập 2 hội đồng, Tự xếp, Gửi lịch, chốt khi thiếu điểm, 3 GV chấm, chốt, SV xem điểm, xuất bảng điểm | Không SV nào vào hội đồng có GVHD của mình; chốt thiếu điểm bị chặn; điểm hội đồng = trung bình làm tròn 0,1; SV thấy điểm; Khoa tải Excel, SV bị 403 |
| T17 | Khoa | Thêm SV vào hội đồng có GVHD của SV; một GV ở hai hội đồng trùng giờ cùng ngày | Bị chặn kèm lý do; gửi lịch bị chặn, ghi tên GV trùng giờ |
| T18 | Khoa | Chốt điểm đợt có trọng số GVHD 30%, điểm hướng dẫn 8,0, hội đồng 9,0 | Điểm tổng kết 8,7 |
| T19 | Khoa, SV, GV | Thêm 3 mốc mẫu; mốc quá hạn chưa báo cáo; SV báo cáo theo mốc; GV khác mở hồ sơ; GVHD Cần bổ sung không nhận xét; GVHD Đạt; Khoa xuất Excel | 3 mốc; trạng thái Quá hạn → Chờ nhận xét → Đạt; GV khác 403; thiếu nhận xét bị chặn; Excel tải được |
| T20 | Hệ thống | Chạy lệnh nhắc mốc hai lần liền | Lần đầu gửi thư, lần sau 0 thư (mỗi lời nhắc một lần) |
| T21 | Khoa, GV | Khoa bảo lưu SV; SV nộp bài; xếp hội đồng; GV POST huỷ bảo lưu; Khoa huỷ bảo lưu | Bị chặn nộp, không có trong danh sách đủ điều kiện bảo vệ; GV 403; huỷ xong SV trở lại danh sách |
| T22 | Hệ thống, Khoa | Bài chép từ tệp tài liệu tham khảo; Khoa đưa bài đã duyệt vào tài liệu, bấm lại lần nữa | Nguồn trùng ghi Tài liệu tham khảo, có giờ kiểm tra; tạo đúng 1 tài liệu loại Đồ án mẫu |
| T23 | Khoa, GV | Chi tiết đợt (3 tab) và Excel; Thống kê sau phân công; Khoa cấp quyền riêng Bài nộp cho một GV | Có dữ liệu, Excel tải được; số SV khớp; GV vào được Bài nộp, không vào được Hội đồng |
| T24 | Khoa | Thêm SV mới (để trống mật khẩu); thêm SV trùng MSSV | Mật khẩu tự tạo hiện một lần và đăng nhập được; trùng MSSV báo lỗi |
| T25 | Khoa | Khoá tài khoản SV; đặt lại mật khẩu; xoá GV đã có đề tài; tự khoá chính mình | SV không đăng nhập được; mật khẩu cũ hết dùng; không xoá GV có dữ liệu; không tự khoá |
| T26 | SV, GV | Mở /khoa/nguoi-dung/, /khoa/phan-quyen/, /khoa/danh-muc/, /khoa/hoi-dong/, /khoa/bai-nop/ | 403 |
| T27 | Khoa, GV | Tạo nhóm quyền Thư ký hội đồng (quyền Hội đồng) gồm gv001; gv001 mở Hội đồng, Người dùng, Phân quyền | Vào được Hội đồng, menu hiện mục Hội đồng bảo vệ; Người dùng và Phân quyền 403 |
| T28 | GV có quyền Người dùng | Mở tài khoản Khoa; tạo tài khoản vai Khoa | 403; không có lựa chọn vai Khoa, không tạo được |
| T29 | Khoa | Thêm rồi xoá một lĩnh vực mới; xoá lĩnh vực đang gắn đề tài; đổi tên kỹ năng | Xoá được mục chưa dùng; mục đang dùng không xoá; đổi tên lưu đúng |
| T30 | GV, SV, Khoa | GV thêm tài liệu có tệp; SV xem, tải, mở trang sửa; GV khác mở trang sửa; trang chi tiết đề tài cùng lĩnh vực; Khoa xoá | SV tải được, sửa 403; GV khác 403; đề tài hiện tài liệu; Khoa xoá được |
| T31 | Khoa | Xuất Excel Phân công, Thống kê, Người dùng | Tệp mở được bằng openpyxl, đủ số dòng dữ liệu |
| T32 | Mọi vai | Quên mật khẩu: nhập email, mở liên kết trong thư, đặt mật khẩu mới | Có 1 thư; đặt xong đăng nhập bằng mật khẩu mới |
| T33 | Khoa | Sửa đợt với hạn nộp báo cáo trước ngày đóng đăng ký | Báo lỗi ở ô Hạn nộp báo cáo |
| T34 | Mọi vai | Các trang mới (13/12 và 14/12) trên Chromium, Firefox, WebKit (Safari giả lập), ở 390, 768, 1440 px | HTTP 200, không lỗi JavaScript, không tràn ngang cả trang |
| T35 | GV, Khoa | GV xoá đề tài chưa ai đăng ký / đã có đăng ký / của GV khác; Khoa xoá đợt tạo nhầm / đợt đã có nguyện vọng; xuất Excel danh sách đợt | Xoá được khi chưa dùng; đã dùng thì giữ nguyên và báo chỉ đóng; đề tài GV khác 404; Excel đủ số đợt |
| T36 | Mọi vai | Mở /manifest.webmanifest, /sw.js, /offline/, /cai-app/ (chưa đăng nhập); trang chủ sau đăng nhập | Manifest standalone, có biểu tượng maskable; sw.js đúng kiểu và phạm vi /; trang mất mạng và trang cài app mở được; trang chủ có thẻ manifest, apple-touch-icon |
| T37 | SV | Cài đặt → bật thông báo với địa chỉ nội bộ, địa chỉ http, địa chỉ máy chủ đẩy Apple; gửi một thông báo; máy chủ đẩy trả 410 | Hai địa chỉ đầu bị từ chối (400); địa chỉ Apple lưu được; thông báo mang đúng nội dung thư; thiết bị 410 bị xoá |
| T38 | SV, GV, Khoa | Khoa bật "Đăng ký GVHD trước"; SV xin gv001 (2 lần) và gv002; gv001 đồng ý, gv002 từ chối thiếu lý do rồi có lý do; gv002 sửa đăng ký của gv001; SV chọn đề tài gv002; đợt thường | Mỗi GV 1 đăng ký, 1 thư; từ chối thiếu lý do không lưu; GV khác không sửa được; SV chỉ thấy và chỉ nộp được đề tài gv001; đợt thường không có mục Đăng ký GVHD |
| T39 | Khoa, SV | SV mở trang tuỳ biến menu; Khoa đổi tên Đề tài, thứ tự 5, ẩn Đề xuất đề tài và Tổng quan; SV xem menu, mở trang đã ẩn; Về mặc định | SV 403; menu SV có "Kho đề tài" đứng đầu, không có Đề xuất đề tài, vẫn có Tổng quan; trang đã ẩn vẫn mở được; Về mặc định xoá hết |
| T40 | GV, Khoa, SV | Đợt đã làm 50% thời gian: SV báo 30% rồi 60% (đúng nhịp), SV báo 10% rồi 15%, SV chưa báo cáo, SV hai lần cùng 40%, có mốc quá hạn; mở Hướng dẫn đồ án, Tiến độ (lọc Nguy cơ cao), trang Tiến độ của SV; chạy lệnh hằng ngày hai lần | Đúng nhịp: Đúng kế hoạch, dự báo xong trước hạn; chậm: Nguy cơ cao, lý do "xong sau hạn nộp"; chưa báo cáo: Nguy cơ cao; 40% hai lần: "không tăng"; mốc quá hạn hiện tên mốc; lọc chỉ còn nguy cơ cao; lần chạy đầu báo GVHD và SV, lần sau trong 7 ngày không báo lại |
| T41 | GV, SV | AI trả JSON đúng (trong khối ```json), AI trả thiếu tiêu chí, chưa cấu hình khoá AI; GVHD và SV mở trang bài nộp; SV bấm chấm lại | Điểm tổng tính theo trọng số (7,2); tên và MSSV không có trong nội dung gửi AI; sai dạng và chưa cấu hình: báo lỗi, vẫn có kiểm tra hình thức; GV thấy khung AI và nút dùng nhận xét; SV không thấy, chấm lại 403 |
| T42 | Khoa, SV | Lệnh sao lưu có tệp; tạo thêm 16 bản cũ rồi dọn; khôi phục vào CSDL thử; SV mở trang Sao lưu; Khoa sao lưu ngay, tải về, tải tên tệp có "../" | Bản CSDL giải nén ra SQLite hợp lệ, có bản tệp; còn đúng 14 bản, bản mới nhất còn; khôi phục giữ bản cũ, CSDL đọc được; SV 403; tải về đúng tệp gzip; tên lạ 404 |

## 7. Ghi nhận lỗi

Mỗi lỗi một mục: **Mã ca · Mức (Nghiêm trọng / Cao / Trung bình / Thấp) · Vai + tài khoản · URL · Bước tái hiện · Kết quả thực tế · Kết quả mong đợi ·
Ảnh/nhật ký**. Nghiêm trọng = mất/sai dữ liệu, lộ dữ liệu, vượt quyền, lỗi 500 ở luồng chính.
