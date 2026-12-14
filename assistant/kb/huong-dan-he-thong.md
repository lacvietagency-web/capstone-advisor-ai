# Hướng dẫn và quy trình của hệ thống Đồ Án LV

Mỗi mục "##" là một đoạn tri thức của trợ lý ảo; {tên_url ...} cuối tiêu đề = trang mở khi bấm nguồn (trang đầu tiên người hỏi vào được). Nội dung lấy đúng theo luật đang chạy trong mã nguồn;
sửa luật trong code thì sửa cả mục tương ứng ở đây.

## Đồ Án LV là gì, ai dùng {home}
Đồ Án LV (tên cũ Capstone Advisor AI, Capstone AI) là hệ thống hỗ trợ tư vấn và phân công đề tài đồ án tốt nghiệp. Có 3 vai trò: Sinh viên (khai hồ sơ năng lực, xem gợi ý đề tài, nộp nguyện vọng hoặc tự đề xuất đề tài, xem kết quả, nộp báo cáo đồ án, xem lịch và điểm bảo vệ), Giảng viên (đăng đề tài, duyệt sinh viên đăng ký, duyệt bài nộp của sinh viên mình hướng dẫn, chấm điểm trong hội đồng), Khoa (nhập dữ liệu, rà soát đề tài trùng, chạy phân công tối ưu, công bố kết quả, quản lý bài nộp và hội đồng bảo vệ, quản lý người dùng, phân quyền, danh mục, tài liệu tham khảo, xem thống kê và xuất Excel). Mỗi người đăng nhập bằng tài khoản Khoa cấp.

## Các bước đăng ký đề tài của sinh viên {home}
Sinh viên đi 4 bước, hiển thị ở "Hành trình" trên Trang chủ: (1) Hồ sơ năng lực: khai kỹ năng, lĩnh vực quan tâm, giới thiệu bản thân; (2) Gợi ý AI: hệ thống tính Top 5 đề tài phù hợp; (3) Nguyện vọng: chọn tối đa 3 đề tài (NV1, NV2, NV3) và nộp chính thức trong hạn của đợt; (4) Kết quả phân công: sau khi Khoa công bố, xem đề tài chính thức và giảng viên hướng dẫn ở mục "Kết quả".

## Hồ sơ năng lực của sinh viên {student_profile}
Mục "Hồ sơ" cho sinh viên khai: kỹ năng với mức 1–5; lĩnh vực quan tâm, chọn tối đa 3 lĩnh vực; phần tự giới thiệu, kinh nghiệm, định hướng nghề nghiệp, tối đa 500 ký tự; email và số điện thoại (10–11 chữ số, bắt đầu bằng 0 hoặc +84). GPA và điểm các môn do Khoa nhập, sinh viên không tự sửa. Mỗi lần sửa hồ sơ, hệ thống tính lại gợi ý đề tài. Chưa khai kỹ năng thì chưa có gợi ý.

## Gợi ý AI chọn Top 5 đề tài như thế nào {topic_list}
Gợi ý chạy hai giai đoạn. Giai đoạn 1 lọc cứng: bỏ đề tài sinh viên chưa đủ điều kiện (GPA tối thiểu, môn tiên quyết, kỹ năng bắt buộc), rồi chấm 3 tiêu chí: M1 kỹ năng (đáp ứng bao nhiêu phần kỹ năng đề tài cần, theo trọng số từng kỹ năng), M3 lĩnh vực (mức quan tâm của sinh viên với lĩnh vực của đề tài), M4 độ gần nghĩa (mô hình Sentence-BERT so phần tự giới thiệu với mô tả đề tài). Giai đoạn 2: 15 đề tài điểm cao nhất được mô hình ngôn ngữ chấm thêm M5 theo rubric 100 điểm (khả thi 35, định hướng nghề 30, tính chất đề tài 20, động lực 15). Điểm cuối là tổng có trọng số theo phương pháp AHP: kỹ năng 42,4%, gần nghĩa 22,7%, LLM 22,7%, lĩnh vực 12,2%. Khi mô hình ngôn ngữ lỗi, trọng số được chia lại cho M1, M3, M4. Gợi ý chỉ để tham khảo, sinh viên tự quyết nguyện vọng.

## Điều kiện để được đăng ký một đề tài {topic_list}
Một đề tài có thể đặt 3 loại điều kiện bắt buộc: GPA tối thiểu (thang 4), môn tiên quyết với điểm tối thiểu, và kỹ năng bắt buộc với mức yêu cầu. Thiếu bất kỳ điều kiện nào thì không chọn đề tài đó làm nguyện vọng được; trang chi tiết đề tài ghi rõ điều kiện nào đạt, điều kiện nào còn thiếu. Trang đề tài cũng hiện số chỗ còn lại: đề tài hết chỗ khi giảng viên đã đồng ý đủ số sinh viên tối đa, lúc đó nên chọn thêm nguyện vọng khác.

## Điều kiện để được đăng ký đồ án: GPA, nợ môn, học phí {student_preferences}
Mỗi đợt đăng ký, Khoa có thể đặt điều kiện chung để sinh viên được đăng ký đồ án: GPA tối thiểu, số môn nợ tối đa, và phải hoàn thành học phí. Dữ liệu GPA, số môn còn nợ và học phí còn nợ của từng sinh viên do Khoa nạp từ Phòng Đào tạo / Tài chính (sheet DieuKien trong tệp Excel), sinh viên không tự sửa được. Sinh viên chưa đạt thì trang "Nguyện vọng" ghi rõ điều kiện nào chưa đạt và không nộp được nguyện vọng; cần liên hệ Phòng Đào tạo hoặc văn phòng Khoa. Khoa xem danh sách sinh viên chưa đủ điều kiện ở trang sửa đợt đăng ký. Sinh viên chưa đạt điều kiện cũng không được xếp khi chạy phân công.

## Nộp, sửa và rút nguyện vọng {student_preferences}
Ở mục "Nguyện vọng", sinh viên chọn tối đa 3 đề tài NV1–NV3 (bắt buộc có NV1), không được trùng nhau, danh sách chỉ hiện đề tài sinh viên đủ điều kiện. Có hai cách lưu: "Lưu nháp" (chỉ sinh viên thấy; giảng viên, thống kê và thuật toán phân công không thấy) và "Nộp nguyện vọng" (nộp chính thức). Đã nộp mà muốn sửa thì bấm "Rút về nháp để sửa", sửa xong nhớ nộp lại trước hạn. Chỉ nộp, sửa, rút được khi đợt đăng ký đang mở và chưa quá hạn chót; quá hạn chót thì chỉ xem. Đề tài giảng viên đã duyệt vẫn giữ nguyên trạng thái khi sinh viên sửa các nguyện vọng khác.

## Đợt đăng ký và hạn chót {home}
Mỗi đợt đăng ký có ngày bắt đầu, hạn chót và trạng thái: Đang mở đăng ký, Đã đóng đăng ký, Đã chạy phân công (nháp), Đã công bố. Thẻ đợt trên Trang chủ hiện số ngày còn lại. Quá hạn chót thì coi như đã đóng dù Khoa chưa đổi trạng thái.

## Giảng viên duyệt sinh viên đăng ký {lecturer_topics}
Ở mục "Đề tài" → "Đăng ký" của từng đề tài, giảng viên xem sinh viên đã nộp nguyện vọng và chọn Đồng ý hoặc Từ chối. Từ chối bắt buộc ghi lý do; có thể ghi nhận xét, sinh viên xem được sau khi duyệt. Hệ thống chặn: duyệt nguyện vọng còn là bản nháp; đồng ý quá số sinh viên tối đa của đề tài; đồng ý quá chỉ tiêu hướng dẫn của giảng viên trong đợt; đổi trạng thái sau khi Khoa đã công bố kết quả.

## Phân công tối ưu và công bố kết quả {allocation_dashboard student_allocation_result}
Sau khi đóng đăng ký, Khoa chạy phân công ở mục "Phân công". Thuật toán quy hoạch tuyến tính nguyên (ILP) xếp mỗi sinh viên tối đa 1 đề tài, không vượt số sinh viên tối đa của đề tài và chỉ tiêu của giảng viên. Mục tiêu: xếp được nhiều sinh viên nhất, rồi ưu tiên điểm phù hợp cao và nguyện vọng cao (NV1 hơn NV2, NV3). Nguyện vọng bị giảng viên từ chối hoặc không đủ điều kiện bị loại trước khi xếp. Sinh viên chưa được xếp thì Khoa xếp tay ở pha 2, hệ thống gợi ý các đề tài còn chỗ mà sinh viên đủ điều kiện. Khoa bấm "Công bố" thì sinh viên mới thấy kết quả; sau công bố, kết quả chỉ đọc.

## Xem kết quả phân công {student_allocation_result}
Sau khi Khoa công bố, sinh viên vào mục "Kết quả" để xem đề tài chính thức, giảng viên hướng dẫn, nguyện vọng đã đạt (NV1, NV2 hay NV3) và điểm phù hợp. Trước khi công bố, mục này ghi "Khoa đang xử lý" hoặc "Chưa có kết quả".

## Giảng viên đăng và sửa đề tài {lecturer_topic_new}
Ở mục "Đề tài" → "Thêm đề tài", giảng viên nhập: tên, mô tả, mục tiêu, công nghệ gợi ý, lĩnh vực, độ khó (Dễ, Trung bình, Khó), GPA tối thiểu, số sinh viên tối đa, kỹ năng yêu cầu (mức 1–5, trọng số, có bắt buộc hay không), môn tiên quyết và ghi chú xét duyệt. Mã đề tài dạng DT-năm-số được tạo tự động. Mỗi lần sửa đề tài, gợi ý của sinh viên được tính lại.

## Kiểm tra đề tài trùng và đề tài khoá trước {faculty_duplicates lecturer_topics}
Khi giảng viên soạn hoặc sửa đề tài, hệ thống đo độ giống bằng Sentence-BERT. Giống từ 70% trở lên với đề tài đang mở khác thì cảnh báo trùng và gợi ý cách làm cho khác. Giống từ 62,5% trở lên với đề tài khoá trước thì tư vấn điểm cải tiến, ưu tiên các hướng phát triển mà chính khoá trước đã đề xuất. Hai ngưỡng được hiệu chỉnh trên kho 449 đồ án thật của các khoá trước. Hệ thống chỉ cảnh báo, không tự chặn; giảng viên và Khoa quyết định. Khoa xem toàn bộ cặp trùng ở mục "Rà soát trùng lặp". Kho đồ án khoá trước không có trang riêng cho sinh viên: sinh viên tra cứu kho này bằng cách hỏi trợ lý ảo (ví dụ "ý tưởng X khoá trước có ai làm chưa").

## Việc của Khoa trong hệ thống {home}
Khoa: nhập danh sách sinh viên, giảng viên, đề tài, điểm bằng Excel theo 2 bước (kiểm tra lỗi trước, xác nhận mới ghi; có lỗi thì không ghi dòng nào); rà soát đề tài trùng toàn khoa; chạy phân công tối ưu và xếp tay sinh viên chưa được xếp; công bố kết quả; xem thống kê đăng ký, tải giảng viên, so sánh thuật toán.

## Tài khoản và mật khẩu {password_change}
Đổi mật khẩu và nhập email nhận thư thông báo ở menu tài khoản (góc trên bên phải) → "Cài đặt". Quên mật khẩu: ở trang đăng nhập bấm "Quên mật khẩu?", nhập email đã lưu trong Cài đặt, hệ thống gửi liên kết đặt mật khẩu mới (dùng được một lần). Chưa lưu email thì liên hệ Khoa: Khoa vào Người dùng → chọn tài khoản → "Đặt lại mật khẩu", mật khẩu mới chỉ hiện một lần cho Khoa.

## Quy chế chính thức của trường
Hệ thống chưa nạp văn bản quy chế đào tạo và quy định đồ án tốt nghiệp chính thức của trường. Các câu hỏi về thang điểm theo quy chế, định dạng quyển báo cáo, thời lượng, học phí, điều kiện được làm đồ án theo quy chế thì trợ lý chưa có căn cứ để trả lời: hãy liên hệ giáo vụ Khoa hoặc giảng viên hướng dẫn. Khi Khoa cung cấp văn bản, trợ lý sẽ trả lời kèm trích dẫn điều, khoản.

## Xem Top 5 đề tài gợi ý ở đâu {home}
Top 5 đề tài AI gợi ý hiện ở Trang chủ, khối "Đề tài phù hợp nhất" (kèm điểm phù hợp và điểm từng tiêu chí M1, M3, M4, M5). Trang "Nguyện vọng" cũng hiện Top 5 để chọn nhanh. Ở mục "Đề tài" xem được mọi đề tài kèm điểm phù hợp với mình, sắp xếp được theo điểm phù hợp. Muốn gợi ý sát hơn thì cập nhật kỹ năng, lĩnh vực quan tâm và phần tự giới thiệu ở mục "Hồ sơ".

## Được giảng viên đồng ý một nguyện vọng thì các nguyện vọng khác thế nào {student_preferences}
Khi giảng viên đồng ý một nguyện vọng, các nguyện vọng còn lại không tự huỷ. Lúc Khoa chạy phân công, thuật toán xét mọi nguyện vọng đã nộp chính thức và chưa bị từ chối, rồi xếp mỗi sinh viên vào tối đa 1 đề tài. Kết quả cuối cùng là kết quả Khoa công bố ở mục "Kết quả".

## Đăng ký theo nhóm, nhiều sinh viên cùng một đề tài {student_preferences}
Hệ thống không có đăng ký theo nhóm: mỗi sinh viên tự nộp nguyện vọng của mình. Đề tài có số sinh viên tối đa lớn hơn 1 thì nhiều sinh viên cùng chọn được, giảng viên duyệt từng người. Muốn làm chung với bạn thì mỗi người nộp cùng đề tài đó và hỏi ý giảng viên ra đề.

## Không thấy nút nộp nguyện vọng {student_preferences}
Các lý do thường gặp: đợt đăng ký chưa mở hoặc đã quá hạn chót (lúc đó trang Nguyện vọng chỉ cho xem); đã nộp rồi (nút đổi thành "Rút về nháp để sửa"); chưa chọn NV1 (NV1 bắt buộc); đề tài muốn chọn không có trong danh sách vì chưa đủ điều kiện (xem trang chi tiết đề tài để biết thiếu gì). Vẫn lỗi thì liên hệ Khoa.

## Chỉ tiêu hướng dẫn và số đề tài của giảng viên {lecturer_profile}
Hệ thống không giới hạn số đề tài một giảng viên được đăng. Giới hạn là chỉ tiêu hướng dẫn: số sinh viên tối đa giảng viên nhận trong một đợt (mặc định 5). Giảng viên tự sửa chỉ tiêu ở mục "Hồ sơ" khi đợt đang mở; đợt đã đóng thì chỉ tiêu bị khoá, chỉ Khoa điều chỉnh được. Hệ thống chặn giảng viên đồng ý vượt chỉ tiêu.

## Hạn duyệt sinh viên của giảng viên {lecturer_topics}
Giảng viên duyệt (đồng ý, từ chối) được tới khi Khoa công bố kết quả phân công; sau công bố thì không đổi được. Nên duyệt trước khi Khoa chạy phân công, vì thuật toán chỉ loại những nguyện vọng đã bị từ chối tại thời điểm chạy.

## Cấu hình trước khi chạy phân công {allocation_dashboard}
Thuật toán phân công không cần chỉnh tham số. Những gì ảnh hưởng kết quả: số sinh viên tối đa của từng đề tài (giảng viên đặt khi đăng đề tài), chỉ tiêu hướng dẫn của từng giảng viên (ở hồ sơ giảng viên), và trọng số tính điểm phù hợp theo AHP (quản trị hệ thống đặt ở trang Quản trị → Bộ trọng số).

## Công bố kết quả làm gì {allocation_dashboard student_allocation_result}
Bấm "Công bố" sẽ chuyển toàn bộ kết quả phân công nháp thành chính thức, chuyển đợt sang trạng thái "Đã công bố" và khoá chỉnh sửa (không đổi duyệt, không xếp lại). Sinh viên xem kết quả ở mục "Kết quả". Hiện hệ thống chưa gửi email hay thông báo tự động; Khoa thông báo cho sinh viên theo kênh thường dùng.

## Mẫu Excel để nhập dữ liệu {faculty_import}
Ở trang "Nhập Excel" của Khoa có nút "Tải tệp mẫu (.xlsx)". Tệp mẫu có 5 sheet: SinhVien (Mã sinh viên, Họ đệm, Tên, GPA, Email, Chuyên ngành, Ghi chú), GiangVien (Mã giảng viên, Họ đệm, Tên, Email, Bộ môn, Chỉ tiêu, Lĩnh vực), DeTai (Tên đề tài, Mã giảng viên, Mô tả, Lĩnh vực, Độ khó, GPA tối thiểu, Số lượng), KyNang và DieuKien (Mã sinh viên, GPA, Số môn nợ, Học phí còn nợ — cập nhật sinh viên đã có, ô trống thì giữ nguyên). Nhập theo 2 bước: kiểm tra lỗi, rồi xác nhận mới ghi; có lỗi ở bất kỳ dòng nào thì không ghi dòng nào.

## Ghi chú xét duyệt và nhận xét của giảng viên {student_preferences lecturer_topics}
Ghi chú xét duyệt là lưu ý riêng của giảng viên ra đề khi xét sinh viên đăng ký; chỉ giảng viên đó xem được, sinh viên không xem được ở bất kỳ trang nào và trợ lý cũng không cung cấp. Khác với ghi chú xét duyệt, nhận xét giảng viên ghi khi đồng ý hoặc từ chối một nguyện vọng thì chính sinh viên đó xem được ở mục "Nguyện vọng" sau khi được duyệt.

## Sinh viên tự đề xuất đề tài {student_propose}
Ngoài đề tài giảng viên đăng, sinh viên được tự đề xuất đề tài ở mục "Đề xuất đề tài" trong thời gian đợt đăng ký đang mở: chọn giảng viên muốn được hướng dẫn, ghi tên đề tài, mô tả (ít nhất 50 ký tự), mục tiêu, công nghệ, lĩnh vực. Trước khi gửi, hệ thống so độ gần nghĩa với đề tài đang mở (từ 70%) và đề tài khoá trước (từ 62,5%); nếu giống thì hiện danh sách để sinh viên sửa hướng hoặc bấm "Vẫn gửi đề xuất". Đề xuất được đưa vào ô nguyện vọng trống đầu tiên (đủ 3 nguyện vọng thì phải thay một ô ở trang Nguyện vọng), giảng viên duyệt như mọi nguyện vọng: Đồng ý hoặc Từ chối kèm lý do. Đề tài đề xuất chỉ sinh viên đó, giảng viên được đề xuất và Khoa xem được, sức chứa 1 sinh viên. Mỗi lúc chỉ có 1 đề xuất chưa bị từ chối; rút đề xuất được khi giảng viên chưa đồng ý và đợt còn mở.

## Nộp báo cáo đồ án {student_thesis lecturer_advisees}
Sau khi Khoa công bố kết quả phân công, sinh viên có đề tài chính thức vào mục "Nộp bài, bảo vệ" để nộp: báo cáo PDF (bắt buộc, tối đa 30 MB, phải là PDF thật), slide PDF/PPTX (tuỳ chọn), mã nguồn tệp .zip tối đa 50 MB hoặc liên kết kho mã nguồn như GitHub (bắt buộc một trong hai), ghi chú cho giảng viên. Mỗi lần nộp lại là một phiên bản mới, lịch sử giữ đủ. Hạn nộp do Khoa đặt ở đợt (mục "Hạn nộp báo cáo đồ án"); quá hạn thì không nộp được, liên hệ Khoa để gia hạn. Giảng viên hướng dẫn nhận email, xem bài ở mục "Hướng dẫn đồ án" rồi Duyệt bài hoặc Yêu cầu sửa (bắt buộc ghi nhận xét). Bài đã được duyệt thì không nộp thêm; bài được duyệt mới đủ điều kiện ra hội đồng bảo vệ.

## Kiểm tra trùng nội dung bài nộp (đạo văn) {student_thesis faculty_submissions}
Mỗi lần nộp, hệ thống tự kiểm tra trùng trong khoảng nửa phút, trang tự cập nhật khi xong. Hai chỉ số: (1) Trùng nguyên văn: cắt bài thành cụm 8 từ liên tiếp, lấy dấu vân tay theo thuật toán winnowing (thuật toán của MOSS), tìm trong kho toàn văn đồ án khoá trước và bài nộp của sinh viên khác; % = số từ của bài nằm trong đoạn chép y nguyên (khoảng 23 từ liên tiếp trở lên) chia tổng số từ. Không tính phần Tài liệu tham khảo và các câu mẫu có ở từ 5% đồ án trở lên (lời cam đoan, mẫu bìa). (2) Diễn đạt lại: chia bài thành đoạn 60 từ, dùng mô hình Sentence-BERT (cùng mô hình gợi ý M4) so với đoạn của các đồ án gần nhất; độ giống từ 88% mà không trùng nguyên văn được tính là đoạn viết lại câu chữ nhưng giữ ý. Báo cáo chỉ rõ nguồn trùng và đặt đoạn của bài cạnh đoạn nguồn. Ngưỡng cảnh báo 30%: từ 30% trở lên thì giảng viên hướng dẫn nhận email cảnh báo, và muốn duyệt vẫn phải ghi nhận xét giải thích. Sinh viên, giảng viên hướng dẫn, thành viên hội đồng và Khoa xem được báo cáo; Khoa lọc được danh sách "Trùng từ 30%" ở mục Bài nộp và xuất Excel.

## Hội đồng bảo vệ và lịch bảo vệ {council_list my_councils student_thesis}
Khoa (hoặc người được cấp quyền Hội đồng) lập hội đồng ở mục "Hội đồng bảo vệ": tên, phòng, ngày, giờ bắt đầu, số phút mỗi sinh viên; thành phần gồm 1 Chủ tịch, 1 Thư ký, 1 Phản biện và các Uỷ viên (ít nhất 3 người, mỗi người một vai trò). Chỉ sinh viên có bài đã được giảng viên hướng dẫn duyệt mới được xếp. Nút "Tự xếp" chia đều sinh viên vào các hội đồng và không bao giờ xếp sinh viên vào hội đồng có giảng viên hướng dẫn của chính sinh viên đó. Trước khi "Gửi lịch bảo vệ", hệ thống chặn nếu hội đồng thiếu thành phần hoặc có giảng viên trùng giờ ở hội đồng khác cùng buổi. Gửi lịch thì sinh viên và thành viên nhận email; sinh viên xem phòng, giờ bảo vệ (giờ bắt đầu cộng thứ tự nhân số phút) ở mục "Nộp bài, bảo vệ".

## Chấm điểm bảo vệ và điểm hội đồng {my_councils council_list student_thesis}
Thành viên hội đồng chấm ở mục "Hội đồng của tôi" sau khi Khoa gửi lịch: mỗi sinh viên một điểm thang 10 (một chữ số thập phân) và nhận xét. Giảng viên hướng dẫn không chấm sinh viên mình hướng dẫn. Khoa "Chốt điểm" khi mọi thành viên đã chấm đủ; điểm hội đồng = trung bình điểm các thành viên được chấm, làm tròn 0,1. Sau khi chốt, sinh viên nhận email và xem điểm ở mục "Nộp bài, bảo vệ"; điểm không sửa được nữa. Khoa xuất bảng điểm Excel của từng hội đồng.

## Tài liệu tham khảo {reference_list}
Mục "Tài liệu tham khảo" mọi người đều xem, tìm theo tên, tác giả, lọc theo lĩnh vực và loại (sách, bài báo, trang web, đồ án mẫu). Khoa và giảng viên thêm tài liệu (liên kết hoặc tệp PDF, DOCX, PPTX, ZIP tối đa 30 MB); giảng viên sửa, xoá tài liệu mình thêm, Khoa sửa được tất cả. Trang chi tiết đề tài hiện các tài liệu cùng lĩnh vực với đề tài.

## Quản lý người dùng, phân quyền, danh mục {user_list group_list catalog_manage}
Khoa quản lý tài khoản ở mục "Người dùng": tìm, lọc theo vai trò và trạng thái, thêm tài khoản (sinh viên cần mã sinh viên, chuyên ngành, GPA; giảng viên có bộ môn, học vị, chỉ tiêu), sửa, khoá hoặc mở khoá, đặt lại mật khẩu, xoá tài khoản chưa có dữ liệu (đã có nguyện vọng, phân công, đề tài thì chỉ khoá), xuất Excel. Mục "Phân quyền": tài khoản Khoa có mọi quyền; Khoa tạo nhóm quyền (ví dụ Thư ký hội đồng, Giáo vụ) gồm các quyền Phân công, Nhập dữ liệu, Thống kê, Bài nộp, Hội đồng, Tài liệu, Danh mục, Người dùng rồi thêm giảng viên vào nhóm; menu của người đó hiện thêm các mục tương ứng. Quyền Phân quyền chỉ tài khoản Khoa giữ. Mục "Danh mục": thêm, sửa lĩnh vực, kỹ năng, chuyên ngành, môn học; mục đang được dùng (bởi đề tài, sinh viên, giảng viên…) thì không xoá được, chỉ đổi tên.

## Xuất Excel {faculty_statistics allocation_dashboard faculty_submissions}
Các trang có nút "Xuất Excel": Thống kê (tổng quan đăng ký, đề tài nhiều NV1, lĩnh vực, tải giảng viên, so sánh ILP và Greedy), Phân công (kết quả từng sinh viên), Bài nộp (trạng thái và % trùng), Hội đồng (bảng điểm), Người dùng.

## Tiến độ đồ án và mốc báo cáo {student_progress lecturer_advisees faculty_progress}
Sau khi có đề tài chính thức, sinh viên báo cáo tiến độ ở mục "Tiến độ đồ án": chọn mốc (hoặc "cập nhật thường"), ghi mức hoàn thành (%), đã làm được gì, kế hoạch tiếp theo, khó khăn cần hỗ trợ, kèm tệp PDF/DOCX/ZIP nếu có. Giảng viên hướng dẫn nhận email, xem ở mục "Hướng dẫn đồ án" → bấm tên sinh viên, nhận xét "Đạt" hoặc "Cần bổ sung" (bắt buộc ghi nhận xét). Khoa đặt mốc cho từng đợt ở mục "Tiến độ đồ án" của Khoa (có nút thêm 3 mốc mẫu: Đề cương, Báo cáo giữa kỳ, Bản nháp báo cáo), xem bảng tiến độ toàn khoa và xuất Excel. Mỗi mốc có trạng thái: Đạt, Chờ nhận xét, Cần bổ sung, Quá hạn, Chưa đến hạn. Hệ thống nhắc qua email khi còn 3 ngày tới hạn mà chưa báo cáo, và báo cả sinh viên lẫn giảng viên khi quá hạn (mỗi lời nhắc gửi một lần).

## Bảo lưu đồ án {faculty_submissions}
Khoa bảo lưu đồ án của sinh viên (ốm, đi nghĩa vụ, hoàn cảnh riêng…) ở trang hồ sơ đồ án của sinh viên đó, bắt buộc ghi lý do. Trong thời gian bảo lưu, sinh viên không nộp bài, không báo cáo tiến độ, không được xếp hội đồng; sinh viên nhận email. Khoa bấm "Huỷ bảo lưu" để sinh viên làm tiếp. Sinh viên đã có trong hội đồng phải được bỏ khỏi hội đồng trước khi bảo lưu.

## Điểm hướng dẫn, điểm hội đồng, điểm tổng kết {student_thesis council_list}
Khoa đặt "Trọng số điểm GVHD (%)" ở đợt (0 = chỉ tính điểm hội đồng). Khi đợt có trọng số, giảng viên hướng dẫn phải nhập điểm hướng dẫn (0–10) lúc duyệt bài. Điểm hội đồng = trung bình điểm các thành viên được chấm. Điểm tổng kết = trọng số × điểm hướng dẫn + phần còn lại × điểm hội đồng, làm tròn 0,1. Ví dụ trọng số 30%, điểm hướng dẫn 8,0, điểm hội đồng 9,0 thì điểm tổng kết 8,7. Xếp loại trong thống kê: Xuất sắc từ 9, Giỏi từ 8, Khá từ 7, Trung bình từ 5, dưới 5 không đạt.

## Chi tiết đợt và thống kê sau phân công {faculty_statistics}
Khoa bấm "Chi tiết" ở danh sách đợt (trang chủ Khoa) để xem 3 danh sách của đợt: sinh viên (số nguyện vọng, điều kiện, đề tài được xếp, tình trạng bài nộp), giảng viên (đề tài đang mở, nguyện vọng nhận được, đã đồng ý, sinh viên được xếp, chỉ tiêu), đề tài (số NV1, tổng nguyện vọng, sinh viên được xếp), xuất Excel 3 sheet. Trang Thống kê có thêm phần "Sau phân công": số bài đã duyệt, chờ duyệt, chưa nộp, bảo lưu, tỉ lệ trùng trung bình, điểm tổng kết trung bình, phân bố xếp loại và số bài từng giảng viên đã duyệt.

## Đưa bài nộp vào tài liệu tham khảo, kho so trùng {reference_list}
Bài đã được duyệt có thể được Khoa đưa vào mục Tài liệu tham khảo (nút "Đưa vào tài liệu tham khảo" ở trang bài nộp) để khoá sau tham khảo. Mọi tài liệu tham khảo có tệp PDF hoặc DOCX cũng được dùng làm kho so sánh khi kiểm tra trùng, cùng với kho toàn văn đồ án khoá trước và bài nộp của sinh viên khác. Khi bài trùng từ 30%, cả giảng viên hướng dẫn và sinh viên đều nhận email.

## Phân quyền riêng từng người {user_list group_list}
Ngoài nhóm quyền, Khoa có thể cấp quyền riêng cho một người ở trang sửa người dùng, mục "Quyền riêng (ngoài nhóm)". Quyền của một người = quyền của các nhóm chứa người đó cộng quyền riêng.

## Đăng ký giảng viên hướng dẫn trước {student_advisors lecturer_advisor_requests student_preferences}
Khoa bật theo từng đợt ở form đợt, mục "Quy trình đăng ký": "Sinh viên đăng ký GVHD trước khi chọn đề tài". Đợt bật chế độ này thì sinh viên vào mục "Đăng ký GVHD", xin tối đa 3 giảng viên theo thứ tự, kèm lời nhắn; được rút đăng ký đang chờ. Giảng viên nhận email, vào mục "SV xin hướng dẫn" để Đồng ý hoặc Từ chối (bắt buộc ghi lý do). Giảng viên đồng ý thì sinh viên mới chọn được nguyện vọng trong các đề tài của giảng viên đó, hoặc đề xuất đề tài riêng với giảng viên đó. Đồng ý không phải giữ chỗ: cuối đợt Khoa vẫn chạy phân công tối ưu, mỗi sinh viên một đề tài, không giảng viên nào vượt chỉ tiêu; được nhiều giảng viên đồng ý thì có nhiều đề tài để chọn hơn. Đợt không bật chế độ này thì sinh viên chọn thẳng đề tài như bình thường.

## Tuỳ biến menu {menu_manage group_list}
Tài khoản Khoa vào "Phân quyền" → "Tuỳ biến menu" để đổi tên mục menu, đổi thứ tự (số nhỏ đứng trước) và ẩn mục. Ẩn chỉ bỏ khỏi menu, không thu quyền; ai thấy mục nào vẫn theo vai trò và nhóm quyền. Mục Tổng quan và Phân quyền luôn hiện. Nút "Về mặc định" bỏ mọi thay đổi.

## Thông báo đẩy về điện thoại {password_change pwa_install}
Ngoài email, hệ thống báo thẳng về điện thoại (GV duyệt, nhắc hạn mốc, lịch bảo vệ, kết quả…). Cách bật: vào "Cài đặt" → "Bật thông báo" → cho phép. iPhone: cần iOS 16.4 trở lên, phải cài app vào màn hình chính (Safari → Chia sẻ → Thêm vào MH chính) rồi mở từ biểu tượng app mới bật được. Android và máy tính: bật ngay trên Chrome, Edge, Firefox. Nút "Gửi thử" để kiểm tra, "Tắt trên máy này" để thôi nhận.

## Cảnh báo sớm sinh viên có nguy cơ trễ {lecturer_advisees faculty_progress student_progress}
Hệ thống tự đánh giá mỗi sinh viên đang làm đồ án: Nguy cơ cao, Cần theo dõi hoặc Đúng kế hoạch, kèm lý do. Căn cứ: dự báo ngày hoàn thành theo tốc độ tăng % ở các lần báo cáo tiến độ (so với hạn nộp báo cáo), % tự báo so với % kế hoạch theo thời gian đã trôi, mốc quá hạn, báo cáo bị yêu cầu bổ sung, lâu không báo cáo (hơn 21 ngày), bài nộp trùng cao. GV xem cột "Cảnh báo sớm" ở mục Hướng dẫn đồ án; Khoa lọc "Nguy cơ cao" ở mục Tiến độ đồ án và xuất Excel; sinh viên thấy cảnh báo ở trang Tiến độ đồ án. Mỗi sáng, sinh viên nguy cơ cao được báo cho GVHD và chính sinh viên (email và thông báo điện thoại), mỗi tuần tối đa một lần.

## AI chấm sơ bộ bài nộp {lecturer_advisees faculty_submissions}
Sau khi kiểm tra trùng xong, AI đọc báo cáo (đã che tên, mã sinh viên, tên GVHD) và chấm sơ bộ 5 tiêu chí: Đặt vấn đề, mục tiêu, phạm vi (15%); Cơ sở lý thuyết, công nghệ (15%); Phân tích, thiết kế hệ thống (25%); Cài đặt, thử nghiệm, kết quả (30%); Trình bày, tài liệu tham khảo (15%). Kèm kiểm tra hình thức: số trang (từ 40), độ dài (từ 8.000 chữ), số chương (từ 3), có Kết luận, số tài liệu tham khảo (từ 10), tỉ lệ trùng. Giảng viên xem ở trang bài nộp: điểm gợi ý, nhận xét từng tiêu chí, điểm mạnh, việc cần sửa; bấm "Dùng nhận xét AI gợi ý" để điền vào ô nhận xét rồi tự sửa; bấm "Chấm lại" để chấm lại. Đây chỉ là gợi ý, điểm chính thức do giảng viên và hội đồng quyết định. Sinh viên không xem được phần AI chấm.

## Sao lưu dữ liệu {backups}
Hệ thống tự sao lưu CSDL mỗi đêm lúc 2:00, Chủ nhật sao lưu thêm tệp tải lên (bài nộp, tiến độ, tài liệu); giữ 14 bản mới nhất mỗi loại; bản sao được kiểm tra toàn vẹn trước khi lưu. Tài khoản Quản trị hệ thống vào mục "Sao lưu" để xem, tải về, bấm "Sao lưu ngay". Khôi phục: tắt máy chủ web, chạy lệnh khoi_phuc với tệp sao lưu kèm --dong-y; CSDL đang dùng được giữ lại trước khi ghi đè.

## Quản trị hệ thống làm gì {system_overview system_accounts system_log backups}
Quản trị hệ thống là vai riêng, chỉ lo phần hệ thống: tạo, sửa, khoá, mở khoá, đặt lại mật khẩu tài khoản Khoa (trang Tài khoản Khoa); xem Tổng quan hệ thống (số tài khoản theo vai, số tài khoản đang khoá, chưa từng đăng nhập, lần sao lưu gần nhất, nhật ký mới nhất); tra cứu Nhật ký hoạt động (lọc theo người, loại việc, khoảng ngày, xuất Excel); sao lưu dữ liệu; mở trang Quản trị kỹ thuật. Quản trị hệ thống không vào phân công, điểm, bài nộp, hội đồng. Khoa giữ mọi việc chuyên môn và chỉ tạo, sửa được tài khoản Sinh viên, Giảng viên.
