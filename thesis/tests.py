"""Nộp bài, kiểm tra trùng, GVHD duyệt, hội đồng, chấm và chốt điểm."""

import random
import shutil
import tempfile
from datetime import date, time, timedelta
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from allocate.models import Allocation
from allocate.services import publish_allocations, run_allocation
from catalog.models import Lecturer, RegistrationPeriod

from . import plagiarism, services
from .models import Council, CouncilMember, Defense, Submission

VOCAB = [a + b for a in "bcdghklmnpqrstvx" for b in ("a", "e", "i", "o", "u", "an", "en", "inh", "ong", "uat")]


def words(n, seed):
    rnd = random.Random(seed)
    return " ".join(rnd.choice(VOCAB) for _ in range(n))


# mỗi lớp test một thư mục riêng: chạy --parallel thì các lớp ở tiến trình khác nhau, dùng chung thì lớp này dựng
# kho văn bản (build_corpus) hay xoá thư mục ngay lúc lớp kia đang so bài → độ trùng tụt dưới 99% (chập chờn, 17/12)
TMP_ENGINE, TMP_FLOW, TMP_DEFER = (tempfile.mkdtemp(prefix=f"dalv-media-{n}-") for n in ("engine", "flow", "defer"))


@override_settings(MEDIA_ROOT=TMP_ENGINE, RECOMMEND_SEMANTIC=False)
class PlagiarismEngineTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.common = "em xin cam đoan đây là công trình nghiên cứu của riêng em dưới sự hướng dẫn của thầy"
        cls.docs = [f"{cls.common}. {words(3000, s)}" for s in range(3)]
        plagiarism.build_corpus([(t, {"title": f"Đồ án {i}", "year": 2024}) for i, t in enumerate(cls.docs)])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TMP_ENGINE, ignore_errors=True)
        super().tearDownClass()

    def test_copied_passage_found_with_source_and_percent(self):
        copied = " ".join(self.docs[1].split()[500:800])
        text = f"{self.common}. {words(700, 99)} {copied} {words(1000, 98)}"
        res = plagiarism.check(text)
        self.assertAlmostEqual(res["similarity"], 300 / 2000 * 100, delta=1.5)
        top = res["report"]["sources"][0]
        self.assertEqual(top["title"], "Đồ án 1")
        self.assertTrue(top["passages"][0]["src"])
        self.assertEqual(len(res["report"]["sources"]), 1)  # câu cam đoan có ở mọi đồ án → không tính

    def test_original_text_scores_zero_and_references_ignored(self):
        refs = " ".join(self.docs[0].split()[100:600])
        res = plagiarism.check(f"{words(2000, 7)}\nTÀI LIỆU THAM KHẢO\n{refs}")
        self.assertEqual(res["similarity"], 0)

    def test_other_submissions_are_compared(self):
        mine = words(1500, 11)
        other = words(400, 12) + " " + " ".join(mine.split()[200:600]) + " " + words(400, 13)
        res = plagiarism.check(mine, others=[({"title": "Bài SV khác", "who": "x"}, other)])
        self.assertEqual(res["report"]["sources"][0]["kind"], "submission")
        self.assertGreater(res["similarity"], 20)

    def test_scanned_pdf_rejected(self):
        with self.assertRaises(ValueError):
            plagiarism.check("vài chữ")


def pdf(name="bao-cao.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 test", content_type="application/pdf")


@override_settings(
    MEDIA_ROOT=TMP_FLOW,
    RECOMMEND_SEMANTIC=False,
    RECOMMEND_LLM=False,
    THESIS_CHECK_BACKGROUND=False,
    PLAGIARISM_WARN=30,
)
class ThesisFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=8, lecturers=4, topics=8, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        run_allocation(cls.period, algorithm="GREEDY")
        publish_allocations(cls.period)
        cls.allocs = list(
            Allocation.objects.filter(topic__isnull=False).select_related("student__user", "topic__lecturer__user")
        )

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TMP_FLOW, ignore_errors=True)
        super().tearDownClass()

    def login(self, user):
        self.client.force_login(user)

    def submit(self, alloc, seed=1):
        self.login(alloc.student.user)
        with mock.patch.object(plagiarism, "extract_text", return_value=words(2000, seed)):
            return self.client.post(
                "/nop-bai/", {"report": pdf(), "source_url": "https://github.com/sv/doan", "note": "Em nộp bài"}
            )

    def test_submit_check_review_and_permissions(self):
        a, b = self.allocs[0], self.allocs[1]
        self.assertRedirects(self.submit(a), "/nop-bai/")
        sub = Submission.objects.get(allocation=a)
        self.assertEqual((sub.version, sub.check_status, sub.similarity), (1, "DONE", 0))
        # SV khác không xem được, GVHD xem được
        self.login(b.student.user)
        self.assertEqual(self.client.get(f"/bai-nop/{sub.pk}/").status_code, 403)
        self.assertEqual(self.client.get(f"/bai-nop/{sub.pk}/tep/bao-cao/").status_code, 403)
        self.login(a.topic.lecturer.user)
        self.assertEqual(self.client.get(f"/bai-nop/{sub.pk}/").status_code, 200)
        # yêu cầu sửa phải có nhận xét
        self.client.post(f"/bai-nop/{sub.pk}/", {"action": "yeu-cau-sua", "comment": ""})
        sub.refresh_from_db()
        self.assertEqual(sub.status, "PENDING")
        self.client.post(f"/bai-nop/{sub.pk}/", {"action": "yeu-cau-sua", "comment": "Bổ sung chương kiểm thử"})
        sub.refresh_from_db()
        self.assertEqual(sub.status, "REJECTED")
        # nộp lại → lần 2, GV duyệt → không nộp thêm được
        self.submit(a, seed=2)
        sub2 = Submission.objects.get(allocation=a, version=2)
        self.login(a.topic.lecturer.user)
        self.client.post(f"/bai-nop/{sub2.pk}/", {"action": "duyet", "comment": ""})
        sub2.refresh_from_db()
        self.assertEqual(sub2.status, "APPROVED")
        self.login(a.student.user)
        self.assertIsNone(self.client.get("/nop-bai/").context["form"])
        # GV không hướng dẫn SV này: không xem, không duyệt được
        self.login(Lecturer.objects.exclude(pk=a.topic.lecturer_id).first().user)
        self.assertEqual(self.client.post(f"/bai-nop/{sub2.pk}/", {"action": "duyet"}).status_code, 403)

    def test_copy_between_students_flagged_and_needs_reason(self):
        a, b = self.allocs[0], self.allocs[1]
        self.submit(a, seed=5)
        self.login(b.student.user)
        with mock.patch.object(plagiarism, "extract_text", return_value=words(2000, 5)):  # chép y nguyên bài của a
            self.client.post("/nop-bai/", {"report": pdf(), "source_url": "https://github.com/x/y"})
        sub = Submission.objects.get(allocation=b)
        self.assertGreaterEqual(sub.similarity, 99)
        self.login(b.topic.lecturer.user)
        self.client.post(f"/bai-nop/{sub.pk}/", {"action": "duyet", "comment": ""})
        sub.refresh_from_db()
        self.assertEqual(sub.status, "PENDING")  # trùng >= 30% phải ghi lý do

    def test_validation_deadline_and_no_allocation(self):
        a = self.allocs[0]
        self.login(a.student.user)
        resp = self.client.post(
            "/nop-bai/", {"report": SimpleUploadedFile("x.pdf", b"not a pdf"), "source_url": "https://g.com/a"}
        )
        self.assertFalse(Submission.objects.exists())
        self.assertTrue(resp.context["form"].errors)
        resp = self.client.post("/nop-bai/", {"report": pdf()})  # thiếu mã nguồn
        self.assertFalse(Submission.objects.exists())
        RegistrationPeriod.objects.update(submit_deadline=timezone.now() - timedelta(hours=1))
        self.assertIn("quá hạn", self.client.get("/nop-bai/").context["blocked"])
        unassigned = Allocation.objects.filter(topic__isnull=True).first()
        if unassigned:
            self.login(unassigned.student.user)
            self.assertIsNone(self.client.get("/nop-bai/").context["alloc"])

    def _approve_all(self):
        for a in self.allocs:
            Submission.objects.create(
                allocation=a, version=1, report="x.pdf", status="APPROVED", check_status="DONE", similarity=0
            )

    def test_council_auto_assign_publish_grade_lock(self):
        self._approve_all()
        lecs = list(Lecturer.objects.all()[:4])
        khoa = self.allocs[0].student.user.__class__.objects.get(username="khoa01")
        self.login(khoa)
        for n, (c1, c2, c3) in enumerate([(0, 1, 2), (1, 2, 3)], start=1):
            resp = self.client.post(
                f"/khoa/hoi-dong/them/?dot={self.period.pk}",
                {
                    "name": f"HĐ {n}",
                    "room": f"P20{n}",
                    "date": "2026-12-20",
                    "start_time": "07:30" if n == 1 else "13:30",
                    "minutes_per_student": 30,
                    "chair": lecs[c1].pk,
                    "secretary": lecs[c2].pk,
                    "reviewer": lecs[c3].pk,
                },
            )
            if resp.status_code != 302:
                self.fail(resp.context["form"].errors)
        placed, failed = services.auto_assign(self.period)
        self.assertEqual(placed + len(failed), len(self.allocs))
        for d in Defense.objects.select_related("allocation__topic", "council"):  # không xếp vào HĐ có GVHD của SV
            self.assertFalse(d.council.members.filter(lecturer_id=d.allocation.topic.lecturer_id).exists())
        c = Council.objects.filter(defenses__isnull=False).distinct().first()
        self.client.post(f"/khoa/hoi-dong/{c.pk}/", {"action": "gui-lich"})
        c.refresh_from_db()
        self.assertIsNotNone(c.published_at)
        # chưa chấm đủ → không chốt
        self.client.post(f"/khoa/hoi-dong/{c.pk}/", {"action": "chot-diem"})
        c.refresh_from_db()
        self.assertIsNone(c.locked_at)
        for i, m in enumerate(c.members.select_related("lecturer__user")):
            self.login(m.lecturer.user)
            data = {f"diem-{d.pk}": f"{7 + i},5" for d in c.defenses.all()}
            self.client.post(f"/hoi-dong-cua-toi/{c.pk}/", data)
        self.login(khoa)
        self.client.post(f"/khoa/hoi-dong/{c.pk}/", {"action": "chot-diem"})
        c.refresh_from_db()
        self.assertIsNotNone(c.locked_at)
        d = c.defenses.first()
        self.assertEqual(str(d.final_score), "8.5")  # (7,5 + 8,5 + 9,5) / 3
        self.login(d.allocation.student.user)
        self.assertEqual(self.client.get("/nop-bai/").context["defense"].final_score, d.final_score)
        resp = self.client.get(f"/khoa/hoi-dong/{c.pk}/?xuat=xlsx")
        self.assertEqual(resp.status_code, 403)  # SV không có quyền hội đồng
        self.login(khoa)
        self.assertEqual(
            self.client.get(f"/khoa/hoi-dong/{c.pk}/?xuat=xlsx")["Content-Type"][:28], "application/vnd.openxmlforma"
        )

    def test_room_clash_only_for_normalized_nonempty_room_and_overlapping_time(self):
        current = Council.objects.create(
            period=self.period, name="HĐ gốc", room=" P1 ", date=date(2026, 12, 20), start_time=time(7, 30)
        )
        services.add_defense(current, self.allocs[0])

        def room_reasons(name, room, start, allocation):
            other = Council.objects.create(
                period=self.period, name=name, room=room, date=current.date, start_time=start
            )
            services.add_defense(other, allocation)
            reasons = [reason for reason in services.publish_block_reasons(current) if reason.startswith("Phòng ")]
            other.delete()
            return reasons

        self.assertTrue(room_reasons("HĐ cùng phòng", "p1", time(7, 45), self.allocs[1]))
        self.assertFalse(room_reasons("HĐ khác giờ", "P1", time(8, 0), self.allocs[1]))
        self.assertFalse(room_reasons("HĐ khác phòng", "P2", time(7, 45), self.allocs[1]))
        self.assertFalse(room_reasons("HĐ phòng trống", "   ", time(7, 45), self.allocs[1]))

    def test_advisor_cannot_sit_with_own_student_and_time_clash(self):
        self._approve_all()
        a = self.allocs[0]
        adv = a.topic.lecturer
        others = [lec for lec in Lecturer.objects.exclude(pk=adv.pk)][:2]
        c = Council.objects.create(
            period=self.period, name="HĐ A", room="P1", date=date(2026, 12, 20), start_time=time(7, 30)
        )
        CouncilMember.objects.create(council=c, lecturer=adv, role="CHAIR")
        CouncilMember.objects.create(council=c, lecturer=others[0], role="SECRETARY")
        CouncilMember.objects.create(council=c, lecturer=others[1], role="REVIEWER")
        self.assertIn("GVHD", services.assign_block_reason(c, a))
        c2 = Council.objects.create(
            period=self.period, name="HĐ B", room="P2", date=date(2026, 12, 20), start_time=time(8, 0)
        )
        CouncilMember.objects.create(council=c2, lecturer=adv, role="CHAIR")
        CouncilMember.objects.create(council=c2, lecturer=others[0], role="SECRETARY")
        CouncilMember.objects.create(council=c2, lecturer=others[1], role="REVIEWER")
        services.add_defense(c, self.allocs[1])  # HĐ A kéo dài 7:30–8:30, HĐ B bắt đầu 8:00, cùng 3 giảng viên
        services.add_defense(c, self.allocs[2])
        why = services.publish_block_reasons(c2)
        self.assertTrue(any("trùng giờ" in w for w in why))


@override_settings(
    MEDIA_ROOT=TMP_DEFER,
    RECOMMEND_SEMANTIC=False,
    RECOMMEND_LLM=False,
    THESIS_CHECK_BACKGROUND=False,
    PLAGIARISM_WARN=30,
)
class ProgressScoreDeferralTests(TestCase):
    """Tiến độ theo mốc, nhắc mốc, bảo lưu, điểm hướng dẫn + điểm tổng kết, kho tài liệu trong so trùng."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=8, lecturers=4, topics=8, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        run_allocation(cls.period, algorithm="GREEDY")
        publish_allocations(cls.period)
        cls.allocs = list(
            Allocation.objects.filter(topic__isnull=False).select_related("student__user", "topic__lecturer__user")
        )
        cls.khoa = cls.allocs[0].student.user.__class__.objects.get(username="khoa01")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TMP_DEFER, ignore_errors=True)
        super().tearDownClass()

    def test_progress_report_review_and_milestone_states(self):
        from .models import Milestone, ProgressReport

        a = self.allocs[0]
        self.client.force_login(self.khoa)
        self.client.post(f"/khoa/tien-do/?dot={self.period.pk}", {"action": "mau"})
        self.assertEqual(Milestone.objects.filter(period=self.period).count(), 3)
        m = Milestone.objects.filter(period=self.period).first()
        Milestone.objects.filter(pk=m.pk).update(due_at=timezone.now() - timedelta(days=1))  # mốc đầu đã quá hạn
        self.assertEqual(services.milestone_rows(a)[0]["state"], "tre")
        self.client.force_login(a.student.user)
        resp = self.client.post("/tien-do/", {"milestone": m.pk, "percent": 30, "done": "Xong đề cương, ERD 12 bảng."})
        self.assertRedirects(resp, "/tien-do/")
        rep = ProgressReport.objects.get(allocation=a)
        self.assertEqual(services.milestone_rows(a)[0]["state"], "cho")
        # GV khác không nhận xét được; GVHD "cần bổ sung" phải có nhận xét
        other = Lecturer.objects.exclude(pk=a.topic.lecturer_id).first().user
        self.client.force_login(other)
        self.assertEqual(self.client.get(f"/do-an/{a.pk}/").status_code, 403)
        self.client.force_login(a.topic.lecturer.user)
        self.client.post(f"/do-an/{a.pk}/", {"action": "bo-sung", "report_id": rep.pk, "comment": ""})
        rep.refresh_from_db()
        self.assertEqual(rep.review, "PENDING")
        self.client.post(f"/do-an/{a.pk}/", {"action": "dat", "report_id": rep.pk, "comment": "Tốt"})
        rep.refresh_from_db()
        self.assertEqual((rep.review, services.milestone_rows(a)[0]["state"]), ("OK", "ok"))
        # Khoa xuất bảng tiến độ
        self.client.force_login(self.khoa)
        self.assertEqual(self.client.get(f"/khoa/tien-do/?dot={self.period.pk}&xuat=xlsx").status_code, 200)

    def test_reminders_sent_once(self):
        from catalog.models import AuditLog

        from .models import Milestone

        Milestone.objects.create(period=self.period, title="Đề cương", due_at=timezone.now() + timedelta(days=2))
        n1 = services.remind_progress()
        n2 = services.remind_progress()
        self.assertGreater(n1, 0)
        self.assertEqual(n2, 0)
        self.assertEqual(AuditLog.objects.filter(action="nhac_moc").count(), len(self.allocs))

    def test_deferral_blocks_submit_and_defense(self):
        a = self.allocs[0]
        self.client.force_login(self.khoa)
        self.client.post(f"/do-an/{a.pk}/", {"action": "bao-luu", "reason": "Đi nghĩa vụ quân sự"})
        self.assertTrue(services.is_deferred(a))
        self.assertIn("bảo lưu", services.submit_block_reason(a))
        Submission.objects.create(allocation=a, version=1, report="x.pdf", status="APPROVED")
        self.assertNotIn(a, services.eligible_allocations(self.period))
        self.client.force_login(a.topic.lecturer.user)  # GV không bảo lưu được
        self.assertEqual(self.client.post(f"/do-an/{a.pk}/", {"action": "huy-bao-luu"}).status_code, 403)
        self.client.force_login(self.khoa)
        self.client.post(f"/do-an/{a.pk}/", {"action": "huy-bao-luu"})
        self.assertFalse(services.is_deferred(a))
        self.assertIn(a, services.eligible_allocations(self.period))

    def test_advisor_score_required_and_total_score(self):
        RegistrationPeriod.objects.filter(pk=self.period.pk).update(advisor_weight=30)
        a = self.allocs[0]
        sub = Submission.objects.create(allocation=a, version=1, report="x.pdf", check_status="DONE", similarity=0)
        self.client.force_login(a.topic.lecturer.user)
        self.client.post(f"/bai-nop/{sub.pk}/", {"action": "duyet", "comment": "", "diem": ""})
        sub.refresh_from_db()
        self.assertEqual(sub.status, "PENDING")  # đợt có trọng số: thiếu điểm hướng dẫn thì không duyệt
        self.client.post(f"/bai-nop/{sub.pk}/", {"action": "duyet", "comment": "", "diem": "8"})
        sub.refresh_from_db()
        self.assertEqual((sub.status, str(sub.advisor_score)), ("APPROVED", "8.0"))
        others = [lec for lec in Lecturer.objects.exclude(pk=a.topic.lecturer_id)][:3]
        c = Council.objects.create(
            period=self.period, name="HĐ", room="P1", date=date(2026, 12, 20), start_time=time(8)
        )
        for lec, role in zip(others, ("CHAIR", "SECRETARY", "REVIEWER"), strict=True):
            m = CouncilMember.objects.create(council=c, lecturer=lec, role=role)
        d = services.add_defense(c, a)
        c.published_at = timezone.now()
        c.save()
        for m in c.members.all():
            services.save_grade(m, d, sv_decimal("9.0"), "")
        services.lock_council(c, self.khoa)
        d.refresh_from_db()
        self.assertEqual((str(d.final_score), str(d.total_score)), ("9.0", "8.7"))  # 0,3×8 + 0,7×9

    def test_reference_files_used_in_check_and_promote(self):
        from catalog.models import Reference

        text = words(1500, 77)
        ref = Reference.objects.create(title="Giáo trình mẫu", kind="BOOK", authors="X")
        ref.file.save("gt.pdf", SimpleUploadedFile("gt.pdf", b"%PDF-1.4"), save=True)
        a = self.allocs[0]
        self.client.force_login(a.student.user)
        with mock.patch.object(plagiarism, "extract_text", return_value=text):
            self.client.post("/nop-bai/", {"report": pdf(), "source_url": "https://github.com/a/b"})
        sub = Submission.objects.get(allocation=a)
        self.assertGreater(sub.similarity, 90)
        self.assertEqual(sub.check_report["sources"][0]["who"], "Tài liệu tham khảo")
        self.assertIn("at", sub.check_report)
        Submission.objects.filter(pk=sub.pk).update(status="APPROVED")
        self.client.force_login(self.khoa)
        self.client.post(f"/bai-nop/{sub.pk}/", {"action": "dua-vao-tai-lieu"})
        self.assertTrue(Reference.objects.filter(kind="THESIS", title=a.topic.title).exists())
        self.client.post(f"/bai-nop/{sub.pk}/", {"action": "dua-vao-tai-lieu"})  # bấm lại không tạo trùng
        self.assertEqual(Reference.objects.filter(kind="THESIS").count(), 1)

    def test_period_detail_statistics_and_own_permission(self):
        from django.contrib.auth.models import Permission

        self.client.force_login(self.khoa)
        resp = self.client.get(f"/khoa/dot/{self.period.pk}/?tab=gv")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["rows"])
        self.assertEqual(self.client.get(f"/khoa/dot/{self.period.pk}/?xuat=xlsx").status_code, 200)
        stats = self.client.get(f"/khoa/thong-ke/?period_id={self.period.pk}").context["thesis"]
        self.assertEqual(stats["n"], len(self.allocs))
        self.assertEqual(stats["count"]["none"], len(self.allocs))
        # quyền riêng: cấp "Bài nộp" cho một GV qua trang sửa người dùng
        gv = self.allocs[0].topic.lecturer.user
        p = Permission.objects.get(codename="bai_nop")
        data = {
            "username": gv.username,
            "last_name": gv.last_name,
            "first_name": gv.first_name,
            "email": gv.email,
            "own_perms": [p.pk],
            "max_students": 5,
        }
        self.client.post(f"/khoa/nguoi-dung/{gv.pk}/", data)
        self.client.force_login(gv.__class__.objects.get(pk=gv.pk))
        self.assertEqual(self.client.get("/khoa/bai-nop/").status_code, 200)
        self.assertEqual(self.client.get("/khoa/hoi-dong/").status_code, 403)


def sv_decimal(x):
    from decimal import Decimal

    return Decimal(x)
