# Thiết kế cơ sở dữ liệu

Sinh tự động từ `models.py` bằng `python docs/tao_csdl.py > docs/CSDL.md`. 
37 bảng nghiệp vụ trong 7 ứng dụng (tài khoản dùng `accounts.User`).

## Sơ đồ quan hệ

```mermaid
erDiagram
    PushSubscription }o--|| User : "user"
    Skill }o--|| Field : "field"
    Course }o--|| Field : "field"
    Student ||--|| User : "user"
    Student }o--|| Major : "major"
    StudentSkill }o--|| Student : "student"
    StudentSkill }o--|| Skill : "skill"
    StudentInterest }o--|| Student : "student"
    StudentInterest }o--|| Field : "field"
    StudentCourseResult }o--|| Student : "student"
    StudentCourseResult }o--|| Course : "course"
    Lecturer ||--|| User : "user"
    Lecturer }o--o{ Field : "fields"
    Topic }o--|| Lecturer : "lecturer"
    Topic }o--|| Student : "proposed_by"
    Topic }o--o{ Field : "fields"
    TopicSkill }o--|| Topic : "topic"
    TopicSkill }o--|| Skill : "skill"
    TopicPrerequisite }o--|| Topic : "topic"
    TopicPrerequisite }o--|| Course : "course"
    Preference }o--|| Student : "student"
    Preference }o--|| Topic : "topic"
    Preference }o--|| RegistrationPeriod : "period"
    AdvisorRequest }o--|| Student : "student"
    AdvisorRequest }o--|| Lecturer : "lecturer"
    AdvisorRequest }o--|| RegistrationPeriod : "period"
    Reference }o--|| User : "created_by"
    Reference }o--o{ Field : "fields"
    AuditLog }o--|| User : "user"
    Recommendation }o--|| Student : "student"
    Recommendation }o--|| Topic : "topic"
    LLMScore }o--|| Student : "student"
    LLMScore }o--|| Topic : "topic"
    RecommendationRating }o--|| Student : "student"
    RecommendationRating }o--|| Topic : "topic"
    Allocation }o--|| RegistrationPeriod : "period"
    Allocation }o--|| Student : "student"
    Allocation }o--|| Topic : "topic"
    Submission }o--|| Allocation : "allocation"
    Council }o--|| RegistrationPeriod : "period"
    CouncilMember }o--|| Council : "council"
    CouncilMember }o--|| Lecturer : "lecturer"
    Defense }o--|| Council : "council"
    Defense ||--|| Allocation : "allocation"
    Grade }o--|| Defense : "defense"
    Grade }o--|| CouncilMember : "member"
    Milestone }o--|| RegistrationPeriod : "period"
    ProgressReport }o--|| Allocation : "allocation"
    ProgressReport }o--|| Milestone : "milestone"
    Deferral ||--|| Allocation : "allocation"
    SusResponse ||--|| User : "user"
    ChatLog }o--|| User : "user"
```

## accounts — Accounts

### User (user) — bảng `accounts_user`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `password` Mật khẩu | Char | có |  |
| `last_login` Lần cuối đăng nhập | DateTime |  |  |
| `is_superuser` trạng thái superuser | Boolean | có |  |
| `username` Tên đăng nhập | Char | có | duy nhất |
| `first_name` Tên | Char |  |  |
| `last_name` Họ | Char |  |  |
| `email` địa chỉ email | Char |  |  |
| `is_staff` tình trạng nhân viên | Boolean | có |  |
| `is_active` Kích hoạt | Boolean | có |  |
| `date_joined` Ngày tham gia | DateTime | có |  |
| `role` Vai trò | Char | có | STUDENT, LECTURER, ADMIN, SYSADMIN |
| `groups` Các nhóm | N-N |  | → Group |
| `user_permissions` quyền của người sử dụng | N-N |  | → Permission |

### PushSubscription (Thiết bị nhận thông báo) — bảng `accounts_pushsubscription`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `user`  | FK | có | → User |
| `endpoint`  | Char | có | duy nhất |
| `p256dh`  | Char | có |  |
| `auth`  | Char | có |  |
| `user_agent`  | Char |  |  |
| `created_at`  | DateTime |  |  |

### MenuOverride (Tuỳ biến menu) — bảng `accounts_menuoverride`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `key`  | Char | có | duy nhất |
| `label` Tên hiển thị | Char |  |  |
| `order` Thứ tự | SmallInteger |  |  |
| `hidden` Ẩn | Boolean | có |  |

## catalog — Catalog

### Major (Chuyên ngành) — bảng `catalog_major`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `name` Chuyên ngành | Char | có | duy nhất |

### Field (Lĩnh vực) — bảng `catalog_field`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `name` Lĩnh vực | Char | có | duy nhất |

### Skill (Kỹ năng) — bảng `catalog_skill`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `name` Kỹ năng | Char | có | duy nhất |
| `field` Thuộc lĩnh vực | FK |  | → Field |

### Course (Môn học) — bảng `catalog_course`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `code` Mã môn | Char | có | duy nhất |
| `name` Tên môn | Char | có |  |
| `field` Lĩnh vực | FK |  | → Field |

### Student (Sinh viên) — bảng `catalog_student`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `user`  | 1-1 | có | → User; duy nhất |
| `student_code` Mã sinh viên | Char | có | duy nhất |
| `major` Chuyên ngành | FK | có | → Major |
| `gpa` GPA (thang 4) | Decimal | có |  |
| `about` Tự giới thiệu, kinh nghiệm, định hướng nghề | Text |  |  |
| `phone` Số điện thoại | Char |  |  |
| `failed_courses` Số môn còn nợ | PositiveSmallInteger | có |  |
| `tuition_owed` Học phí còn nợ (đồng) | PositiveInteger | có |  |
| `profile_version`  | PositiveInteger | có |  |

### StudentSkill (Kỹ năng sinh viên) — bảng `catalog_studentskill`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `student`  | FK | có | → Student |
| `skill`  | FK | có | → Skill |
| `level` Mức (1–5) | PositiveSmallInteger | có |  |

### StudentInterest (Lĩnh vực quan tâm) — bảng `catalog_studentinterest`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `student`  | FK | có | → Student |
| `field`  | FK | có | → Field |
| `level` Mức quan tâm (1–3) | PositiveSmallInteger | có |  |

### StudentCourseResult (Điểm môn học) — bảng `catalog_studentcourseresult`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `student`  | FK | có | → Student |
| `course`  | FK | có | → Course |
| `score` Điểm (thang 10) | Decimal | có |  |

### Lecturer (Giảng viên) — bảng `catalog_lecturer`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `user`  | 1-1 | có | → User; duy nhất |
| `department` Bộ môn | Char |  |  |
| `max_students` Chỉ tiêu hướng dẫn tối đa | PositiveSmallInteger | có |  |
| `academic_title` Học hàm, học vị | Char |  |  |
| `phone` Số điện thoại | Char |  |  |
| `bio` Giới thiệu | Text |  |  |
| `keywords` Từ khoá nghiên cứu | Char |  |  |
| `fields` Lĩnh vực chuyên môn | N-N |  | → Field |

### Topic (Đề tài) — bảng `catalog_topic`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `lecturer` Giảng viên | FK | có | → Lecturer |
| `code` Mã đề tài | Char |  | duy nhất |
| `title` Tên đề tài | Char | có |  |
| `description` Mô tả | Text | có |  |
| `objectives` Mục tiêu | Text |  |  |
| `technologies` Công nghệ gợi ý | Char |  |  |
| `review_note` Ghi chú xét duyệt | Text |  |  |
| `difficulty` Độ khó | PositiveSmallInteger | có | 1, 2, 3 |
| `min_gpa` GPA tối thiểu | Decimal | có |  |
| `capacity` Số sinh viên tối đa | PositiveSmallInteger | có |  |
| `status` Trạng thái | Char | có | DRAFT, OPEN, CLOSED |
| `version`  | PositiveInteger | có |  |
| `proposed_by` Sinh viên đề xuất | FK |  | → Student |
| `fields` Lĩnh vực | N-N |  | → Field |

### TopicSkill (Kỹ năng yêu cầu) — bảng `catalog_topicskill`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `topic`  | FK | có | → Topic |
| `skill`  | FK | có | → Skill |
| `required_level` Mức yêu cầu (1–5) | PositiveSmallInteger | có |  |
| `weight` Trọng số | Float | có |  |
| `is_mandatory` Bắt buộc | Boolean | có |  |

### TopicPrerequisite (Môn tiên quyết) — bảng `catalog_topicprerequisite`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `topic`  | FK | có | → Topic |
| `course`  | FK | có | → Course |
| `min_score` Điểm tối thiểu | Decimal | có |  |

### RegistrationPeriod (Đợt đăng ký) — bảng `catalog_registrationperiod`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `name` Tên đợt | Char | có |  |
| `start_at` Bắt đầu | DateTime | có |  |
| `end_at` Kết thúc | DateTime | có |  |
| `status` Trạng thái | Char | có | OPEN, CLOSED, OPTIMIZED, PUBLISHED |
| `min_gpa` GPA tối thiểu | Decimal | có |  |
| `max_failed_courses` Số môn nợ tối đa | PositiveSmallInteger |  |  |
| `require_tuition_paid` Phải hoàn thành học phí | Boolean | có |  |
| `submit_deadline` Hạn nộp báo cáo đồ án | DateTime |  |  |
| `advisor_weight` Trọng số điểm GVHD (%) | PositiveSmallInteger | có |  |
| `advisor_first` Sinh viên đăng ký GVHD trước khi chọn đề tài | Boolean | có |  |

### Preference (Nguyện vọng) — bảng `catalog_preference`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `student`  | FK | có | → Student |
| `topic`  | FK | có | → Topic |
| `period`  | FK | có | → RegistrationPeriod |
| `rank` Nguyện vọng | PositiveSmallInteger | có |  |
| `status` Trạng thái | Char | có | PENDING, ACCEPTED, REJECTED |
| `reject_reason` Lý do từ chối | Text |  |  |
| `lecturer_note` Nhận xét giảng viên | Text |  |  |
| `submitted` Đã nộp chính thức | Boolean | có |  |
| `submitted_at` Thời điểm nộp | DateTime |  |  |
| `created_at`  | DateTime |  |  |

### AdvisorRequest (Đăng ký GVHD) — bảng `catalog_advisorrequest`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `student`  | FK | có | → Student |
| `lecturer`  | FK | có | → Lecturer |
| `period`  | FK | có | → RegistrationPeriod |
| `rank` Thứ tự | PositiveSmallInteger | có |  |
| `message` Lời nhắn cho giảng viên | Text |  |  |
| `status` Trạng thái | Char | có | PENDING, ACCEPTED, REJECTED |
| `reject_reason` Lý do từ chối | Text |  |  |
| `created_at`  | DateTime |  |  |
| `decided_at`  | DateTime |  |  |

Ràng buộc `uniq_advisor_request`: UniqueConstraint ('student', 'period', 'lecturer')

Ràng buộc `uniq_advisor_request_rank`: UniqueConstraint ('student', 'period', 'rank')

### ArchivedTopic (Đề tài khoá trước) — bảng `catalog_archivedtopic`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `title` Tên đề tài | Char | có |  |
| `description` Mô tả | Text | có |  |
| `technologies` Công nghệ đã dùng | Char |  |  |
| `year` Năm học | PositiveInteger | có |  |
| `lecturer_name` Giảng viên hướng dẫn | Char |  |  |
| `result_note` Kết quả/ghi chú | Char |  |  |
| `future_work` Hướng phát triển khoá trước đề xuất | Text |  |  |

### Reference (Tài liệu tham khảo) — bảng `catalog_reference`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `title` Tên tài liệu | Char | có |  |
| `authors` Tác giả | Char |  |  |
| `year` Năm | PositiveSmallInteger |  |  |
| `kind` Loại | Char | có | BOOK, PAPER, WEB, THESIS, OTHER |
| `url` Liên kết | Char |  |  |
| `file` Tệp đính kèm | File |  |  |
| `note` Tóm tắt, ghi chú | Text |  |  |
| `created_by`  | FK |  | → User |
| `created_at`  | DateTime |  |  |
| `fields` Lĩnh vực | N-N |  | → Field |

### AuditLog (Nhật ký thay đổi) — bảng `catalog_auditlog`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `user`  | FK |  | → User |
| `action`  | Char | có |  |
| `entity`  | Char | có |  |
| `entity_id`  | Char | có |  |
| `detail`  | JSON |  |  |
| `at`  | DateTime |  |  |

## recommend — Recommend

### WeightSet (Bộ trọng số) — bảng `recommend_weightset`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `name` Tên bộ trọng số | Char | có | duy nhất |
| `weights` Trọng số (JSON) | JSON | có |  |
| `matrix` Ma trận so sánh cặp (JSON) | JSON | có |  |
| `cr` Tỷ số nhất quán (CR) | Float | có |  |
| `is_active` Đang sử dụng | Boolean | có |  |
| `created_at` Thời điểm tạo | DateTime |  |  |

### Recommendation (Kết quả gợi ý) — bảng `recommend_recommendation`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `student`  | FK | có | → Student |
| `topic`  | FK | có | → Topic |
| `m1_skill` M1 kỹ năng | Float | có |  |
| `m3_field` M3 lĩnh vực | Float | có |  |
| `m4_semantic` M4 ngữ nghĩa | Float |  |  |
| `m5_llm` M5 LLM | Float |  |  |
| `final_score` Điểm cuối | Float | có |  |
| `rank` Thứ hạng | PositiveSmallInteger |  |  |
| `reason` Lý do | Text |  |  |
| `weights_version`  | Char | có |  |
| `model_version`  | Char | có |  |
| `created_at`  | DateTime |  |  |

### LLMScore (Điểm LLM (cache)) — bảng `recommend_llmscore`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `cache_key`  | Char | có | duy nhất |
| `student`  | FK | có | → Student |
| `topic`  | FK | có | → Topic |
| `score_json`  | JSON | có |  |
| `model`  | Char | có |  |
| `prompt_version`  | Char | có |  |
| `created_at`  | DateTime |  |  |

### RecommendationRating (Đánh giá gợi ý (nhãn thật)) — bảng `recommend_recommendationrating`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `student`  | FK | có | → Student |
| `topic`  | FK | có | → Topic |
| `stars` Số sao | PositiveSmallInteger | có |  |
| `rank_shown` Thứ hạng lúc chấm | PositiveSmallInteger |  |  |
| `score_shown` Điểm phù hợp lúc chấm | Float |  |  |
| `model_version` Phiên bản mô hình | Char |  |  |
| `created_at`  | DateTime |  |  |
| `updated_at`  | DateTime |  |  |

## allocate — Allocate

### Allocation (Kết quả phân công) — bảng `allocate_allocation`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `period`  | FK | có | → RegistrationPeriod |
| `student`  | FK | có | → Student |
| `topic`  | FK |  | → Topic |
| `preference_rank` Đạt nguyện vọng | PositiveSmallInteger |  |  |
| `match_score` Điểm phù hợp | Float |  |  |
| `status`  | Char | có | DRAFT, OFFICIAL |
| `source`  | Char | có | ILP, GREEDY, MANUAL |
| `created_at`  | DateTime |  |  |

## thesis — Thực hiện và bảo vệ đồ án

### Submission (Bài nộp) — bảng `thesis_submission`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `allocation`  | FK | có | → Allocation |
| `version` Lần nộp | PositiveSmallInteger | có |  |
| `report` Báo cáo (PDF) | File | có |  |
| `slides` Slide trình bày | File |  |  |
| `source` Mã nguồn (.zip) | File |  |  |
| `source_url` Liên kết mã nguồn | Char |  |  |
| `note` Ghi chú gửi giảng viên | Text |  |  |
| `status` Trạng thái | Char | có | PENDING, APPROVED, REJECTED |
| `lecturer_comment` Nhận xét của GVHD | Text |  |  |
| `advisor_score` Điểm hướng dẫn | Decimal |  |  |
| `reviewed_at`  | DateTime |  |  |
| `created_at` Thời điểm nộp | DateTime |  |  |
| `check_status`  | Char | có | WAITING, RUNNING, DONE, ERROR |
| `check_started_at`  | DateTime |  |  |
| `similarity` Trùng nguyên văn (%) | Float |  |  |
| `paraphrase` Diễn đạt lại (%) | Float |  |  |
| `check_report`  | JSON |  |  |
| `ai_review` AI chấm sơ bộ | JSON |  |  |

### Council (Hội đồng bảo vệ) — bảng `thesis_council`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `period`  | FK | có | → RegistrationPeriod |
| `name` Tên hội đồng | Char | có |  |
| `room` Phòng | Char | có |  |
| `date` Ngày bảo vệ | Date | có |  |
| `start_time` Giờ bắt đầu | Time | có |  |
| `minutes_per_student` Số phút mỗi sinh viên | PositiveSmallInteger | có |  |
| `published_at` Đã gửi lịch lúc | DateTime |  |  |
| `locked_at` Đã chốt điểm lúc | DateTime |  |  |

### CouncilMember (Thành viên hội đồng) — bảng `thesis_councilmember`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `council`  | FK | có | → Council |
| `lecturer`  | FK | có | → Lecturer |
| `role` Vai trò | Char | có | CHAIR, SECRETARY, REVIEWER, MEMBER |

### Defense (Lịch bảo vệ) — bảng `thesis_defense`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `council`  | FK | có | → Council |
| `allocation`  | 1-1 | có | → Allocation; duy nhất |
| `order` Thứ tự | PositiveSmallInteger | có |  |
| `final_score` Điểm hội đồng | Decimal |  |  |
| `total_score` Điểm tổng kết | Decimal |  |  |

### Grade (Điểm thành viên hội đồng) — bảng `thesis_grade`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `defense`  | FK | có | → Defense |
| `member`  | FK | có | → CouncilMember |
| `score` Điểm | Decimal | có |  |
| `comment` Nhận xét | Text |  |  |
| `updated_at`  | DateTime |  |  |

### Milestone (Mốc tiến độ) — bảng `thesis_milestone`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `period`  | FK | có | → RegistrationPeriod |
| `title` Tên mốc | Char | có |  |
| `description` Yêu cầu | Text |  |  |
| `due_at` Hạn | DateTime | có |  |

### ProgressReport (Báo cáo tiến độ) — bảng `thesis_progressreport`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `allocation`  | FK | có | → Allocation |
| `milestone` Mốc | FK |  | → Milestone |
| `done` Đã làm được | Text | có |  |
| `next_plan` Kế hoạch tiếp theo | Text |  |  |
| `issues` Khó khăn, cần hỗ trợ | Text |  |  |
| `percent` Mức hoàn thành (%) | PositiveSmallInteger | có |  |
| `file` Tệp kèm (PDF, DOCX, ZIP) | File |  |  |
| `created_at`  | DateTime |  |  |
| `review` Đánh giá | Char | có | PENDING, OK, REVISE |
| `lecturer_comment` Nhận xét của GVHD | Text |  |  |
| `reviewed_at`  | DateTime |  |  |

### Deferral (Bảo lưu đồ án) — bảng `thesis_deferral`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `allocation`  | 1-1 | có | → Allocation; duy nhất |
| `reason` Lý do bảo lưu | Text | có |  |
| `created_at`  | DateTime |  |  |

## reports — Reports

### GopY (Góp ý) — bảng `reports_gopy`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `created_at`  | DateTime |  |  |
| `ten` Người góp ý | Char |  |  |
| `noi_dung` Đánh giá, quyết định và góp ý | JSON | có |  |

### SusResponse (Phiếu SUS) — bảng `reports_susresponse`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `user`  | 1-1 | có | → User; duy nhất |
| `role` Vai lúc điền | Char |  |  |
| `answers` 10 câu trả lời (1–5) | JSON | có |  |
| `score` Điểm SUS (0–100) | Float | có |  |
| `note` Góp ý thêm | Text |  |  |
| `created_at`  | DateTime |  |  |
| `updated_at`  | DateTime |  |  |

## assistant — Trợ lý ảo

### ChatLog (Nhật ký trợ lý ảo) — bảng `assistant_chatlog`

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| `id` ID | BigAuto |  | khoá chính |
| `user`  | FK |  | → User |
| `role` Vai trò | Char | có |  |
| `question` Câu hỏi | Text | có |  |
| `answer` Câu trả lời | Text | có |  |
| `sources` Nguồn đã trích | JSON | có |  |
| `mode` Chế độ | Char | có |  |
| `model` Mô hình | Char |  |  |
| `ms` Thời gian (ms) | PositiveInteger | có |  |
| `created_at`  | DateTime |  |  |

