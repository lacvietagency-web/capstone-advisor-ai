"""SV tự đề xuất đề tài: đề tài Nháp riêng của SV, vào ô NV trống, GV duyệt như NV thường."""

from django.core.management import call_command
from django.test import TestCase, override_settings

from catalog.forms import PreferenceForm
from catalog.models import Field, Lecturer, Preference, RegistrationPeriod, Student, Topic

DESC = "Ứng dụng di động giúp sinh viên tìm bạn cùng phòng trọ, ghép theo thói quen sinh hoạt và ngân sách."


@override_settings(RECOMMEND_SEMANTIC=False, RECOMMEND_LLM=False)
class ProposalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=6, lecturers=3, topics=6, verbosity=0)
        cls.period = RegistrationPeriod.objects.get()
        cls.st = Student.objects.get(user__username="sv001")
        cls.lec = Lecturer.objects.get(user__username="gv001")
        cls.field = Field.objects.first()

    def setUp(self):
        Preference.objects.filter(student=self.st).delete()
        self.client.login(username="sv001", password="123456")

    def _propose(self, **extra):
        data = {
            "lecturer": self.lec.pk,
            "title": "Ứng dụng ghép bạn cùng phòng",
            "description": DESC,
            "fields": [self.field.pk],
        }
        return self.client.post("/de-xuat-de-tai/", {**data, **extra})

    def test_proposal_creates_private_topic_in_first_free_rank(self):
        resp = self._propose()
        self.assertRedirects(resp, "/de-xuat-de-tai/")
        t = Topic.objects.get(proposed_by=self.st)
        self.assertEqual((t.status, t.capacity, t.lecturer), (Topic.Status.DRAFT, 1, self.lec))
        p = Preference.objects.get(student=self.st, topic=t)
        self.assertEqual((p.rank, p.submitted, p.status), (1, True, Preference.Status.PENDING))
        # SV khác không thấy, GV được đề xuất thấy
        self.client.login(username="sv002", password="123456")
        self.assertNotIn(t, self.client.get("/danh-sach-de-tai/").context["page_obj"].object_list)
        self.assertIn(self.client.get(f"/danh-sach-de-tai/{t.pk}/").status_code, (403, 404))
        self.assertNotIn(t, PreferenceForm(student=Student.objects.get(user__username="sv002")).fields["nv1"].queryset)
        self.assertIn(t, PreferenceForm(student=self.st).fields["nv1"].queryset)
        self.client.login(username="gv001", password="123456")
        self.assertEqual(self.client.get(f"/danh-sach-de-tai/{t.pk}/").status_code, 200)

    def test_short_description_rejected(self):
        resp = self._propose(description="quá ngắn")
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Topic.objects.filter(proposed_by=self.st).exists())

    def test_only_one_active_proposal_and_full_slots(self):
        self._propose()
        resp = self._propose(title="Đề xuất thứ hai")
        self.assertIsNone(resp.context["form"])
        self.assertEqual(Topic.objects.filter(proposed_by=self.st).count(), 1)
        # đủ 3 NV: đề tài vẫn tạo nhưng không chen vào NV
        Topic.objects.filter(proposed_by=self.st).delete()
        for rank, t in enumerate(Topic.objects.filter(status=Topic.Status.OPEN)[:3], start=1):
            Preference.objects.create(student=self.st, period=self.period, topic=t, rank=rank)
        self._propose()
        t = Topic.objects.get(proposed_by=self.st)
        self.assertFalse(Preference.objects.filter(topic=t).exists())

    def test_lecturer_accepts_then_withdraw_blocked(self):
        self._propose()
        t = Topic.objects.get(proposed_by=self.st)
        p = Preference.objects.get(topic=t)
        self.client.login(username="gv001", password="123456")
        self.client.post(f"/de-tai/{t.pk}/dang-ky/", {"preference_id": p.pk, "action": "ACCEPT"})
        p.refresh_from_db()
        self.assertEqual(p.status, Preference.Status.ACCEPTED)
        self.client.login(username="sv001", password="123456")
        self.client.post("/de-xuat-de-tai/", {"action": "huy", "topic_id": t.pk})
        self.assertTrue(Topic.objects.filter(pk=t.pk).exists())

    def test_rejected_proposal_frees_slot_and_withdraw_works(self):
        self._propose()
        t = Topic.objects.get(proposed_by=self.st)
        self.client.post("/de-xuat-de-tai/", {"action": "huy", "topic_id": t.pk})
        self.assertFalse(Topic.objects.filter(pk=t.pk).exists())
        self._propose()
        t = Topic.objects.get(proposed_by=self.st)
        Preference.objects.filter(topic=t).update(status=Preference.Status.REJECTED, reject_reason="Trùng hướng cũ")
        self.assertIsNotNone(self.client.get("/de-xuat-de-tai/").context["form"])

    def test_other_student_cannot_withdraw(self):
        self._propose()
        t = Topic.objects.get(proposed_by=self.st)
        self.client.login(username="sv002", password="123456")
        self.assertEqual(self.client.post("/de-xuat-de-tai/", {"action": "huy", "topic_id": t.pk}).status_code, 404)
