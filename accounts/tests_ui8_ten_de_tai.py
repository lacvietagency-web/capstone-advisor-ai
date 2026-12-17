from django.core.management import call_command
from django.test import TestCase, override_settings


@override_settings(RECOMMEND_SEMANTIC=False)
class TopicTitlePresentationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", students=2, lecturers=1, topics=2, verbosity=0)

    def test_topic_pages_load(self):
        for username, url in (("sv001", "/trang-chu/"), ("gv001", "/de-tai/")):
            with self.subTest(url=url):
                self.client.login(username=username, password="123456")
                self.assertEqual(self.client.get(url).status_code, 200)
                self.client.logout()

    def test_topic_title_templates_include_full_title_tooltip(self):
        from pathlib import Path

        student_template = Path("templates/pages/home_student.html").read_text()
        lecturer_template = Path("templates/catalog/lecturer_topics.html").read_text()
        lecturer_home_template = Path("templates/pages/home_lecturer.html").read_text()

        self.assertIn(
            '<span class="pg-07-rec-title" title="{{ r.topic.title }}">',
            student_template,
        )
        self.assertIn(
            '<span class="at-topic-title" title="{{ t.title }}">{{ t.title }}</span>',
            lecturer_template,
        )
        self.assertIn(
            '<span class="at-topic-title" title="{{ r.pref.topic.title }}">',
            lecturer_home_template,
        )
