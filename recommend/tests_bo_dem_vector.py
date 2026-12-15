from unittest import mock

import numpy as np
from django.test import SimpleTestCase, override_settings

from recommend.engine import SemanticModel

LOCMEM = "django.core.cache.backends.locmem.LocMemCache"


@override_settings(CACHES={"default": {"BACKEND": LOCMEM}, "vectors": {"BACKEND": LOCMEM, "LOCATION": "vec-test"}})
class BoDemVectorTests(SimpleTestCase):
    def test_cau_da_tinh_lay_tu_bo_dem_khong_goi_mo_hinh(self):
        fake = mock.Mock()
        fake.encode.side_effect = lambda xs, **kw: np.ones((len(xs), 384), np.float32)
        with mock.patch.object(SemanticModel, "model", return_value=fake):
            a = SemanticModel.encode(["câu một", "câu hai"])
            b = SemanticModel.encode(["câu hai", "câu ba"])
            c = SemanticModel.encode([])
        self.assertEqual((a.shape, b.shape, c.shape), ((2, 384), (2, 384), (0, 384)))
        self.assertEqual(fake.encode.call_count, 2)
        self.assertEqual(fake.encode.call_args_list[1].args[0], ["câu ba"])  # "câu hai" đã có trong bộ đệm
