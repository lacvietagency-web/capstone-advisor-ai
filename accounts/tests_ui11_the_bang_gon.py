from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class CompactCardTableCssTests(SimpleTestCase):
    def test_mobile_card_table_places_labels_beside_values(self):
        css = (Path(settings.BASE_DIR) / "static/css/atlas.css").read_text(encoding="utf-8")
        start = css.index("/* Bảng thành thẻ trên điện thoại")
        end = css.index("/* Đăng nhập V3.5", start)
        mobile_cards = css[start:end]

        self.assertIn("@media (max-width: 767.98px)", mobile_cards)
        self.assertIn(
            ".at-table--cards:not(.at-cards-2) td[data-label]:not(.at-td-actions):not(.text-end:last-child)"
            ":not(.th-main):not(:first-child)",
            mobile_cards,
        )
        # nhãn float trong ô flow-root: ô tự cao theo nhãn dài (absolute thì nhãn 2 dòng chờm xuống ô dưới)
        self.assertIn("display: flow-root; padding-left: 132px;", mobile_cards)
        self.assertIn(
            ".at-table--cards:not(.at-cards-2) td[data-label]:not(.at-td-actions):not(.text-end:last-child)"
            ":not(.th-main):not(:first-child)::before",
            mobile_cards,
        )
        self.assertIn("float: left; width: 120px; margin: 0 0 0 -132px;", mobile_cards)
        self.assertNotIn("position: absolute; top: 6px; left: 0;", mobile_cards)
