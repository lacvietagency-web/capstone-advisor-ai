# Lịch sử phiên bản

Các mốc trước 1.0.0 không gắn tag git; số phiên bản đặt theo mốc để tiện tra cứu. Chi tiết từng thay đổi xem `git log`.

## 1.0.2 — 18/12/2026: làm đẹp giao diện vòng 2

- Điện thoại: nút trợ lý ảo chuyển lên thanh trên cùng (cạnh ảnh đại diện), không còn nút nổi che nội dung. Máy tính giữ nút nổi.
- Điện thoại: bảng dạng thẻ hiện nhãn bên trái, giá trị bên phải, thẻ ngắn gần một nửa. Bảng thẻ 2 cột (chi tiết đợt) giữ nhãn ở trên.
- Dòng MSSV | Ngành | GPA dùng một mẫu chung ở 7 trang, nhãn không bị tách khỏi số khi xuống dòng.
- Bảng và thanh tab cuộn ngang có bóng mờ báo còn nội dung.
- Thống kê: biểu đồ theo tên đề tài vẽ thanh ngang.
- Danh sách đề tài: cột Điều kiện rộng hơn. Ngăn Phân tích hồ sơ của GV rộng 480px. Hướng dẫn nhập Excel trên điện thoại xếp dọc. Thêm tài liệu và Hồ sơ GV: trường ngắn chia 2 cột.
- Đồng ý/Từ chối cùng hàng; mở Từ chối thì ô lý do rộng hết khung. Nút xoá hội đồng tách vùng riêng. Lệnh khôi phục sao lưu thành khối mã. Ô chỉ đọc chữ rõ hơn, nút chọn tệp theo kiểu ATLAS.
- Sửa: ô tìm kiếm Đề tài của tôi (GV) trên điện thoại cao 240px. Trang quên mật khẩu, cài app: mỗi trang một tiêu đề h1, trên điện thoại bám trên như trang đăng nhập.

## 1.0.1 — 18/12/2026: làm đẹp giao diện

- Bảng Khoa và giảng viên gọn hơn (Tiến độ, Bài nộp, Chi tiết đợt, SV hướng dẫn): hàng thấp hơn, cột số không rộng thừa. Lý do cảnh báo sớm hiện 2 dòng trên máy tính, rê chuột xem đủ mọi lý do. Trên điện thoại hiện đủ, không cắt.
- Bảng phân quyền tổng: tiêu đề cột tối đa 3 dòng, cột đầu đứng yên khi cuộn ngang. Ô chọn quyền và thành viên xếp lưới thẳng hàng.
- Chọn mức kỹ năng (Hồ sơ) và phiếu SUS thành dải 5 nút dễ bấm. Vẫn là ô chọn thật nên dùng được bằng bàn phím và trình đọc màn hình.
- Quên mật khẩu, Đặt lại mật khẩu, Cài app dùng bố cục 2 khối như trang đăng nhập. Cài đặt chia 2 cột trên máy tính. Đăng ký GVHD khi không có đợt: khung gọn.
- Tên đề tài dài hiện 2 dòng thay vì cắt 1 dòng (trang chủ SV, trang chủ GV, Đề tài của tôi).
- Nút trợ lý ảo trên điện thoại: nằm trên thanh đáy, tự ẩn khi cuộn xuống, không che nút cuối trang.
- Đổi tên bộ nhớ đệm service worker và tăng số phiên bản CSS/JS, để máy đã cài app nhận giao diện mới.

## 1.0.0 — 17/12/2026 (bản phát hành cuối)

- Bản vá cuối 10 mục: báo SV mất giữ chỗ khi bộ giải phải bỏ giữ chỗ; Khoa gán tay ngoài điều kiện thì cảnh báo và ghi nhật ký; chặn hai hội đồng trùng phòng cùng giờ; trang chủ SV ẩn trạng thái duyệt nguyện vọng khi đã có kết quả chính thức; đếm SV đủ điều kiện chưa đăng ký; kiểm lại sức chứa và chỉ tiêu trước khi công bố; chỉ lưu kết quả ILP khi bộ giải trả Optimal; gán tay đúng phạm vi đợt; chấm bù M5 lưu phiên bản trọng số; sửa chú thích phân quyền.
- Kiểm thử bảo mật: XSS, tải tệp lên, quyền tải bài về, CSRF (19 ca). Tệp slide được kiểm nội dung thật (PDF, PPT, PPTX), không chỉ đuôi tệp.
- Sửa test kiểm trùng chập chờn khi chạy song song (mỗi lớp test một thư mục tạm riêng).
- Nghiệm thu lại trên bản cuối (18/12): biên bản 126/126 ca đạt (`docs/nghiem-thu/BIEN-BAN-126-CA.md`), trình duyệt Chromium, Firefox, WebKit; axe 0 vi phạm.
- Kiểm thử xuyên suốt vòng đời đồ án qua 4 vai, và kiểm thử lỗi biên: đợt không ai đăng ký thì không phân công, không công bố lại đợt đã công bố, chặn trùng phòng hoặc trùng giảng viên ngay khi tạo hay sửa hội đồng.
- Kiểm trùng và AI chấm sơ bộ không còn kẹt mãi khi máy chủ khởi động lại: việc chạy quá 15 phút được chạy lại (khi mở trang bài nộp và khi chạy lệnh nhắc tiến độ hằng ngày).
- Khoa gán tay: kiểm sức chứa và ghi kết quả trong cùng một giao dịch.
- Trợ lý ảo che email, số điện thoại và mã sinh viên trước khi lưu nhật ký trò chuyện.
- Tài liệu cài đặt, vận hành, hướng dẫn sử dụng 4 vai, sơ đồ CSDL sinh từ mã nguồn.
- Soát giao diện 61 trang × máy tính và điện thoại: chữ tối thiểu 12px; sửa tương phản màu (số đếm trên tab Danh mục, tab đang chọn ở chế độ Tối); bảng cuộn ngang dùng được bằng bàn phím; hàng tab Danh mục không tràn trên điện thoại; nút hiện mật khẩu có viền khi dùng bàn phím; form Mở/Sửa đợt đăng ký 2 cột; ô bị khoá không hiện "(bắt buộc)"; mở thẳng đường dẫn chi tiết SV ở Phân công thì về trang phân công.

## 0.9 — 15/12/2026: chịu tải và chạy thật

- SQLite chế độ WAL, vector câu lưu đĩa dùng chung giữa các tiến trình, lọc điều kiện nhẹ hơn: 10.085 lượt truy cập trong 10 phút, 0 lỗi.
- Chạy bằng gunicorn (nhiều tiến trình), tự phục vụ tệp tĩnh khi `SERVE_STATIC=1`.
- Sửa 15 điểm soát giao diện ngày 14/12.

## 0.8 — 13–14/12/2026: mở rộng nghiệp vụ

- SV tự đề xuất đề tài; nộp bài theo phiên bản, GVHD duyệt; kiểm tra trùng nội dung (8-gram winnowing kiểu MOSS và Sentence-BERT theo đoạn) với kho đồ án khoá trước.
- Hội đồng bảo vệ: tự xếp lịch tránh trùng thành viên, chấm điểm, chốt điểm; điểm hướng dẫn và điểm tổng kết.
- Tiến độ theo mốc, bảo lưu, cảnh báo sớm SV có nguy cơ trễ, AI chấm sơ bộ bài nộp.
- Tài liệu tham khảo, quản lý danh mục lĩnh vực và kỹ năng, quản lý người dùng, quên mật khẩu, xuất Excel.
- Tách vai Quản trị hệ thống (4 vai: Quản trị, Khoa, Giảng viên, Sinh viên), bảng phân quyền tổng, tuỳ biến menu.
- Cài như ứng dụng trên điện thoại (PWA), thông báo đẩy (Web Push), đợt "Đăng ký GVHD trước".
- Sao lưu tự động hằng ngày và lệnh khôi phục; chấm sao gợi ý Top 5 và phiếu SUS trong hệ thống.
- Nghiệm thu: 42 use case, biên bản 126 ca đạt.

## 0.7 — 08/12/2026: điều kiện đăng ký

- Điều kiện theo đợt: GPA tối thiểu, số môn nợ tối đa, hoàn thành học phí.
- Soát hiển thị điện thoại và laptop; tên đợt không trùng.

## 0.6 — 25/11/2026: giữ chỗ và thông báo

- Phân công giữ chỗ cho đơn GV đã đồng ý (ILP và Greedy).
- Thư thông báo, trang Cài đặt; GV nhập đề tài từ Excel; Khoa mở đợt trên giao diện.
- M5 do Claude chấm sẵn (lệnh `cham_m5_claude`); tên sản phẩm "Đồ Án LV".

## 0.5 — 17–18/11/2026: kho khoá trước thật và trợ lý ảo

- Nạp kho đồ án khoá trước thật; hiệu chỉnh ngưỡng trùng đề tài trên kho thật (RQ4b).
- Trợ lý ảo (chatbot RAG) phân quyền theo vai, luyện theo bộ kịch bản red-team.
- Trang trình bày cho GVHD và nhận góp ý.

## 0.4 — 22/10–03/11/2026: theo góp ý GVHD

- Bỏ M2 (học lực) khỏi gợi ý; phát hiện đề tài trùng và tư vấn từ đề tài khoá trước.
- RQ3b: so sánh 4 thuật toán phân bổ (Greedy, Gale-Shapley, GA, ILP).

## 0.3 — 16–20/10/2026: nghiệm thu, bảo mật, hiệu năng

- Ma trận phân quyền URL × vai, kiểm thử thuộc tính (Hypothesis) cho ILP/Greedy, biên bản 84 ca.
- Django 5.2 LTS, chặn zip bomb khi nhập Excel, bỏ SECRET_KEY ghi cứng, công tắc `DJANGO_HTTPS=1`.
- Sửa truy vấn N+1 trang Nguyện vọng (593 xuống 68 truy vấn ở 1.000 SV); số liệu Locust; trợ năng (axe 0 vi phạm).

## 0.2 — 13–15/10/2026: giao diện ATLAS

- Hệ giao diện ATLAS (một tệp `atlas.css`), menu trái, thanh đáy trên điện thoại, chế độ tối.
- Nộp nguyện vọng hai bước (nháp, nộp, rút); đợt đã công bố chỉ đọc.

## 0.1 — 02–08/10/2026: lõi hệ thống

- Khung Django, dữ liệu nghiệp vụ, trang quản trị Khoa, dữ liệu demo.
- Gợi ý đề tài hai giai đoạn: lọc cứng, M1 kỹ năng, M3 lĩnh vực, M4 ngữ nghĩa (embedding MiniLM), M5 LLM chấm theo rubric; trọng số AHP.
- Phân công tối ưu ILP (PuLP) và Greedy; nhập Excel; thực nghiệm RQ1–RQ3.
- Ruff và kiểm thử trong CI.
