"""Unit tests for iOS simulator destination resolution (no simctl required)."""

from __future__ import annotations

import unittest

from ios_simulator_destination import destination_specifier, select_udid


def payload(devices: dict) -> dict:
    return {"devices": devices}


class SimulatorDestinationTests(unittest.TestCase):
    def test_prefers_exact_iphone_15_over_other_iphones(self) -> None:
        data = payload(
            {
                "com.apple.CoreSimulator.SimRuntime.iOS-17-5": [
                    {
                        "name": "iPhone 14",
                        "udid": "UDID-14",
                        "isAvailable": True,
                    },
                    {
                        "name": "iPhone 15",
                        "udid": "UDID-15",
                        "isAvailable": True,
                    },
                    {
                        "name": "iPad (10th generation)",
                        "udid": "UDID-IPAD",
                        "isAvailable": True,
                    },
                ]
            }
        )
        self.assertEqual(select_udid(data)[2], "UDID-15")
        self.assertEqual(destination_specifier("UDID-15"), "platform=iOS Simulator,id=UDID-15")

    def test_skips_unavailable_iphone_15_and_uses_another_iphone(self) -> None:
        data = payload(
            {
                "com.apple.CoreSimulator.SimRuntime.iOS-17-5": [
                    {
                        "name": "iPhone 15",
                        "udid": "UDID-15-UNAVAIL",
                        "isAvailable": False,
                    },
                    {
                        "name": "iPhone 16",
                        "udid": "UDID-16",
                        "isAvailable": True,
                    },
                ]
            }
        )
        self.assertEqual(select_udid(data)[2], "UDID-16")

    def test_picks_highest_runtime_when_name_is_ambiguous(self) -> None:
        data = payload(
            {
                "com.apple.CoreSimulator.SimRuntime.iOS-17-4": [
                    {
                        "name": "iPhone 15",
                        "udid": "UDID-15-17-4",
                        "isAvailable": True,
                    }
                ],
                "com.apple.CoreSimulator.SimRuntime.iOS-17-5": [
                    {
                        "name": "iPhone 15",
                        "udid": "UDID-15-17-5",
                        "isAvailable": True,
                    }
                ],
            }
        )
        self.assertEqual(select_udid(data)[2], "UDID-15-17-5")

    def test_deployment_target_is_applied_before_model_preference(self) -> None:
        data = payload({
            "com.apple.CoreSimulator.SimRuntime.iOS-17-5": [
                {"name": "iPhone 15", "udid": "older-preferred-model"},
            ],
            "com.apple.CoreSimulator.SimRuntime.iOS-17-5-1": [
                {"name": "iPhone 14", "udid": "compatible-fallback"},
            ],
        })
        self.assertEqual(select_udid(data, "17.5.1")[2], "compatible-fallback")
        self.assertEqual(select_udid(data, "17.5.0")[2], "older-preferred-model")
        with self.assertRaisesRegex(SystemExit, "17.6"):
            select_udid(data, "17.6")

    def test_rejects_an_invalid_deployment_target(self) -> None:
        for value in ["", "17beta", "17.1.0.2"]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "deployment target"):
                select_udid(payload({}), value)

    def test_prefers_the_iphone_15_model_even_after_it_was_renamed(self) -> None:
        runtime = "com.apple.CoreSimulator.SimRuntime.iOS-18-5"
        tablet = {
            "name": "iPhone 15",
            "udid": "tablet",
            "deviceTypeIdentifier": "com.apple.CoreSimulator.SimDeviceType.iPad-Air-5th-generation",
        }
        data = payload({
            runtime: [
                {
                    "name": "CI phone",
                    "udid": "preferred",
                    "deviceTypeIdentifier": "com.apple.CoreSimulator.SimDeviceType.iPhone-15",
                },
                tablet,
                {
                    "name": "iPhone 15",
                    "udid": "other-phone",
                    "deviceTypeIdentifier": "com.apple.CoreSimulator.SimDeviceType.iPhone-16",
                },
            ]
        })
        self.assertEqual(select_udid(data), ("CI phone", runtime, "preferred"))
        with self.assertRaises(SystemExit):
            select_udid(payload({runtime: [tablet]}))

    def test_selects_a_renamed_fallback_phone_and_skips_non_ios_runtimes(self) -> None:
        watch_runtime = {
            "com.apple.CoreSimulator.SimRuntime.watchOS-26-0": [
                {"name": "iPhone 15", "udid": "watch"},
            ],
        }
        data = payload({
            **watch_runtime,
            "com.apple.CoreSimulator.SimRuntime.iOS-18-5": [
                {
                    "name": "QA",
                    "udid": "phone",
                    "deviceTypeIdentifier": "com.apple.CoreSimulator.SimDeviceType.iPhone-16-Pro",
                },
            ],
        })
        self.assertEqual(select_udid(data)[2], "phone")
        with self.assertRaises(SystemExit):
            select_udid(payload(watch_runtime))

    def test_fails_when_only_ipads_are_available(self) -> None:
        data = payload(
            {
                "com.apple.CoreSimulator.SimRuntime.iOS-17-5": [
                    {
                        "name": "iPad Air 11-inch (M2)",
                        "udid": "UDID-IPAD",
                        "isAvailable": True,
                    }
                ]
            }
        )
        with self.assertRaises(SystemExit):
            select_udid(data)


if __name__ == "__main__":
    unittest.main()
