from pathlib import Path

from django.test import SimpleTestCase


class ScrollHintStylesTests(SimpleTestCase):
    def test_table_wrap_has_local_and_scroll_scroll_shadows(self):
        css = Path("static/css/atlas.css").read_text()
        table_wrap_rule = css.split(".at-table-wrap {", 1)[1].split("}", 1)[0]

        self.assertIn("local", table_wrap_rule)
        self.assertIn("scroll", table_wrap_rule)
        self.assertIn("background-color: var(--at-surface)", table_wrap_rule)

    def test_tabs_do_not_receive_table_surface_background(self):
        css = Path("static/css/atlas.css").read_text()
        tabs_rule = css.split(".at-tabs {", 1)[1].split("}", 1)[0]

        self.assertNotIn("background:", tabs_rule)
        self.assertNotIn("background-color:", tabs_rule)
