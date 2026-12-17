# Hướng dẫn sử dụng Đồ Án LV

Tài liệu cho người dùng cuối, theo 4 vai: Quản trị hệ thống, Khoa, Giảng viên, Sinh viên. Mỗi việc ghi kèm đường dẫn trang. Menu trái thay đổi theo vai và theo quyền Khoa cấp, nên một số mục có thể không hiện với tài khoản của bạn.

## 1. Dùng chung cho mọi vai

- Đăng nhập: `/dang-nhap/`. Quên mật khẩu: `/quen-mat-khau/`, hệ thống gửi thư có đường đặt lại mật khẩu.
- Cài đặt (đổi mật khẩu, bật thông báo đẩy về điện thoại): menu tài khoản góc trên, mục Cài đặt (`/doi-mat-khau/`).
- Cài như ứng dụng trên điện thoại: `/cai-app/`. iPhone dùng Safari, chọn Chia sẻ rồi Thêm vào MH chính. Android dùng Chrome, chọn Cài đặt ứng dụng.
- Trợ lý ảo: nút trợ lý ở góc dưới mọi trang. Trợ lý chỉ trả lời trong phạm vi dữ liệu mà vai của bạn được xem.
- Giao diện sáng, tối hoặc theo máy: menu tài khoản góc trên.
- Khảo sát mức độ dễ dùng (SUS): `/khao-sat-sus/`.

## 2. Quy trình một đợt đồ án

Thứ tự việc của một đợt, ai làm việc nào:

1. Khoa mở đợt đăng ký, đặt hạn và điều kiện (GPA tối thiểu, số môn nợ tối đa, hoàn thành học phí).
2. Giảng viên nhập đề tài, kỹ năng yêu cầu, sức chứa. Khoa nhập dữ liệu sinh viên, giảng viên bằng Excel nếu cần.
3. Sinh viên khai hồ sơ năng lực, xem gợi ý Top 5, gửi tối đa 3 nguyện vọng hoặc tự đề xuất đề tài.
4. Giảng viên duyệt nguyện vọng.
5. Khoa chạy phân công (ILP hoặc Greedy), chỉnh tay nếu cần, rồi công bố.
6. Sinh viên xem kết quả, báo cáo tiến độ theo mốc, nộp bài. Hệ thống kiểm tra trùng nội dung.
7. Khoa lập hội đồng bảo vệ. Thành viên hội đồng chấm điểm, Khoa chốt điểm.

## 3. Sinh viên

| Việc | Trang | Ghi chú |
|---|---|---|
| Xem tổng quan, đợt đang mở, gợi ý tốt nhất | `/trang-chu/` | |
| Khai hồ sơ năng lực | `/ho-so/` | Kỹ năng và mức, môn đã học, lĩnh vực quan tâm (tối đa 3), giới thiệu bản thân. Lưu xong hệ thống tính lại gợi ý. |
| Xem danh sách và chi tiết đề tài | `/danh-sach-de-tai/` | Mỗi đề tài có điểm phù hợp M1, M3, M4, M5 và lý do chưa đủ điều kiện nếu có. |
| Chấm sao gợi ý | Trên thẻ gợi ý Top 5 | Giúp đánh giá chất lượng gợi ý. |
| Gửi nguyện vọng | `/nguyen-vong/` | Chọn tối đa 3 đề tài theo thứ tự, lưu nháp rồi nộp. Đã nộp vẫn rút lại được khi đợt còn mở. |
| Tự đề xuất đề tài | `/de-xuat-de-tai/` | Đề tài đề xuất vào ô nguyện vọng còn trống, giảng viên duyệt như nguyện vọng thường. |
| Đăng ký giảng viên hướng dẫn trước | `/dang-ky-gvhd/` | Chỉ hiện khi Khoa bật kiểu đợt này. Xin tối đa 3 giảng viên. |
| Xem kết quả phân công | `/ket-qua/` | Có kết quả chính thức sau khi Khoa công bố. |
| Báo cáo tiến độ theo mốc | `/tien-do/` | Có tệp đính kèm. Hệ thống cảnh báo sớm khi có nguy cơ trễ. |
| Nộp bài, xem lịch và điểm bảo vệ | `/nop-bai/` | Nộp báo cáo PDF, slide (PDF, PPT, PPTX) theo phiên bản. Xem kết quả kiểm tra trùng và nhận xét. |

## 4. Giảng viên

| Việc | Trang | Ghi chú |
|---|---|---|
| Quản lý đề tài của mình | `/de-tai/` | Thêm (`/de-tai/them/`), sửa, nhập nhiều đề tài từ Excel (`/de-tai/nhap-excel/`, có tệp mẫu). |
| Duyệt sinh viên đăng ký vào đề tài | `/de-tai/<mã>/dang-ky/` | Xem mức phù hợp của từng sinh viên. Từ chối phải ghi lý do. |
| Duyệt sinh viên xin hướng dẫn | `/gv/sv-xin-huong-dan/` | Chỉ có khi đợt bật đăng ký giảng viên hướng dẫn trước. |
| Theo dõi sinh viên mình hướng dẫn | `/huong-dan/` | Tiến độ, bài nộp, duyệt bài, điểm hướng dẫn, AI chấm sơ bộ để tham khảo. |
| Chấm điểm hội đồng | `/hoi-dong-cua-toi/` | Mở hội đồng, nhập điểm từng sinh viên, Lưu điểm. Điểm đã chốt thì không sửa được. |
| Cập nhật hồ sơ chuyên môn và chỉ tiêu | `/ho-so-giang-vien/` | |

## 5. Khoa

| Việc | Trang | Ghi chú |
|---|---|---|
| Mở, sửa, đóng đợt đăng ký | `/khoa/nhap-excel/`, nút Mở đợt (`/khoa/dot-dang-ky/moi/`) | Đặt hạn, điều kiện, kiểu đợt. Chi tiết và thống kê một đợt: `/khoa/dot/<mã>/`. |
| Nhập dữ liệu từ Excel | `/khoa/nhap-excel/` | Có tệp mẫu. Tệp lỗi thì không ghi dòng nào và có nhật ký. |
| Phân công | `/khoa/phan-cong/` | Chạy ILP hoặc Greedy, xem bảng nháp, mở từng sinh viên để gán tay. Gán tay ngoài điều kiện thì hệ thống cảnh báo và ghi nhật ký. Bấm Chốt & công bố; hệ thống kiểm lại sức chứa và chỉ tiêu trước khi công bố. |
| Thống kê và rà soát đề tài trùng | `/khoa/thong-ke/`, `/khoa/ra-soat-trung-lap/` | |
| Theo dõi tiến độ toàn khoa | `/khoa/tien-do/` | |
| Xem bài nộp và kết quả kiểm tra trùng | `/khoa/bai-nop/` | |
| Lập hội đồng bảo vệ | `/khoa/hoi-dong/` | Chọn thành viên, phòng, giờ. Hệ thống chặn trùng thành viên hoặc trùng phòng cùng giờ. |
| Quản lý người dùng | `/khoa/nguoi-dung/` | Thêm, sửa, khoá tài khoản giảng viên và sinh viên. |
| Phân quyền và tuỳ biến menu | `/khoa/phan-quyen/`, `/khoa/phan-quyen/menu/` | Cấp quyền theo nhóm hoặc từng người; đổi tên, thứ tự, ẩn mục menu. |
| Danh mục lĩnh vực, kỹ năng | `/khoa/danh-muc/` | |
| Tài liệu tham khảo | `/tai-lieu/` | |
| Xuất Excel | Nút xuất trên các trang danh sách | Ví dụ danh sách đợt: `/khoa/dot/xuat.xlsx`. |

## 6. Quản trị hệ thống

Quản trị hệ thống chỉ lo tài khoản Khoa và vận hành, không vào nghiệp vụ đồ án.

| Việc | Trang |
|---|---|
| Tổng quan hệ thống | `/he-thong/` |
| Tạo, khoá tài khoản Khoa | `/he-thong/tai-khoan/` |
| Xem nhật ký thao tác | `/he-thong/nhat-ky/` |
| Xem các bản sao lưu | `/he-thong/sao-luu/` |

Khôi phục dữ liệu làm trên máy chủ bằng lệnh, xem `docs/VAN-HANH.md`.

## 7. Câu hỏi thường gặp

| Câu hỏi | Trả lời |
|---|---|
| Vì sao đề tài hiện "chưa đủ điều kiện"? | Chưa đạt GPA tối thiểu, thiếu kỹ năng hoặc môn tiên quyết của đề tài. Lý do ghi ngay trên đề tài. |
| Vì sao không gửi được nguyện vọng? | Đợt chưa mở hoặc đã đóng, hoặc bạn chưa đạt điều kiện đăng ký của đợt (GPA, nợ môn, học phí). |
| Đã nộp nguyện vọng, muốn đổi? | Rút lại rồi nộp lại khi đợt còn mở. |
| Kết quả phân công có đổi được sau khi công bố không? | Không. Đợt đã công bố chỉ đọc. |
| Tải slide lên bị từ chối? | Hệ thống kiểm nội dung tệp, không chỉ đuôi. Tệp phải là PDF, PPT hoặc PPTX thật. |
| Không nhận được thông báo trên điện thoại? | Vào Cài đặt bật thông báo đẩy và cho phép trình duyệt gửi thông báo. Trên iPhone phải cài ứng dụng ra màn hình chính trước. |
