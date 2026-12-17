from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class CompactFacultyTableCssTests(SimpleTestCase):
    base = Path(settings.BASE_DIR)

    def test_metric_widths_apply_only_from_tablet_breakpoint(self):
        css = (self.base / "static/css/pages/thesis.css").read_text(encoding="utf-8")
        desktop_start = css.index("@media (min-width: 768px)")
        before_desktop = css[:desktop_start]
        desktop = css[desktop_start:]

        self.assertNotIn(".th-compact-table .th-metric", before_desktop)
        self.assertNotIn(".th-progress-table .th-risk, .th-advisees-table .th-risk", before_desktop)
        self.assertIn(".th-progress-table .th-risk { min-width: 220px; }", before_desktop)
        self.assertNotIn("-webkit-line-clamp", before_desktop)  # ĐT không rê chuột được: không cắt lý do
        self.assertIn(".th-compact-table .th-metric { width: 1%", desktop)
        self.assertIn(".th-progress-table .th-risk, .th-advisees-table .th-risk", desktop)
        self.assertIn("min-width: 280px", desktop)

    def test_risk_explanation_is_clamped_and_keeps_full_title(self):
        css = (self.base / "static/css/pages/thesis.css").read_text(encoding="utf-8")
        risk_template = (self.base / "templates/thesis/_risk.html").read_text(encoding="utf-8")

        self.assertIn("display: -webkit-box", css)
        self.assertIn("-webkit-line-clamp: 2", css)
        self.assertIn("font-size: 13px", css)
        self.assertIn('class="at-secondary th-risk-why" title="{{ r.reasons|join:\'; \' }}"', risk_template)

    def test_period_major_and_stylesheet_cache_version_are_updated(self):
        period_template = (self.base / "templates/catalog/period_detail.html").read_text(encoding="utf-8")
        base_template = (self.base / "templates/base.html").read_text(encoding="utf-8")

        self.assertIn('c == "Chuyên ngành" %} class="th-major"', period_template)
        self.assertIn("css/pages/thesis.css' %}?v=20261218a", base_template)
