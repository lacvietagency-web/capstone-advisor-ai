# Đặc tả 23 Use Case & 5 Tác nhân Hệ thống Capstone Advisor AI

> **Dành cho:** Anh Trịnh Hoàng Thành (chuẩn bị bảo vệ đồ án tốt nghiệp)  
> **Tài liệu đặc tả:** Mô hình chức năng hệ thống chuẩn UML gồm 5 Tác nhân (Actors), 23 Use Case (UC01–UC23), kèm bảng đặc tả chi tiết, sơ đồ PlantUML và sơ đồ Mermaid.

---

## PHẦN 1: MÔ HÌNH HÓA 5 TÁC NHÂN HỆ THỐNG (ACTORS)

Hệ thống **Capstone Advisor AI** tương tác với **5 tác nhân** (bao gồm 3 tác nhân con người và 2 tác nhân dịch vụ/hệ thống):

| STT | Tác nhân (Actor) | Bản chất | Vai trò & Trách nhiệm chính |
|:---:|---|:---:|---|
| **1** | **Sinh viên (Student)** | Người dùng (Human) | Cập nhật hồ sơ năng lực (kỹ năng, môn học, lĩnh vực, tự giới thiệu); nhận danh sách Top 5 đề tài gợi ý kèm giải thích; tra cứu danh mục đề tài; đăng ký và sắp xếp 3 nguyện vọng (NV1–NV3); tra cứu kết quả phân công chính thức. |
| **2** | **Giảng viên (Lecturer)** | Người dùng (Human) | Quản lý hồ sơ chuyên môn và chỉ tiêu hướng dẫn; đề xuất và cập nhật đề tài tốt nghiệp (kỹ năng yêu cầu, môn tiên quyết, sức chứa); theo dõi danh sách sinh viên đăng ký; duyệt (Đồng ý / Từ chối) nguyện vọng của sinh viên. |
| **3** | **Giáo vụ Khoa (Faculty Admin)** | Người dùng (Human) | Quản lý các đợt đăng ký đồ án; nhập liệu hàng loạt danh mục từ file Excel; kiểm duyệt đề tài toàn khoa; cấu hình bộ trọng số đánh giá AHP; thực thi chạy phân công tự động (ILP/Greedy); điều phối Pha 2 cho sinh viên chưa xếp; chốt và công bố kết quả; xem báo cáo thống kê và audit log. |
| **4** | **Hệ thống AI & Bộ giải Tối ưu (AI & Solver Engine)** | Tác nhân hệ thống (Internal System) | Chạy ngầm thực thi các thuật toán lõi: Lọc cứng BR1; tính toán điểm gợi ý $M_1–M_4$; tạo vector nhúng MiniLM; mô hình hóa và giải bài toán Quy hoạch nguyên tuyến tính (ILP PuLP/CBC); tính toán 7 chỉ số metrics phân công; tự động gợi ý đề tài còn chỗ ở Pha 2. |
| **6** | **Quản trị hệ thống (System Admin)** | Người dùng (Human) | Chỉ lo phần hệ thống, không vào phần chuyên môn (phân công, điểm, bài nộp): tạo, sửa, khoá tài khoản Khoa; xem tổng quan hệ thống (số tài khoản theo vai, lần sao lưu gần nhất); tra cứu nhật ký hoạt động (UC22); sao lưu dữ liệu (UC42); mở trang Quản trị kỹ thuật. Thêm từ 14/12/2026. |
| **5** | **Dịch vụ LLM ngoài (External LLM Provider)** | Dịch vụ ngoài (External Service) | Cung cấp giao diện API tương thích OpenAI (Groq / Gemini / Ollama) để thực hiện đánh giá chuyên sâu đề tài theo Rubric 100 điểm ($M_5$) và sinh lời nhận xét định tính minh bạch cho sinh viên. |

---

## PHẦN 2: BẢNG DANH MỤC 42 USE CASE (UC01 – UC42)

| Mã UC | Tên Use Case | Tác nhân chính | Tác nhân hỗ trợ | Mức ưu tiên |
|:---:|---|---|---|:---:|
| **UC01** | Đăng nhập hệ thống & Phân quyền | Tất cả người dùng | — | P0 |
| **UC02** | Đăng xuất hệ thống | Tất cả người dùng | — | P0 |
| **UC03** | Đổi mật khẩu cá nhân | Tất cả người dùng | — | P1 |
| **UC04** | Cập nhật hồ sơ năng lực sinh viên | Sinh viên | Hệ thống AI | P0 |
| **UC05** | Xem danh sách đề tài gợi ý AI (Top 5) | Sinh viên | Hệ thống AI, LLM Provider | P0 |
| **UC06** | Tra cứu danh mục & xem chi tiết đề tài | Sinh viên | Hệ thống AI | P0 |
| **UC07** | Đăng ký & sắp xếp nguyện vọng (NV1–NV3) | Sinh viên | Hệ thống AI | P0 |
| **UC08** | Xem kết quả phân công đồ án cá nhân | Sinh viên | — | P0 |
| **UC09** | Cập nhật hồ sơ chuyên môn & chỉ tiêu GV | Giảng viên | Giáo vụ Khoa | P1 |
| **UC10** | Đăng ký đề xuất đề tài tốt nghiệp mới | Giảng viên | — | P0 |
| **UC11** | Quản lý & chỉnh sửa thông tin đề tài | Giảng viên | — | P0 |
| **UC12** | Phê duyệt / Từ chối SV đăng ký đề tài | Giảng viên | Hệ thống AI | P0 |
| **UC13** | Theo dõi danh sách SV đăng ký đề tài | Giảng viên | Hệ thống AI | P1 |
| **UC14** | Quản lý đợt đăng ký đồ án tốt nghiệp | Giáo vụ Khoa | — | P0 |
| **UC15** | Nhập liệu hàng loạt từ file Excel | Giáo vụ Khoa | — | P1 |
| **UC16** | Kiểm duyệt danh mục đề tài toàn Khoa | Giáo vụ Khoa | — | P1 |
| **UC17** | Xem báo cáo thống kê tình hình đăng ký | Giáo vụ Khoa | — | P1 |
| **UC18** | Chạy phân công tối ưu tự động (Pha 1) | Giáo vụ Khoa | Hệ thống AI (ILP Solver) | P0 |
| **UC19** | Điều phối thủ công & Gợi ý vét chỗ (Pha 2) | Giáo vụ Khoa | Hệ thống AI (Solver Pha 2) | P0 |
| **UC20** | Chốt bảng phân công & Công bố kết quả | Giáo vụ Khoa | — | P0 |
| **UC21** | Xem báo cáo so sánh thuật toán & Tải GV | Giáo vụ Khoa | Hệ thống AI | P1 |
| **UC22** | Tra cứu nhật ký kiểm toán (Audit Log) | Quản trị hệ thống | — | P2 |
| **UC23** | Cấu hình trọng số đánh giá đa tiêu chí AHP | Giáo vụ Khoa | Hệ thống AI (AHP Engine) | P1 |
| **UC24** | Sinh viên tự đề xuất đề tài | Sinh viên | Giảng viên, Hệ thống AI (đo độ trùng) | P1 |
| **UC25** | Báo cáo tiến độ theo mốc và nhận xét | Sinh viên, Giảng viên hướng dẫn | — | P1 |
| **UC26** | Quản lý mốc tiến độ và nhắc mốc | Giáo vụ Khoa | Hệ thống (lệnh nhắc hằng ngày) | P1 |
| **UC27** | Nộp báo cáo đồ án | Sinh viên | Giảng viên hướng dẫn | P0 |
| **UC28** | Kiểm tra trùng nội dung bài nộp | Hệ thống | Sentence-BERT | P0 |
| **UC29** | Duyệt bài nộp và nhập điểm hướng dẫn | Giảng viên hướng dẫn | — | P0 |
| **UC30** | Lập hội đồng, xếp lịch, gửi lịch bảo vệ | Giáo vụ Khoa | Hệ thống | P0 |
| **UC31** | Chấm điểm bảo vệ và chốt điểm | Thành viên hội đồng, Giáo vụ Khoa | — | P0 |
| **UC32** | Bảo lưu đồ án | Giáo vụ Khoa | — | P2 |
| **UC33** | Quản lý và tra cứu tài liệu tham khảo | Mọi người dùng | Giảng viên, Giáo vụ Khoa | P1 |
| **UC34** | Quản lý người dùng, phân quyền, danh mục | Giáo vụ Khoa | — | P1 |
| **UC35** | Chi tiết đợt, thống kê sau phân công, xuất Excel | Giáo vụ Khoa | — | P1 |
| **UC36** | Lấy lại mật khẩu qua email | Mọi người dùng | — | P2 |
| **UC37** | Cài app trên điện thoại, nhận thông báo đẩy | Mọi người dùng | Máy chủ đẩy của trình duyệt | P2 |
| **UC38** | Đăng ký giảng viên hướng dẫn trước | Sinh viên, Giảng viên | Giáo vụ Khoa | P1 |
| **UC39** | Tuỳ biến menu | Giáo vụ Khoa | — | P2 |
| **UC40** | Cảnh báo sớm sinh viên có nguy cơ trễ đồ án | Giảng viên, Giáo vụ Khoa, Sinh viên | Hệ thống (lịch hằng ngày) | P1 |
| **UC41** | AI chấm sơ bộ bài nộp, gợi ý nhận xét | Giảng viên | LLM Provider | P1 |
| **UC42** | Sao lưu và khôi phục dữ liệu | Quản trị hệ thống | Hệ thống (lịch hằng đêm) | P1 |

---

## PHẦN 3: ĐẶC TẢ CHI TIẾT TỪNG USE CASE (UC01 – UC42)

### UC01: Đăng nhập hệ thống & Phân quyền
- **Tác nhân:** Sinh viên, Giảng viên, Giáo vụ Khoa.
- **Mô tả:** Xác thực danh tính người dùng bằng Tên đăng nhập và Mật khẩu. Dựa vào `User.role` để điều hướng tự động về trang chủ chuyên biệt (`home_student`, `home_lecturer`, `home_admin`).
- **Tiền điều kiện:** Người dùng đã có tài khoản trong hệ thống.
- **Luồng chính:**
  1. Người dùng nhập tên đăng nhập và mật khẩu, nhấn Đăng nhập.
  2. Hệ thống xác thực qua Django Authentication Framework.
  3. Hệ thống kiểm tra vai trò:
     - Nếu là Sinh viên $\to$ chuyển hướng tới Dashboard Sinh viên (`home_student.html`).
     - Nếu là Giảng viên $\to$ chuyển hướng tới Dashboard Giảng viên (`home_lecturer.html`).
     - Nếu là Khoa $\to$ chuyển hướng tới Bảng điều khiển Khoa (`home_admin.html`).
- **Ngoại lệ:** Sai tên đăng nhập/mật khẩu $\to$ Báo lỗi "Tài khoản hoặc mật khẩu không chính xác".

### UC02: Đăng xuất hệ thống
- **Tác nhân:** Mọi người dùng đã đăng nhập.
- **Mô tả:** Hủy phiên làm việc (Session), xóa cookie và đưa người dùng về trang đăng nhập.

### UC03: Đổi mật khẩu cá nhân
- **Tác nhân:** Mọi người dùng đã đăng nhập.
- **Mô tả:** Người dùng đổi mật khẩu tài khoản thông qua giao diện Django Password Change chuẩn hóa.
- **Luồng chính:** Nhập mật khẩu hiện tại, nhập mật khẩu mới và xác nhận mật khẩu mới $\to$ Hệ thống kiểm tra độ mạnh mật khẩu $\to$ Cập nhật CSDL và duy trì đăng nhập an toàn.

### UC04: Cập nhật hồ sơ năng lực sinh viên
- **Tác nhân:** Sinh viên (chính), Hệ thống AI (hỗ trợ).
- **Mô tả:** Sinh viên cập nhật mức độ thành thạo các kỹ năng (thang 1–5), mức độ yêu thích các lĩnh vực (thang 1–3), và viết đoạn văn tự giới thiệu bản thân / mục tiêu nghề nghiệp.
- **Luồng chính:**
  1. Sinh viên truy cập `/ho-so/`.
  2. Điền thông tin kỹ năng, lĩnh vực và văn bản giới thiệu.
  3. Bấm "Lưu hồ sơ".
  4. Hệ thống lưu CSDL trong transaction $\to$ Tự động tăng `profile_version` $\to$ Kích hoạt `recommend.engine.score_student` tính lại điểm gợi ý.

### UC05: Xem danh sách đề tài gợi ý AI (Top 5)
- **Tác nhân:** Sinh viên (chính), Hệ thống AI, Dịch vụ LLM ngoài (hỗ trợ).
- **Mô tả:** Sinh viên xem Top 5 đề tài phù hợp nhất được AI gợi ý dựa trên mô hình kết hợp 2 giai đoạn M1–M5.
- **Luồng chính:**
  1. Hệ thống thực thi Giai đoạn 1: Lọc cứng BR1 và tính $M_1–M_4$ lấy Top 15 ứng viên.
  2. Hệ thống thực thi Giai đoạn 2: Gọi LLM (hoặc đọc cache SHA-256) chấm $M_5$ theo Rubric 100 điểm.
  3. Hiển thị Top 5 đề tài kèm huy hiệu điểm phù hợp tổng hợp (0–100%) và bảng chi tiết điểm từng thành phần.
  4. Hiển thị lời giải thích đa tầng (nhận xét của LLM + khuyến nghị kỹ năng cần bổ sung).

### UC06: Tra cứu danh mục & xem chi tiết đề tài
- **Tác nhân:** Sinh viên (chính), Hệ thống AI (hỗ trợ).
- **Mô tả:** Sinh viên tìm kiếm đề tài theo từ khóa, lọc theo lĩnh vực, giảng viên, độ khó; xem chi tiết yêu cầu kỹ năng, môn tiên quyết, sức chứa và điểm tương thích cá nhân.
- **Luồng chính:** Sinh viên truy cập `/danh-sach-de-tai/` $\to$ Chọn bộ lọc $\to$ Click vào đề tài để xem chi tiết $\to$ Hệ thống hiển thị điểm phù hợp của sinh viên với đề tài đó (nếu đã đăng nhập).

### UC07: Đăng ký & sắp xếp nguyện vọng (NV1–NV3)
- **Tác nhân:** Sinh viên.
- **Mô tả:** Trong thời gian đợt đăng ký đang mở (`status = OPEN`), sinh viên chọn 3 đề tài làm Nguyện vọng 1, Nguyện vọng 2, Nguyện vọng 3 (có thể chọn nhanh từ Top 5 gợi ý).
- **Luồng chính:**
  1. Sinh viên vào `/nguyen-vong/`.
  2. Chọn đề tài cho NV1, NV2, NV3 (ràng buộc 3 đề tài phải khác nhau).
  3. Hệ thống hiển thị điểm phù hợp compact cạnh mỗi đề tài được chọn.
  4. Bấm "Lưu nguyện vọng" $\to$ Hệ thống lưu vào bảng `Preference` với trạng thái `PENDING`.
- **Ngoại lệ:** Chọn trùng đề tài giữa các nguyện vọng $\to$ Báo lỗi form validation. Đợt đã đóng $\to$ Khóa form không cho sửa.

### UC08: Xem kết quả phân công đồ án cá nhân
- **Tác nhân:** Sinh viên.
- **Mô tả:** Sinh viên tra cứu đề tài chính thức được Khoa phân công sau khi đợt đăng ký chuyển sang trạng thái `PUBLISHED`.
- **Luồng chính:** Sinh viên đăng nhập vào Dashboard hoặc `/ket-qua/`. Nếu đợt đã công bố, hiển thị thẻ chúc mừng kèm tên đề tài, GVHD, trúng tuyển nguyện vọng mấy, điểm phù hợp. Nếu chưa công bố, hiển thị trạng thái "Hội đồng Khoa đang thẩm định phân công".

### UC09: Cập nhật hồ sơ chuyên môn & chỉ tiêu GV
- **Tác nhân:** Giảng viên (chính), Giáo vụ Khoa (hỗ trợ).
- **Mô tả:** Giảng viên cập nhật bộ môn, lĩnh vực chuyên môn nghiên cứu, và chỉ tiêu hướng dẫn tối đa (`max_students`).
- **Luồng chính:** Giảng viên truy cập `/ho-so-giang-vien/` $\to$ Cập nhật thông tin và chỉ tiêu $\to$ Lưu CSDL.
- **Rẽ nhánh:** Nếu đợt đăng ký đã đóng, trường chỉ tiêu bị khóa, chỉ có Giáo vụ Khoa mới có quyền điều chỉnh.

### UC10: Đăng ký đề xuất đề tài tốt nghiệp mới
- **Tác nhân:** Giảng viên.
- **Mô tả:** Giảng viên tạo mới đề tài tốt nghiệp cho sinh viên đăng ký.
- **Luồng chính:** Giảng viên nhập Tên đề tài, Mô tả chi tiết, Sức chứa (`capacity`), Điểm sàn GPA (`min_gpa`), chọn Kỹ năng yêu cầu (kèm mức độ 1–5 và cờ bắt buộc), chọn Môn học tiên quyết. Bấm Lưu $\to$ Đề tài được lưu vào CSDL với `status = OPEN`.

### UC11: Quản lý & chỉnh sửa thông tin đề tài
- **Tác nhân:** Giảng viên.
- **Mô tả:** Giảng viên chỉnh sửa nội dung đề tài đã đăng. Khi cập nhật mô tả, trường `version` tự động tăng để kích hoạt làm mới vector nhúng ngữ nghĩa.

### UC12: Phê duyệt / Từ chối SV đăng ký đề tài
- **Tác nhân:** Giảng viên.
- **Mô tả:** Giảng viên xem danh sách sinh viên đăng ký vào đề tài của mình, bấm Đồng ý (`ACCEPTED`) hoặc Từ chối (`REJECTED`).
- **Quy tắc nghiệp vụ:** Nguyện vọng bị từ chối sẽ bị loại bỏ khỏi tập dữ liệu phân công ILP (đảm bảo SV không bị gán vào đề tài mà thầy cô không nhận). Thao tác được ghi vết kiểm toán.

### UC13: Theo dõi danh sách SV đăng ký đề tài
- **Tác nhân:** Giảng viên (chính), Hệ thống AI (hỗ trợ).
- **Mô tả:** Giảng viên xem danh sách sinh viên đã đặt đề tài làm NV1, NV2, NV3, kèm điểm GPA, mức độ đáp ứng kỹ năng và điểm gợi ý AI để có căn cứ duyệt công tâm.

### UC14: Quản lý đợt đăng ký đồ án tốt nghiệp
- **Tác nhân:** Giáo vụ Khoa.
- **Mô tả:** Tạo đợt đăng ký mới, thiết lập thời gian bắt đầu, thời gian kết thúc; chuyển trạng thái đợt: `DRAFT` $\to$ `OPEN` (mở cho SV đăng ký) $\to$ `CLOSED` (đóng để phân công) $\to$ `PUBLISHED` (công bố kết quả).

### UC15: Nhập liệu hàng loạt từ file Excel
- **Tác nhân:** Giáo vụ Khoa.
- **Mô tả:** Nhập dữ liệu danh sách Sinh viên, Giảng viên, Đề tài, Điểm môn học từ file Excel (`.xlsx`) vào hệ thống qua thư viện `openpyxl`. Toàn bộ thao tác thực hiện trong transaction; nếu có dòng lỗi thì báo lỗi chi tiết số dòng và rollback toàn bộ.

### UC16: Kiểm duyệt danh mục đề tài toàn Khoa
- **Tác nhân:** Giáo vụ Khoa.
- **Mô tả:** Rà soát tính hợp lệ của đề tài do các giảng viên đề xuất, điều chỉnh sức chứa hoặc đóng các đề tài không đạt yêu cầu.

### UC17: Xem báo cáo thống kê tình hình đăng ký
- **Tác nhân:** Giáo vụ Khoa.
- **Mô tả:** Xem số lượng sinh viên đã đăng ký / chưa đăng ký; bảng xếp hạng các đề tài "hot" nhận nhiều NV1 nhất; biểu đồ phân bố nguyện vọng theo lĩnh vực bằng Chart.js.

### UC18: Chạy phân công tối ưu tự động (Pha 1)
- **Tác nhân:** Giáo vụ Khoa (chính), Hệ thống AI / PuLP Solver (hỗ trợ).
- **Mô tả:** Khoa chọn đợt đăng ký đã đóng, bấm nút "Chạy phân công ILP". Solver PuLP CBC giải bài toán tối ưu toàn cục, sinh bảng phân công nháp `Allocation (DRAFT)` và tính 7 chỉ số chất lượng metrics.

### UC19: Điều phối thủ công & Gợi ý vét chỗ (Pha 2)
- **Tác nhân:** Giáo vụ Khoa (chính), Hệ thống AI (hỗ trợ).
- **Mô tả:** Với các sinh viên chưa được xếp ở Pha 1, hệ thống hiển thị danh sách đề tài còn chỗ được sắp xếp theo điểm phù hợp AI. Giáo vụ Khoa gán thủ công sinh viên vào đề tài phù hợp (`source = MANUAL`), đảm bảo 100% sinh viên có đề tài.

### UC20: Chốt bảng phân công & Công bố kết quả
- **Tác nhân:** Giáo vụ Khoa.
- **Mô tả:** Sau khi hoàn tất rà soát và điều phối Pha 2, Giáo vụ Khoa bấm "Chốt phân công". Trạng thái các bản ghi chuyển từ `DRAFT` $\to$ `OFFICIAL`, trạng thái đợt chuyển sang `PUBLISHED`. Kết quả được gửi thông báo và hiển thị cho sinh viên.

### UC21: Xem báo cáo so sánh thuật toán & Tải GV
- **Tác nhân:** Giáo vụ Khoa (chính), Hệ thống AI (hỗ trợ).
- **Mô tả:** Hệ thống chạy song song thuật toán ILP và Greedy trên cùng đợt (chạy mô phỏng, không ghi đè DB) để đối sánh trực tiếp các chỉ số: % được xếp, % NV1, thứ hạng TB, tải hướng dẫn của từng giảng viên (số SV được gán / chỉ tiêu).

### UC22: Tra cứu nhật ký kiểm toán (Audit Log)
- **Tác nhân:** Quản trị hệ thống (trang Nhật ký hoạt động: lọc theo người, loại việc, khoảng ngày; xuất Excel).
- **Mô tả:** Tra cứu lịch sử thao tác của toàn bộ người dùng trong hệ thống (ai duyệt nguyện vọng, ai chạy phân công, ai sửa điểm, địa chỉ IP và mốc thời gian).

### UC23: Cấu hình trọng số đánh giá đa tiêu chí AHP
- **Tác nhân:** Giáo vụ Khoa (chính), Hệ thống AI / AHP Engine (hỗ trợ).
- **Mô tả:** Nhập ma trận so sánh cặp $4 \times 4$ (M1 kỹ năng, M3 lĩnh vực, M4 gần nghĩa, M5 LLM) từ khảo sát chuyên gia. Hệ thống tính toán vector trọng số, kiểm định $CR < 0.1$. Nếu hợp lệ, lưu vào `WeightSet` và kích hoạt áp dụng cho toàn bộ mô hình gợi ý của trường.


### UC24: Sinh viên tự đề xuất đề tài
- **Tác nhân:** Sinh viên (chính), Giảng viên, Hệ thống AI (đo độ trùng) (hỗ trợ).
- **Mô tả:** Trong đợt đang mở, sinh viên chọn giảng viên, ghi tên, mô tả (≥ 50 ký tự), mục tiêu, công nghệ, lĩnh vực. Trước khi gửi, hệ thống so độ gần nghĩa Sentence-BERT với đề tài đang mở (≥ 0,70) và đề tài khoá trước (≥ 0,625) để sinh viên sửa hướng hoặc xác nhận gửi. Đề xuất thành đề tài Nháp riêng (sức chứa 1) và vào ô nguyện vọng trống đầu tiên; giảng viên duyệt như UC12. Mỗi lúc 1 đề xuất chưa bị từ chối.

### UC25: Báo cáo tiến độ theo mốc và nhận xét
- **Tác nhân:** Sinh viên, Giảng viên hướng dẫn.
- **Mô tả:** Sinh viên có đề tài chính thức gửi báo cáo tiến độ (theo mốc hoặc cập nhật thường): % hoàn thành, đã làm được, kế hoạch, khó khăn, tệp kèm. Giảng viên hướng dẫn nhận email, nhận xét Đạt hoặc Cần bổ sung (bắt buộc ghi nhận xét). Trạng thái mốc: Đạt, Chờ nhận xét, Cần bổ sung, Quá hạn, Chưa đến hạn.

### UC26: Quản lý mốc tiến độ và nhắc mốc
- **Tác nhân:** Giáo vụ Khoa (chính), Hệ thống (lệnh nhắc hằng ngày) (hỗ trợ).
- **Mô tả:** Khoa thêm, sửa, xoá mốc của đợt (có 3 mốc mẫu: đề cương, giữa kỳ, bản nháp), xem bảng tiến độ toàn khoa, xuất Excel. Lệnh nhac_tien_do gửi email trước hạn 3 ngày cho sinh viên chưa báo cáo và báo quá hạn cho cả sinh viên lẫn giảng viên; mỗi lời nhắc gửi một lần.

### UC27: Nộp báo cáo đồ án
- **Tác nhân:** Sinh viên (chính), Giảng viên hướng dẫn (hỗ trợ).
- **Mô tả:** Sau khi kết quả phân công được công bố, sinh viên nộp báo cáo PDF (bắt buộc, kiểm tra đúng định dạng), slide, mã nguồn .zip hoặc liên kết kho mã nguồn, trước hạn nộp của đợt. Mỗi lần nộp lại là một phiên bản mới, giữ đủ lịch sử. Tệp chỉ tải được qua trang có kiểm tra quyền.

### UC28: Kiểm tra trùng nội dung bài nộp
- **Tác nhân:** Hệ thống (chính), Sentence-BERT (hỗ trợ).
- **Mô tả:** Chạy nền sau mỗi lần nộp. Lớp 1 trùng nguyên văn: cụm 8 từ, dấu vân tay winnowing (thuật toán MOSS), % = số từ nằm trong đoạn trùng / tổng số từ, bỏ Tài liệu tham khảo và câu mẫu có ở ≥ 5% đồ án. Lớp 2 diễn đạt lại: đoạn 60 từ, cos ≥ 0,88. Kho so sánh: toàn văn đồ án khoá trước, tài liệu tham khảo có tệp, bài nộp của sinh viên khác. Từ 30% gửi email cảnh báo giảng viên và sinh viên.

### UC29: Duyệt bài nộp và nhập điểm hướng dẫn
- **Tác nhân:** Giảng viên hướng dẫn.
- **Mô tả:** Giảng viên xem bài, báo cáo trùng, rồi Duyệt bài hoặc Yêu cầu sửa (bắt buộc nhận xét). Bài trùng từ ngưỡng phải ghi lý do khi duyệt. Đợt có trọng số điểm GVHD thì phải nhập điểm hướng dẫn (0–10). Bài đã duyệt thì sinh viên đủ điều kiện ra hội đồng.

### UC30: Lập hội đồng, xếp lịch, gửi lịch bảo vệ
- **Tác nhân:** Giáo vụ Khoa (chính), Hệ thống (hỗ trợ).
- **Mô tả:** Khoa lập hội đồng (phòng, ngày, giờ, số phút mỗi sinh viên; Chủ tịch, Thư ký, Phản biện, Uỷ viên), tự xếp sinh viên đã được duyệt bài (chia đều, không xếp vào hội đồng có giảng viên hướng dẫn của sinh viên). Hệ thống chặn gửi lịch khi thiếu thành phần hoặc giảng viên trùng giờ ở hội đồng khác cùng buổi; gửi lịch qua email; xuất lịch bảo vệ cả đợt.

### UC31: Chấm điểm bảo vệ và chốt điểm
- **Tác nhân:** Thành viên hội đồng, Giáo vụ Khoa.
- **Mô tả:** Thành viên chấm điểm (0–10) và nhận xét từng sinh viên; giảng viên hướng dẫn không chấm sinh viên mình. Khoa chốt điểm khi đủ điểm: điểm hội đồng = trung bình, điểm tổng kết = trọng số × điểm hướng dẫn + phần còn lại × điểm hội đồng, làm tròn 0,1; sinh viên nhận email, điểm không sửa được nữa; xuất bảng điểm Excel.

### UC32: Bảo lưu đồ án
- **Tác nhân:** Giáo vụ Khoa.
- **Mô tả:** Khoa bảo lưu đồ án của sinh viên (ghi lý do): sinh viên không nộp bài, không báo cáo tiến độ, không được xếp hội đồng cho tới khi Khoa huỷ bảo lưu.

### UC33: Quản lý và tra cứu tài liệu tham khảo
- **Tác nhân:** Mọi người dùng (chính), Giảng viên, Giáo vụ Khoa (hỗ trợ).
- **Mô tả:** Mọi người tìm, lọc theo lĩnh vực, loại và tải tài liệu. Giảng viên thêm, sửa tài liệu của mình; Khoa quản lý tất cả và đưa bài nộp đã duyệt vào tài liệu tham khảo. Trang chi tiết đề tài hiện tài liệu cùng lĩnh vực.

### UC34: Quản lý người dùng, phân quyền, danh mục
- **Tác nhân:** Giáo vụ Khoa.
- **Mô tả:** Thêm, sửa, khoá, đặt lại mật khẩu, xoá tài khoản chưa có dữ liệu; nhóm quyền và quyền riêng từng người (8 quyền chức năng, quyền Phân quyền chỉ Khoa giữ); danh mục lĩnh vực, kỹ năng, chuyên ngành, môn học (mục đang dùng không xoá được).

### UC35: Chi tiết đợt, thống kê sau phân công, xuất Excel
- **Tác nhân:** Giáo vụ Khoa.
- **Mô tả:** Xem danh sách sinh viên, giảng viên, đề tài của từng đợt; thống kê nộp bài, duyệt, trùng, điểm, xếp loại; xuất Excel ở Thống kê, Phân công, Chi tiết đợt, Tiến độ, Bài nộp, Lịch bảo vệ, Bảng điểm, Người dùng.

### UC36: Lấy lại mật khẩu qua email
- **Tác nhân:** Mọi người dùng.
- **Mô tả:** Ở trang đăng nhập bấm Quên mật khẩu, nhập email đã lưu; hệ thống gửi liên kết đặt mật khẩu mới dùng được một lần.

### UC37: Cài app trên điện thoại, nhận thông báo đẩy
- **Tác nhân:** Mọi người dùng; hỗ trợ: máy chủ đẩy của trình duyệt (Apple, Google, Mozilla, Microsoft).
- **Mô tả:** Cài hệ thống vào màn hình chính như một ứng dụng (iPhone: Safari → Chia sẻ → Thêm vào MH chính; Android: Chrome → Cài đặt ứng dụng), mở toàn màn hình, có trang báo mất mạng. Ở trang Cài đặt bấm Bật thông báo: mọi thông báo hệ thống gửi qua email cũng hiện trên thiết bị; có Gửi thử và Tắt trên máy này.
- **Ràng buộc:** iPhone cần iOS 16.4 trở lên và mở từ biểu tượng app. Máy chủ chỉ nhận địa chỉ của máy chủ đẩy thật; thiết bị hết hạn tự bị xoá.

### UC38: Đăng ký giảng viên hướng dẫn trước
- **Tác nhân:** Sinh viên, Giảng viên; hỗ trợ: Giáo vụ Khoa (bật chế độ theo đợt).
- **Tiền điều kiện:** Đợt đang mở và được Khoa bật "Sinh viên đăng ký GVHD trước khi chọn đề tài".
- **Luồng chính:**
  1. Sinh viên xin tối đa 3 giảng viên theo thứ tự, kèm lời nhắn; được rút đăng ký đang chờ.
  2. Giảng viên nhận thông báo, Đồng ý hoặc Từ chối (bắt buộc ghi lý do); sinh viên nhận thông báo.
  3. Sinh viên chọn nguyện vọng (UC07) hoặc đề xuất đề tài (UC24) chỉ với giảng viên đã đồng ý.
  4. Cuối đợt Khoa chạy phân công (UC19) như đợt thường; đồng ý không giữ chỗ, kết quả không vượt chỉ tiêu.

### UC39: Tuỳ biến menu
- **Tác nhân:** Giáo vụ Khoa.
- **Mô tả:** Đổi tên, đổi thứ tự, ẩn mục menu cho mọi người dùng; Về mặc định. Ẩn chỉ bỏ khỏi menu, không thu quyền; Tổng quan và Phân quyền luôn hiện.

### UC40: Cảnh báo sớm sinh viên có nguy cơ trễ đồ án
- **Tác nhân:** Giảng viên hướng dẫn, Giáo vụ Khoa, Sinh viên; hỗ trợ: lịch chạy hằng ngày.
- **Mô tả:** Với mỗi sinh viên đang làm đồ án, hệ thống tính mức nguy cơ (Nguy cơ cao, Cần theo dõi, Đúng kế hoạch) kèm lý do từ: dự báo ngày hoàn thành bằng hồi quy tuyến tính % hoàn thành theo thời gian trên các báo cáo tiến độ, so với hạn nộp; độ lệch giữa % tự báo và % kế hoạch; mốc quá hạn; báo cáo bị yêu cầu bổ sung; lâu không báo cáo; bài nộp trùng cao.
- **Luồng chính:** GV xem cột Cảnh báo sớm ở Hướng dẫn đồ án; Khoa lọc "Nguy cơ cao" ở Tiến độ đồ án, xuất Excel; sinh viên thấy cảnh báo ở trang Tiến độ; mỗi ngày sinh viên nguy cơ cao được báo cho GVHD và chính sinh viên, mỗi tuần tối đa một lần.

### UC41: AI chấm sơ bộ bài nộp, gợi ý nhận xét
- **Tác nhân:** Giảng viên hướng dẫn (Khoa, thành viên hội đồng xem được); hỗ trợ: LLM Provider.
- **Mô tả:** Sau khi kiểm tra trùng xong, hệ thống kiểm tra hình thức (số trang, độ dài, số chương, Kết luận, số tài liệu tham khảo, tỉ lệ trùng) và gửi bài (đã che tên, MSSV, tên GVHD) cho AI chấm 5 tiêu chí có trọng số; điểm tổng do hệ thống tính. GV xem điểm gợi ý, nhận xét từng tiêu chí, điểm mạnh, việc cần sửa, bấm "Dùng nhận xét AI gợi ý" để điền vào ô nhận xét rồi tự sửa. Sinh viên không thấy phần này. Điểm chính thức vẫn do GV nhập.

### UC42: Sao lưu và khôi phục dữ liệu
- **Tác nhân:** Quản trị hệ thống; hỗ trợ: lịch chạy hằng đêm.
- **Mô tả:** Mỗi đêm sao lưu CSDL (chép an toàn khi hệ thống đang chạy, kiểm tra toàn vẹn trước khi nén), Chủ nhật sao lưu thêm tệp tải lên; giữ 14 bản mỗi loại. Quản trị hệ thống xem danh sách, tải về, bấm Sao lưu ngay. Khôi phục bằng lệnh khoi_phuc khi đã tắt máy chủ web; bản đang dùng được giữ lại trước khi ghi đè.

---

## PHẦN 4: SƠ ĐỒ USE CASE BẰNG PLANTUML

Dưới đây là mã nguồn sơ đồ PlantUML hoàn chỉnh thể hiện 5 Tác nhân và 23 Use Case:

```plantuml
@startuml CapstoneAdvisor_UseCase
left to right direction
skinparam packageStyle rectangle
skinparam actorStyle awesome
skinparam roundcorner 10

title SƠ ĐỒ USE CASE TỔNG THỂ — CAPSTONE ADVISOR AI

' Định nghĩa 5 Tác nhân
actor "Sinh viên" as SV << Human >>
actor "Giảng viên" as GV << Human >>
actor "Giáo vụ Khoa" as Khoa << Human >>
actor "Quản trị hệ thống" as QT << Human >>
actor "AI & Solver Engine" as AI << System >>
actor "External LLM Provider" as LLM << Service >>

rectangle "Hệ thống Capstone Advisor AI" {
    
    ' Phân hệ Chung
    package "Hệ thống & Tài khoản" {
        usecase "UC01: Đăng nhập & Phân quyền" as UC01
        usecase "UC02: Đăng xuất" as UC02
        usecase "UC03: Đổi mật khẩu" as UC03
    }

    ' Phân hệ Sinh viên
    package "Phân hệ Sinh viên" {
        usecase "UC04: Cập nhật hồ sơ năng lực" as UC04
        usecase "UC05: Xem đề tài gợi ý AI (Top 5)" as UC05
        usecase "UC06: Tra cứu & xem chi tiết đề tài" as UC06
        usecase "UC07: Đăng ký nguyện vọng (NV1-NV3)" as UC07
        usecase "UC08: Xem kết quả phân công" as UC08
    }

    ' Phân hệ Giảng viên
    package "Phân hệ Giảng viên" {
        usecase "UC09: Cập nhật chuyên môn & chỉ tiêu" as UC09
        usecase "UC10: Đề xuất đề tài tốt nghiệp mới" as UC10
        usecase "UC11: Quản lý & sửa thông tin đề tài" as UC11
        usecase "UC12: Duyệt / Từ chối SV đăng ký" as UC12
        usecase "UC13: Xem danh sách SV đăng ký" as UC13
    }

    ' Phân hệ Giáo vụ Khoa & Tối ưu
    package "Phân hệ Quản trị Khoa & Phân công Tối ưu" {
        usecase "UC14: Quản lý đợt đăng ký" as UC14
        usecase "UC15: Nhập liệu từ Excel" as UC15
        usecase "UC16: Kiểm duyệt đề tài toàn Khoa" as UC16
        usecase "UC17: Xem báo cáo thống kê đợt" as UC17
        usecase "UC18: Chạy phân công tối ưu (Pha 1)" as UC18
        usecase "UC19: Điều phối thủ công & Gợi ý (Pha 2)" as UC19
        usecase "UC20: Chốt & Công bố phân công" as UC20
        usecase "UC21: Xem đối sánh thuật toán & Tải GV" as UC21
        usecase "UC22: Tra cứu nhật ký kiểm toán" as UC22
        usecase "UC23: Cấu hình trọng số AHP" as UC23
    }

    ' Phân hệ thực hiện & bảo vệ đồ án (bổ sung 13/12/2026)
    package "Thực hiện & Bảo vệ đồ án" {
        usecase "UC24: SV tự đề xuất đề tài" as UC24
        usecase "UC25: Báo cáo tiến độ & nhận xét" as UC25
        usecase "UC26: Quản lý mốc tiến độ, nhắc mốc" as UC26
        usecase "UC27: Nộp báo cáo đồ án" as UC27
        usecase "UC28: Kiểm tra trùng nội dung" as UC28
        usecase "UC29: Duyệt bài, nhập điểm hướng dẫn" as UC29
        usecase "UC30: Lập hội đồng, gửi lịch bảo vệ" as UC30
        usecase "UC31: Chấm điểm & chốt điểm" as UC31
        usecase "UC32: Bảo lưu đồ án" as UC32
    }

    package "Quản trị & Tài liệu (bổ sung 13/12/2026)" {
        usecase "UC33: Tài liệu tham khảo" as UC33
        usecase "UC34: Người dùng, phân quyền, danh mục" as UC34
        usecase "UC35: Chi tiết đợt, thống kê, xuất Excel" as UC35
        usecase "UC36: Lấy lại mật khẩu qua email" as UC36
        usecase "UC37: Cài app, thông báo đẩy" as UC37
        usecase "UC38: Đăng ký GVHD trước" as UC38
        usecase "UC39: Tuỳ biến menu" as UC39
        usecase "UC40: Cảnh báo sớm" as UC40
        usecase "UC41: AI chấm sơ bộ" as UC41
        usecase "UC42: Sao lưu, khôi phục" as UC42
    }
}

' Liên kết Người dùng chung
SV --> UC01
SV --> UC02
SV --> UC03
GV --> UC01
GV --> UC02
GV --> UC03
Khoa --> UC01
Khoa --> UC02
Khoa --> UC03

' Liên kết Sinh viên
SV --> UC04
SV --> UC05
SV --> UC06
SV --> UC07
SV --> UC08

' Liên kết Giảng viên
GV --> UC09
GV --> UC10
GV --> UC11
GV --> UC12
GV --> UC13

' Liên kết Giáo vụ Khoa
Khoa --> UC14
Khoa --> UC15
Khoa --> UC16
Khoa --> UC17
Khoa --> UC18
Khoa --> UC19
Khoa --> UC20
Khoa --> UC21
QT --> UC22
Khoa --> UC23

' Liên kết Tác nhân Hệ thống AI
UC04 ..> AI : << triggers recalculate >>
UC05 <.. AI : << calculates M1-M4 >>
UC06 <.. AI : << evaluates match >>
UC12 ..> AI : << updates solver prefs >>
UC18 <.. AI : << solves ILP/CBC >>
UC19 <.. AI : << suggests remaining topics >>
UC21 <.. AI : << runs benchmark simulation >>
UC23 <.. AI : << calculates eigenvector & CR >>

' Liên kết External LLM
UC05 <.. LLM : << scores M5 rubric (JSON API) >>


' Liên kết bổ sung 13/12/2026
SV --> UC24
SV --> UC25
SV --> UC27
SV --> UC33
SV --> UC36
GV --> UC25
GV --> UC29
GV --> UC31
GV --> UC33
GV --> UC36
Khoa --> UC26
Khoa --> UC30
Khoa --> UC31
Khoa --> UC32
Khoa --> UC33
Khoa --> UC34
Khoa --> UC35
SV --> UC37
GV --> UC37
SV --> UC38
GV --> UC38
Khoa --> UC39
GV --> UC40
Khoa --> UC40
GV --> UC41
QT --> UC42
UC41 --> AI
UC27 ..> UC28 : <<include>>
UC28 --> AI
UC24 --> AI
@enduml
```

---

## PHẦN 5: SƠ ĐỒ USE CASE BẰNG MERMAID

Mermaid cho phép xem trực tiếp ngay trên GitHub Preview và IDE:

```mermaid
flowchart LR
    subgraph HumanActors["TÁC NHÂN CON NGƯỜI"]
        SV["Sinh viên (Student)"]
        GV["Giảng viên (Lecturer)"]
        Khoa["Giáo vụ Khoa (Faculty Admin)"]
        QT["Quản trị hệ thống (System Admin)"]
    end

    subgraph SystemActors["TÁC NHÂN HỆ THỐNG / DỊCH VỤ NGOÀI"]
        AI["AI & Optimization Solver Engine"]
        LLM["External LLM Provider (Groq / Gemini / Ollama)"]
    end

    subgraph SystemBoundary["HỆ THỐNG CAPSTONE ADVISOR AI"]
        subgraph GroupGeneral["Chung & Tài khoản"]
            UC01(["UC01: Đăng nhập & Phân quyền"])
            UC02(["UC02: Đăng xuất"])
            UC03(["UC03: Đổi mật khẩu"])
        end

        subgraph GroupStudent["Phân hệ Sinh viên"]
            UC04(["UC04: Cập nhật hồ sơ năng lực"])
            UC05(["UC05: Xem gợi ý Top 5 AI"])
            UC06(["UC06: Tra cứu & Xem chi tiết đề tài"])
            UC07(["UC07: Đăng ký nguyện vọng NV1-NV3"])
            UC08(["UC08: Xem kết quả phân công"])
        end

        subgraph GroupLecturer["Phân hệ Giảng viên"]
            UC09(["UC09: Cập nhật chuyên môn & chỉ tiêu"])
            UC10(["UC10: Đề xuất đề tài tốt nghiệp"])
            UC11(["UC11: Quản lý & Sửa thông tin đề tài"])
            UC12(["UC12: Duyệt / Từ chối SV đăng ký"])
            UC13(["UC13: Xem danh sách SV đăng ký"])
        end

        subgraph GroupFaculty["Phân hệ Giáo vụ Khoa & Phân công"]
            UC14(["UC14: Quản lý đợt đăng ký"])
            UC15(["UC15: Nhập liệu từ Excel"])
            UC16(["UC16: Kiểm duyệt danh mục đề tài"])
            UC17(["UC17: Xem báo cáo thống kê"])
            UC18(["UC18: Chạy phân công tối ưu (Pha 1)"])
            UC19(["UC19: Điều phối thủ công & Gợi ý (Pha 2)"])
            UC20(["UC20: Chốt & Công bố phân công"])
            UC21(["UC21: Đối sánh thuật toán & Tải GV"])
            UC22(["UC22: Tra cứu nhật ký kiểm toán"])
            UC23(["UC23: Cấu hình trọng số AHP"])
        end

        subgraph GroupThesis["Thực hiện, bảo vệ và quản trị (bổ sung 13/12/2026)"]
            UC24(["UC24: SV tự đề xuất đề tài"])
            UC25(["UC25: Báo cáo tiến độ & nhận xét"])
            UC26(["UC26: Mốc tiến độ, nhắc mốc"])
            UC27(["UC27: Nộp báo cáo đồ án"])
            UC28(["UC28: Kiểm tra trùng nội dung"])
            UC29(["UC29: Duyệt bài, điểm hướng dẫn"])
            UC30(["UC30: Lập hội đồng, gửi lịch"])
            UC31(["UC31: Chấm & chốt điểm"])
            UC32(["UC32: Bảo lưu đồ án"])
            UC33(["UC33: Tài liệu tham khảo"])
            UC34(["UC34: Người dùng, phân quyền, danh mục"])
            UC35(["UC35: Chi tiết đợt, thống kê, Excel"])
            UC36(["UC36: Lấy lại mật khẩu"])
            UC37(["UC37: Cài app, thông báo đẩy"])
            UC38(["UC38: Đăng ký GVHD trước"])
            UC39(["UC39: Tuỳ biến menu"])
            UC40(["UC40: Cảnh báo sớm"])
            UC41(["UC41: AI chấm sơ bộ"])
            UC42(["UC42: Sao lưu, khôi phục"])
        end
    end

    %% Tác nhân chung
    SV & GV & Khoa ---> UC01 & UC02 & UC03

    %% Sinh viên liên kết
    SV ---> UC04 & UC05 & UC06 & UC07 & UC08
    SV ---> UC24 & UC25 & UC27 & UC33 & UC36 & UC37 & UC38
    GV ---> UC25 & UC29 & UC31 & UC33 & UC37 & UC38 & UC40 & UC41
    Khoa ---> UC26 & UC30 & UC31 & UC32 & UC34 & UC35 & UC39 & UC40
    QT ---> UC22 & UC42
    UC41 ---> AI
    UC27 -.->|include| UC28
    UC28 & UC24 ---> AI

    %% Giảng viên liên kết
    GV ---> UC09 & UC10 & UC11 & UC12 & UC13

    %% Giáo vụ Khoa liên kết
    Khoa ---> UC14 & UC15 & UC16 & UC17 & UC18 & UC19 & UC20 & UC21 & UC23

    %% Tác nhân hệ thống AI liên kết
    AI -.->|Tính M1-M4| UC05
    AI -.->|Tính điểm phù hợp| UC06
    AI -.->|PuLP CBC Solver| UC18
    AI -.->|Gợi ý đề tài còn chỗ| UC19
    AI -.->|Mô phỏng Greedy vs ILP| UC21
    AI -.->|Kiểm định CR & Trọng số| UC23

    %% Dịch vụ ngoài LLM
    LLM -.->|Chấm điểm Rubric M5 qua API| UC05
```
