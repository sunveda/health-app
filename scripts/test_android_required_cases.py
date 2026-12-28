"""Keep the required debug JUnit cases aligned with the app test sources."""
from pathlib import Path
import re
import unittest

from android_test_summary import REQUIRED

SRC = Path(__file__).resolve().parents[1] / "apps/android/app/src"
ANNOTATION = r"@(?:org\.junit\.)?Test\b"


def declared_cases(source):
    # Support the project convention deliberately. Reject other declaration
    # shapes instead of quietly omitting them from the inventory.
    if re.search(r"@(?:org\.junit\.)?Ignore\b|import\s+org\.junit\.Test\s+as\b", source):
        raise ValueError("Ignored or aliased Android test")
    package = re.search(r"^package com\.sunveda\.healthapp\.([\w.]+)$", source, re.M)
    if not package:
        raise ValueError("Unexpected Android test package")
    names = []
    for owner, body in re.findall(r"^class (\w+) *\{(.*?)^\}", source, re.M | re.S):
        methods = re.findall(r"^    " + ANNOTATION + r"\s+fun (\w+)\(\)", body, re.M)
        names.extend(f"{package[1]}.{owner}#{method}" for method in methods)
    if len(names) != len(re.findall(ANNOTATION, source)):
        raise ValueError("Unsupported Android test declaration")
    return names


class AndroidRequiredCases(unittest.TestCase):
    def test_debug_sources_match_required_cases_once_each(self):
        found = []
        for name in ("test", "testDebug"):
            root = SRC / name
            self.assertFalse(any(root.rglob("*.java")), "Extend the Android inventory for Java")
            for path in root.rglob("*.kt"):
                found.extend(declared_cases(path.read_text(encoding="utf-8")))
        self.assertCountEqual(found, REQUIRED)

    def test_inline_and_qualified_tests_in_multiple_classes(self):
        source = """package com.sunveda.healthapp.example
class First {
    @Test fun sample() {}
}
class Second {
    @org.junit.Test
    fun sample() = check(true)
}
"""
        self.assertEqual(declared_cases(source), ["example.First#sample", "example.Second#sample"])

    def test_unsupported_declarations_require_a_deliberate_update(self):
        for declaration in ("@Ignore @Test fun sample()", "@Test fun sample(value: Int)",
                            "@Test(timeout = 100) fun sample()", "@Test fun `words here`()",
                            "import org.junit.Test as Example"):
            with self.subTest(declaration=declaration), self.assertRaises(ValueError):
                declared_cases("package com.sunveda.healthapp.example\nclass First {\n    "
                               + declaration + "\n}\n")
