import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from android_release_packages import APK_FILES, BUNDLE_FILES, CATALOG, verify_package


class ReleasePackagesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.apk = Path(temp.name) / "app.apk"
        self.bundle = Path(temp.name) / "app.aab"
        self.catalog = CATALOG.read_bytes()

    def write(self, path, names, extras=()):
        with ZipFile(path, "w", compression=ZIP_DEFLATED) as package:
            for name in names:
                package.writestr(name, b"synthetic")
            for name, content in extras:
                package.writestr(name, content)

    def run_check(self):
        return subprocess.run(
            [sys.executable, str(Path(__file__).with_name("android_release_packages.py")),
             str(self.apk), str(self.bundle)],
            capture_output=True, check=False,
        )

    def test_reads_both_packages_including_non_base_modules(self):
        self.write(self.apk, APK_FILES)
        self.write(self.bundle, BUNDLE_FILES, [("optional/assets/guide.json", b"{}")])
        self.assertEqual(self.run_check().returncode, 0)
        self.bundle.write_bytes(b"malformed-synthetic-marker")
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertNotIn(b"synthetic-marker", result.stdout + result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)

    def test_rejects_missing_empty_and_duplicate_required_files(self):
        for path, names in ((self.apk, APK_FILES), (self.bundle, BUNDLE_FILES)):
            for name in names:
                for extras in ([], [(name, b"")], [(name, b"one"), (name, b"two")]):
                    with self.subTest(component=name, count=len(extras)), warnings.catch_warnings():
                        warnings.filterwarnings("ignore", message="Duplicate name:")
                        self.write(path, names - {name}, extras)
                        with self.assertRaises(ValueError):
                            verify_package(path, names, self.catalog)

    def test_blocks_renamed_copies_and_named_catalogs_in_every_module(self):
        for path, required, folder in (
            (self.apk, APK_FILES, "assets"),
            (self.bundle, BUNDLE_FILES, "base/assets"),
            (self.bundle, BUNDLE_FILES, "optional/res/raw"),
            (self.bundle, BUNDLE_FILES, "BUNDLE-METADATA/other"),
        ):
            for name, data in ((CATALOG.name, b"changed"), (CATALOG.name.upper(), b""),
                               ("renamed.bin", self.catalog)):
                with self.subTest(folder=folder, name=name), self.assertRaises(ValueError):
                    self.write(path, required, [(folder + "/" + name, data)])
                    verify_package(path, required, self.catalog)

    def test_does_not_log_member_names_or_sample_data(self):
        self.write(self.apk, APK_FILES)
        self.write(self.bundle, BUNDLE_FILES, [("private-marker/" + CATALOG.name, b"private-marker")])
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertNotIn(b"private-marker", result.stdout + result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)
