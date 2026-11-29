import json
from pathlib import Path
import unittest

from native_samples import catalog


class NativeSampleTests(unittest.TestCase):
    def test_packaged_samples_match_current_domain_and_japanese_labels(self):
        resource = Path(__file__).parent / "native-samples" / "expense-review-samples.json"
        self.assertEqual(json.loads(resource.read_text(encoding="utf-8")), catalog())
