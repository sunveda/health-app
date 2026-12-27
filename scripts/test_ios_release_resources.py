import gzip
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_BZIP2, ZIP_DEFLATED, ZipFile

from ios_release_resources import verify_app
from release_samples import CATALOG, READ_SIZE


class ReleaseResourcesTest(unittest.TestCase):
    catalog = CATALOG.read_bytes()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = Path(tmp.name) / "HealthApp.app"
        self.resources = self.app / "PlugIns/Extension.appex/ja.lproj"
        self.resources.mkdir(parents=True)
        self.binary = self.app / "HealthApp"
        self.binary.write_bytes(b"stub executable")
        self.binary.chmod(0o755)
        self.plist = self.app / "Info.plist"
        self.plist.write_bytes(b"stub metadata")

    def test_rejects_wellness_walkthrough_in_executable_or_localized_resources(self):
        visible = "健康データの読み取り（見本）"
        source = Path(__file__).resolve().parents[1] / "apps/ios/HealthApp/Features/PortalViews.swift"
        self.assertIn(visible, source.read_text(encoding="utf-8"))
        for label in (visible, "wellness-sample-entry", "wellness-sample-period"):
            with self.subTest(label=label):
                self.binary.write_bytes(b"x" * (READ_SIZE - 1) + label.encode())
                with self.assertRaisesRegex(ValueError, "Debug wellness sample"):
                    verify_app(self.app, self.catalog)
        self.binary.write_bytes(b"Wellness status")
        for encoding in ("utf-16-be", "utf-16-le"):
            with self.subTest(encoding=encoding):
                (self.resources / "Localizable.strings").write_bytes(gzip.compress(visible.encode(encoding)))
                with self.assertRaisesRegex(ValueError, "Debug wellness sample"):
                    verify_app(self.app, self.catalog)

    def test_distinguishes_unrelated_file_of_same_length(self):
        (self.resources / "sample").write_bytes(b"X" * len(self.catalog))
        verify_app(self.app, self.catalog)

    def test_inspects_compressed_resources_without_extracting_them(self):
        target = self.resources / "renamed.dat"
        label = json.loads(self.catalog)["cases"][0]["caseId"].encode()
        for data in (b"safe", b"x" * (READ_SIZE - 4) + label):
            nested = io.BytesIO()
            with ZipFile(nested, "w", compression=ZIP_DEFLATED) as archive:
                archive.writestr("ja/data.json", data)
            target.write_bytes(gzip.compress(nested.getvalue()))
            if data == b"safe":
                verify_app(self.app, self.catalog)
            else:
                with self.assertRaises(ValueError):
                    verify_app(self.app, self.catalog)
            self.assertEqual(list(self.resources.iterdir()), [target])

    def test_limits_are_shared_across_resources_and_stop_deep_nesting(self):
        target = self.resources / "wrapped"
        target.write_bytes(gzip.compress(b"a" * 300))
        with patch("release_samples.MAX_ARCHIVE_BYTES", 500):
            verify_app(self.app, self.catalog)
            (self.resources / "another").write_bytes(gzip.compress(b"b" * 300))
            with self.assertRaises(ValueError):
                verify_app(self.app, self.catalog)
        data = b"safe"
        for _ in range(4):
            data = gzip.compress(data)
        target.write_bytes(data)
        with self.assertRaises(ValueError):
            verify_app(self.app, self.catalog)

    def test_rejects_corrupt_members_and_too_many_entries(self):
        target = self.resources / "localized.data"
        with ZipFile(target, "w") as archive:
            archive.writestr("one", b"unique-data")
            archive.writestr("two", b"safe")
        with patch("release_samples.MAX_ARCHIVE_ENTRIES", 1):
            with self.assertRaises(ValueError):
                verify_app(self.app, self.catalog)
        target.write_bytes(target.read_bytes().replace(b"unique-data", b"broken-data"))
        with self.assertRaises(ValueError):
            verify_app(self.app, self.catalog)

    def test_accepts_three_layers_and_rejects_unsupported_zip_compression(self):
        target = self.resources / "data"
        target.write_bytes(gzip.compress(gzip.compress(gzip.compress(b"unrelated"))))
        verify_app(self.app, self.catalog)
        with ZipFile(target, "w", compression=ZIP_BZIP2) as archive:
            archive.writestr("data", b"unrelated")
        with self.assertRaisesRegex(ValueError, "Unsupported archive member"):
            verify_app(self.app, self.catalog)

    def test_nested_catalog_by_name_or_bytes(self):
        for name, data in [(CATALOG.name, b""), (CATALOG.name.upper(), b"changed"),
                           (".renamed", self.catalog)]:
            with self.subTest(name=name):
                target = self.resources / name
                target.write_bytes(data)
                with self.assertRaises(ValueError):
                    verify_app(self.app, self.catalog)
                target.unlink()

    def test_reformatted_and_partial_debug_resources_are_rejected(self):
        original = json.loads(self.catalog)
        renamed = self.resources / "localized.dat"
        for value in (json.dumps(original, sort_keys=True, separators=(",", ":")),
                      json.dumps(original["cases"][-1], indent=2)):
            for encoding in ("utf-8", "utf-16-le", "utf-16-be"):
                with self.subTest(encoding=encoding, length=len(value)):
                    renamed.write_bytes(value.encode(encoding))
                    with self.assertRaises(ValueError):
                        verify_app(self.app, self.catalog)

    def test_looks_across_reads_and_checks_the_executable(self):
        label = json.loads(self.catalog)["cases"][0]["caseId"]
        marker = label.encode("utf-16-le")
        self.binary.write_bytes(b"X" * (READ_SIZE - 3) + marker + b"trailer")
        with self.assertRaisesRegex(ValueError, "Debug catalog case"):
            verify_app(self.app, self.catalog)

    def test_unrelated_samples_are_allowed_and_bad_references_fail_closed(self):
        (self.resources / "different.json").write_text('{"caseId":"SYNTH-CASE-unrelated"}')
        verify_app(self.app, self.catalog)
        for bad in [b"bad", b"[]", b'{"cases":[]}', b'{"cases":[{}]}', b'{"cases":[{"caseId":"x"}]}']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                verify_app(self.app, bad)

    def test_requires_root_components_and_nonempty_reference(self):
        with self.assertRaises(ValueError):
            verify_app(self.app, b"")
        self.binary.chmod(0o644)
        with self.assertRaises(ValueError):
            verify_app(self.app, self.catalog)
        self.binary.chmod(0o755)
        self.plist.write_bytes(b"")
        with self.assertRaises(ValueError):
            verify_app(self.app, self.catalog)
        self.plist.rename(self.resources / "Info.plist")
        with self.assertRaises(ValueError):
            verify_app(self.app, self.catalog)

    def test_rejects_links_and_special_files_without_following_them(self):
        link = self.resources / "link"
        link.symlink_to(self.app)
        with self.assertRaises(ValueError):
            verify_app(self.app, self.catalog)
        link.unlink()
        os.mkfifo(link)
        with self.assertRaises(ValueError):
            verify_app(self.app, self.catalog)

    def test_scan_errors_are_fatal(self):
        with patch.object(Path, "iterdir", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                verify_app(self.app, self.catalog)

    def test_command_reports_failure_without_resource_paths_or_content(self):
        (self.resources / "private-resource").write_text(json.dumps(json.loads(self.catalog)["cases"][0]))
        command = [sys.executable, str(Path(__file__).with_name("ios_release_resources.py"))]
        for app in (self.app, self.app / "missing"):
            result = subprocess.run([*command, str(app)], capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(result.stderr, b"iOS release resource verification failed. Inspect the built app locally.\n")
