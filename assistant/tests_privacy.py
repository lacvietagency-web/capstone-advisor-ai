from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase

from accounts.models import User

from .models import ChatLog
from .views import mask_personal_info


class PrivacyMaskTests(TestCase):
    def test_masks_regular_and_plus_addressed_emails(self):
        self.assertEqual(
            mask_personal_info("Liên hệ an@example.com hoặc an+doan@example.edu.vn."),
            "Liên hệ [EMAIL] hoặc [EMAIL].",
        )

    def test_masks_phone_prefixes(self):
        self.assertEqual(
            mask_personal_info("0912345678 / 84912345678 / +84912345678"),
            "[PHONE] / [PHONE] / [PHONE]",
        )

    def test_masks_phone_separators(self):
        self.assertEqual(
            mask_personal_info("0912 345 678 / 0912.345.678 / 0912-345-678"),
            "[PHONE] / [PHONE] / [PHONE]",
        )

    def test_masks_exactly_eight_digit_student_id(self):
        self.assertEqual(mask_personal_info("MSSV 20261234"), "MSSV [MSSV]")

    def test_does_not_mask_seven_or_nine_digits_as_student_id(self):
        text = "Mã 1234567 và 123456789"
        self.assertEqual(mask_personal_info(text), text)

    def test_masks_multiple_occurrences_of_all_types(self):
        text = (
            "Email a@example.com và b+tag@example.org; điện thoại 0912345678, +84 987 654 321; "
            "MSSV 20261234 và 87654321."
        )
        self.assertEqual(
            mask_personal_info(text),
            "Email [EMAIL] và [EMAIL]; điện thoại [PHONE], [PHONE]; MSSV [MSSV] và [MSSV].",
        )

    def test_plain_empty_and_none_values(self):
        self.assertEqual(mask_personal_info("Không có thông tin cá nhân."), "Không có thông tin cá nhân.")
        self.assertEqual(mask_personal_info(""), "")
        self.assertEqual(mask_personal_info(None), "")

    def test_masking_is_idempotent(self):
        text = "a+tag@example.com, +84-912-345-678, 20261234"
        masked = mask_personal_info(text)
        self.assertEqual(mask_personal_info(masked), masked)


class PrivacyLoggingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="privacy-user",
            password="test-password",
            role=User.Role.STUDENT,
        )
        self.assertTrue(self.client.login(username="privacy-user", password="test-password"))

    @patch("assistant.views.answer")
    def test_endpoint_masks_only_persisted_chat_log(self, mocked_answer):
        question = "Email sv+doan@example.com, SĐT 0912-345-678, MSSV 20261234."
        answer_text = "Gửi a.gv@example.edu.vn hoặc +84 987 654 321 cho MSSV 87654321."
        sources = [{"n": 1, "kind": "guide", "title": "Nguồn thử", "url": "/trang-chu/"}]
        mocked_answer.return_value = {
            "answer": answer_text,
            "sources": sources,
            "mode": "llm",
            "model": "privacy-test-model",
            "ms": 321,
        }

        response = self.client.post("/tro-ly/hoi/", {"q": question})

        self.assertEqual(response.status_code, 200)
        mocked_answer.assert_called_once_with(self.user, question, [])
        self.assertEqual(
            response.json(),
            {"answer": answer_text, "sources": sources, "mode": "llm"},
        )
        self.assertEqual(self.client.session["chat"], [[question, answer_text]])

        log = ChatLog.objects.get()
        self.assertEqual(log.user, self.user)
        self.assertEqual(log.role, User.Role.STUDENT)
        self.assertEqual(
            log.question,
            "Email [EMAIL], SĐT [PHONE], MSSV [MSSV].",
        )
        self.assertEqual(
            log.answer,
            "Gửi [EMAIL] hoặc [PHONE] cho MSSV [MSSV].",
        )
        self.assertEqual(log.sources, sources)
        self.assertEqual(log.mode, "llm")
        self.assertEqual(log.model, "privacy-test-model")
        self.assertEqual(log.ms, 321)

        persisted_text = f"{log.question}\n{log.answer}"
        for personal_value in (
            "sv+doan@example.com",
            "0912-345-678",
            "20261234",
            "a.gv@example.edu.vn",
            "+84 987 654 321",
            "87654321",
        ):
            self.assertNotIn(personal_value, persisted_text)
