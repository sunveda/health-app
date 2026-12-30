from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

from android_test_summary import main, REQUIRED, verify


class AndroidReports(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.suites = {}
        for identifier in sorted(REQUIRED):
            owner, method = ("com.sunveda.healthapp." + identifier).split("#")
            suite = self.suites.setdefault(owner, ET.Element(
                "testsuite", name=owner, skipped="0", failures="0", errors="0"))
            ET.SubElement(suite, "testcase", classname=owner, name=method)
        for suite in self.suites.values():
            suite.set("tests", str(len(suite)))
            self.save(suite)
        self.suite = next(iter(self.suites.values()))

    def save(self, suite):
        ET.ElementTree(suite).write(self.directory / f"TEST-{suite.get('name')}.xml")

    def test_counts_passes_without_echoing_test_output(self):
        self.assertEqual(len(REQUIRED), 39)
        properties = ET.SubElement(self.suite, "properties")
        ET.SubElement(properties, "property", name="example", value="fixture")
        ET.SubElement(self.suite[0], "system-err").text = "private fixture"
        ET.SubElement(self.suite, "system-out").text = "private fixture"
        ET.SubElement(self.suite, "testcase", classname=self.suite.get("name"), name="additional")
        self.suite.set("tests", str(len(self.suite.findall("testcase"))))
        self.save(self.suite)
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(self.directory), 0)
        self.assertIn(f"{len(REQUIRED) + 1} cases", out.getvalue())
        self.assertNotIn("private", out.getvalue())

    def test_replacing_any_required_method_with_another_case_fails(self):
        for suite in self.suites.values():
            for case in suite:
                original = case.get("name")
                case.set("name", "replacement")
                self.save(suite)
                with self.assertRaises(ValueError):
                    verify(self.directory)
                case.set("name", original)
                self.save(suite)

    def test_rejects_skips_errors_failures_even_with_zero_totals(self):
        for tag in ("skipped", "failure", "error", "flakyFailure"):
            child = ET.SubElement(self.suite[0], tag)
            self.save(self.suite)
            with self.assertRaises(ValueError):
                verify(self.directory)
            self.suite[0].remove(child)

    def test_rejects_unreported_results_even_in_output_or_properties(self):
        for parent, xml in (
            (self.suite, "<failure/>"),
            (self.suite, "<error/>"),
            (self.suite, "<testsuite><testcase/></testsuite>"),
            (self.suite, "<properties><property><failure/></property></properties>"),
            (self.suite, "<system-out><testcase/></system-out>"),
            (self.suite[0], "<system-err><skipped/></system-err>"),
        ):
            with self.subTest(xml=xml):
                node = ET.fromstring(xml)
                node.text = "private fixture"
                parent.append(node)
                self.save(self.suite)
                errors = StringIO()
                with redirect_stderr(errors):
                    self.assertEqual(main(self.directory), 1)
                self.assertNotIn("private", errors.getvalue())
                parent.remove(node)

    def test_rejects_missing_totals_and_conflicting_counts(self):
        for key in ("skipped", "errors", "failures", "tests"):
            value = self.suite.get(key)
            for invalid in ("999", None):
                if invalid is None:
                    self.suite.attrib.pop(key)
                else:
                    self.suite.set(key, invalid)
                self.save(self.suite)
                with self.assertRaises(ValueError):
                    verify(self.directory)
            self.suite.set(key, value)

    def test_wrong_class_and_duplicate_results_do_not_count(self):
        ET.ElementTree(self.suite).write(self.directory / "TEST-duplicate.xml")
        with self.assertRaises(ValueError):
            verify(self.directory)
        (self.directory / "TEST-duplicate.xml").unlink()
        self.suite[0].set("classname", "other")
        self.save(self.suite)
        with self.assertRaises(ValueError):
            verify(self.directory)

    def test_reports_fixed_failure_categories_without_identifiers(self):
        def check(expected):
            errors = StringIO()
            with redirect_stderr(errors):
                self.assertEqual(main(self.directory), 1)
            self.assertEqual(errors.getvalue().strip(), expected)

        self.suite[0].set("name", "private fixture")
        self.save(self.suite)
        check(f"Missing 1 of {len(REQUIRED)} required Android cases.")
        duplicate = self.directory / "TEST-private.xml"
        ET.ElementTree(self.suite).write(duplicate)
        check("Duplicate Android case.")
        duplicate.unlink()
        ET.SubElement(self.suite[0], "failure").text = "private details"
        self.save(self.suite)
        check("Invalid or unsuccessful Android case.")
        self.suite.set("failures", "1")
        self.save(self.suite)
        check("Invalid Android suite structure or unsuccessful totals.")
        for path in self.directory.glob("TEST-*.xml"):
            path.unlink()
        check("No Android debug test reports found.")
        duplicate.write_text("<private>")
        check("Unreadable Android debug test report.")

    def test_missing_or_malformed_output_fails_privately(self):
        path = self.directory / "TEST-private.xml"
        path.write_text("<private>")
        errors = StringIO()
        with redirect_stderr(errors):
            self.assertEqual(main(self.directory), 1)
            self.assertEqual(main(self.directory / "missing"), 1)
        self.assertNotIn("private", errors.getvalue())
