import gzip
import io
import json
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from android_release_packages import APK_FILES, BUNDLE_FILES, verify_package
from release_samples import CATALOG, READ_SIZE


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

    def test_reads_renamed_zip_and_gzip_members_inside_apk_and_optional_bundle_module(self):
        label = json.loads(self.catalog)["cases"][-1]["caseId"].encode("utf-16-be")
        for path, names, member in ((self.apk, APK_FILES, "assets/renamed.bin"),
                                    (self.bundle, BUNDLE_FILES, "extra/assets/renamed.bin")):
            for filename, data in (("docs/ok", b"safe"), ("docs/debug", label),
                                   ("docs/" + CATALOG.name.upper(), b"changed")):
                nested = io.BytesIO()
                self.write(nested, (), [(filename, gzip.compress(data))])
                self.write(path, names, [(member, nested.getvalue())])
                if filename == "docs/ok":
                    verify_package(path, names, self.catalog)
                else:
                    with self.assertRaises(ValueError):
                        verify_package(path, names, self.catalog)

    def test_corrupt_nested_resource_fails_without_disclosing_names(self):
        self.write(self.bundle, BUNDLE_FILES)
        for data in (b"PK\x03\x04broken", gzip.compress(b"content")[:-3]):
            self.write(self.apk, APK_FILES, [("assets/private-name", data)])
            result = self.run_check()
            self.assertEqual(result.returncode, 1)
            self.assertNotIn(b"private-name", result.stderr)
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

    def test_detects_individual_reformatted_cases_in_compressed_resources_and_dex(self):
        cases = json.loads(self.catalog)["cases"]
        for path, required, member in (
            (self.apk, APK_FILES, "classes.dex"),
            (self.bundle, BUNDLE_FILES, "base/dex/classes.dex"),
            (self.bundle, BUNDLE_FILES, "optional/res/raw/renamed.dat"),
        ):
            for encoding in ("utf-8", "utf-16-le", "utf-16-be"):
                with self.subTest(member=member, encoding=encoding):
                    value = json.dumps(cases[-1], indent=2).encode(encoding)
                    self.write(path, required - {member}, [(member, value)])
                    with self.assertRaises(ValueError):
                        verify_package(path, required, self.catalog)

    def test_wellness_walkthrough_is_debug_only_in_apk_and_feature_modules(self):
        title = "健康データの読み取り（見本）"
        source = (Path(__file__).resolve().parents[1] / "apps/android/app/src/debug/java"
                  / "com/sunveda/healthapp/features/HealthScreen.kt")
        self.assertIn(title, source.read_text(encoding="utf-8"))
        self.write(self.apk, APK_FILES, [("classes2.dex", b"synthetic" + title.encode())])
        self.write(self.bundle, BUNDLE_FILES)
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertNotIn(title.encode(), result.stdout + result.stderr)
        self.write(self.apk, APK_FILES, [("assets/help", "健康データの読み取り".encode())])
        self.assertEqual(self.run_check().returncode, 0)
        self.write(self.bundle, BUNDLE_FILES, [
            ("feature/assets/private-name", gzip.compress(title.encode("utf-16-le"))),
        ])
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertNotIn(b"private-name", result.stdout + result.stderr)

    def test_checks_split_markers_without_logging_the_sample_or_member(self):
        marker = json.loads(self.catalog)["cases"][0]["caseId"].encode()
        self.write(self.apk, APK_FILES)
        self.write(self.bundle, BUNDLE_FILES, [("sensitive-name", b"." * (READ_SIZE - 5) + marker)])
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        for secret in (marker, b"sensitive-name", b"Traceback"):
            self.assertNotIn(secret, result.stdout + result.stderr)

    def test_rejects_invalid_reference_but_allows_unrelated_content(self):
        self.write(self.apk, APK_FILES, [("assets/guide", b"SYNTH-CASE-unrelated")])
        verify_package(self.apk, APK_FILES, self.catalog)
        for catalog in (b"{}", b'{"cases":[]}', b'{"cases":[{}]}'):
            with self.assertRaises(ValueError):
                verify_package(self.apk, APK_FILES, catalog)

    def test_stream_checks_reject_corrupt_contents_and_directory_payloads(self):
        with ZipFile(self.apk, "w") as archive:
            for name in APK_FILES:
                archive.writestr(name, b"synthetic")
            archive.writestr("assets/", b"")
            archive.writestr("assets/guide", b"checksum-fixture")
        verify_package(self.apk, APK_FILES, self.catalog)
        self.apk.write_bytes(self.apk.read_bytes().replace(b"checksum-fixture", b"damaged--fixture"))
        self.write(self.bundle, BUNDLE_FILES)
        self.assertEqual(self.run_check().returncode, 1)
        self.write(self.apk, APK_FILES, [("assets/", b"unexpected")])
        self.assertEqual(self.run_check().returncode, 1)

    def test_does_not_log_member_names_or_sample_data(self):
        self.write(self.apk, APK_FILES)
        self.write(self.bundle, BUNDLE_FILES, [("private-marker/" + CATALOG.name, b"private-marker")])
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertNotIn(b"private-marker", result.stdout + result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)
