"""Validate synthetic examples and pin the boundaries of the current portal contract."""

import json
import unittest
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parent


class PortalContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = json.loads((ROOT / "schemas/portal.json").read_text(encoding="utf-8"))
        if schema.get("$schema") != Draft202012Validator.META_SCHEMA["$id"]:
            raise ValueError("The portal contract must declare its supported JSON Schema dialect")
        Draft202012Validator.check_schema(schema)
        cls.validator = Draft202012Validator(
            schema, format_checker=FormatChecker(formats=["date-time"])
        )
        cls.fixtures = {
            path.stem: json.loads(path.read_text(encoding="utf-8"))
            for path in (ROOT / "fixtures").glob("*.json")
        }

    def test_valid_fixtures(self):
        self.assertTrue({"ios-connected", "android-permission-denied"} <= self.fixtures.keys())
        for name, payload in self.fixtures.items():
            with self.subTest(fixture=name):
                self.validator.validate(payload)

    def test_disabled_sync_on_each_native_platform(self):
        for name in ("ios-connected", "android-permission-denied"):
            with self.subTest(fixture=name):
                payload = deepcopy(self.fixtures[name])
                payload["wellnessSync"].update(status="not_connected", lastSyncedAt=None)
                self.validator.validate(payload)

    def test_local_read_evidence_cannot_extend_the_current_sync_contract(self):
        # Synthetic incompatibility probes for the S3 review, not proposed wire fields.
        for name in ("ios-connected", "android-permission-denied"):
            for field, value, keyword in (
                ("metricAccess", {"steps": True, "heartRate": False}, "additionalProperties"),
                ("records", [{"steps": 0}], "additionalProperties"),
                ("status", "partial", "enum"),
                ("status", "unknown", "enum"),
            ):
                with self.subTest(fixture=name, field=field, value=value):
                    payload = deepcopy(self.fixtures[name])
                    payload["wellnessSync"][field] = value
                    path = ["wellnessSync", field] if keyword == "enum" else ["wellnessSync"]
                    self.assert_rejection(payload, path, keyword)

    def test_rejects_invalid_values(self):
        cases = [
            ("identity", "pairwiseSub", "", "minLength"),
            ("identity", "verifiedAt", "2026-02-30T00:00:00Z", "format"),
            ("wellnessSync", "platform", "unknown_platform", "enum"),
            ("wellnessSync", "status", "unknown_status", "enum"),
            ("wellnessSync", "lastSyncedAt", "2026-01-05T00:00:00", "format"),
            ("medicalExpenses", "taxYear", 1999, "minimum"),
            ("medicalExpenses", "eligibleAmountJpy", -1, "minimum"),
            ("medicalExpenses", "eligibleAmountJpy", 0.5, "type"),
            ("medicalExpenses", "calculationStatus", "unknown_status", "enum"),
        ]
        for section, field, value, keyword in cases:
            with self.subTest(section=section, field=field, value=value):
                payload = deepcopy(self.fixtures["ios-connected"])
                payload[section][field] = value
                self.assert_rejection(payload, [section, field], keyword)

    def test_rejects_missing_sections_and_required_fields(self):
        sections = {
            "identity": ("pairwiseSub", "verifiedAt"),
            "wellnessSync": ("platform", "status", "lastSyncedAt"),
            "medicalExpenses": ("taxYear", "eligibleAmountJpy", "calculationStatus"),
        }
        for section, fields in sections.items():
            with self.subTest(missing=section):
                payload = deepcopy(self.fixtures["ios-connected"])
                del payload[section]
                self.assert_rejection(payload, [], "required")
            for field in fields:
                with self.subTest(section=section, missing=field):
                    payload = deepcopy(self.fixtures["ios-connected"])
                    del payload[section][field]
                    self.assert_rejection(payload, [section], "required")

    def test_rejects_unknown_fields_at_each_level(self):
        for section in (None, "identity", "wellnessSync", "medicalExpenses"):
            with self.subTest(section=section):
                payload = deepcopy(self.fixtures["ios-connected"])
                target = payload if section is None else payload[section]
                target["unrecognizedField"] = "synthetic"
                self.assert_rejection(
                    payload, [] if section is None else [section], "additionalProperties"
                )

    def assert_rejection(self, payload, path, keyword):
        errors = [(list(e.absolute_path), e.validator) for e in self.validator.iter_errors(payload)]
        self.assertIn((path, keyword), errors)


if __name__ == "__main__":
    unittest.main()
