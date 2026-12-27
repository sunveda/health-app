"""Unit tests for iOS simulator destination resolution (no simctl required)."""

from __future__ import annotations

from contextlib import ExitStack, redirect_stderr, redirect_stdout
from io import StringIO
import subprocess
import unittest
from unittest.mock import ANY, patch

from ios_simulator_destination import destination_specifier, main, select_udid


def payload(devices: dict) -> dict:
    return {"devices": devices}


class SimulatorStartupTests(unittest.TestCase):
    def setUp(self) -> None:
        inventory = payload({"com.apple.CoreSimulator.SimRuntime.iOS-18-1": [
            {"name": "iPhone 15", "udid": "chosen"},
            {"name": "iPhone 14", "udid": "other"},
        ]})
        self.stdout, self.stderr = StringIO(), StringIO()
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(redirect_stdout(self.stdout))
        stack.enter_context(redirect_stderr(self.stderr))
        stack.enter_context(patch("ios_simulator_destination.load_simctl_devices", return_value=inventory))
        self.run_command = stack.enter_context(patch("ios_simulator_destination.subprocess.run"))

    def test_boot_finishes_before_destination_is_emitted(self) -> None:
        def simulate_progress(*args, **kwargs):
            self.assertEqual(self.stdout.getvalue(), "")
            print("Migrating simulator data\n[time] Status=4294967295, isTerminal=YES\n\tFinished",
                  file=kwargs["stdout"])

        self.run_command.side_effect = simulate_progress
        self.assertEqual(main(["--boot", "--minimum-ios", "17.0"]), 0)
        self.run_command.assert_called_once_with(
            ["xcrun", "simctl", "bootstatus", "chosen", "-b"],
            check=True, stdout=ANY, stderr=subprocess.STDOUT, timeout=360,
        )
        self.assertIn("Migrating simulator data", self.stderr.getvalue())
        self.assertEqual(self.stdout.getvalue(), "platform=iOS Simulator,id=chosen\n")

    def test_zero_exit_with_failed_migration_never_emits_destination(self) -> None:
        def migration_failure(*args, **kwargs):
            print("[time] Status=3, isTerminal=YES, Elapsed=00:25.\n\tData Migration Failed",
                  file=kwargs["stdout"])

        self.run_command.side_effect = migration_failure
        with self.assertRaises(SystemExit) as failure:
            main(["--boot"])
        self.assertEqual(failure.exception.code, 2)
        self.assertIn("Data Migration Failed", self.stderr.getvalue())
        self.assertIn("Simulator startup failed", self.stderr.getvalue())
        self.assertEqual(self.stdout.getvalue(), "")

    def test_default_is_selection_only(self) -> None:
        self.assertEqual(main([]), 0)
        self.run_command.assert_not_called()
        self.assertEqual(self.stdout.getvalue(), "platform=iOS Simulator,id=chosen\n")

    def test_rejects_boot_from_a_saved_inventory(self) -> None:
        with self.assertRaises(SystemExit):
            main(["--devices-json", "sample.json", "--boot"])
        self.run_command.assert_not_called()
        self.assertEqual(self.stdout.getvalue(), "")

    def test_failure_or_timeout_never_hands_a_destination_to_xcode(self) -> None:
        for error, message in [
            (subprocess.CalledProcessError(1, "simctl"), "startup failed"),
            (subprocess.TimeoutExpired("simctl", 360), "360 seconds"),
            (FileNotFoundError("xcrun"), "startup failed"),
        ]:
            with self.subTest(error=error):
                self.stderr.seek(0)
                self.stderr.truncate()
                self.run_command.side_effect = error
                with self.assertRaises(SystemExit) as failure:
                    main(["--boot"])
                self.assertEqual(failure.exception.code, 2)
                self.assertIn(message, self.stderr.getvalue())
                self.assertEqual(self.stdout.getvalue(), "")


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

    def test_model_specific_runtime_uses_its_version_and_device_type(self) -> None:
        runtime = "com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4"
        phone = {
            "name": "Test device",
            "deviceTypeIdentifier": "com.apple.CoreSimulator.SimDeviceType.iPhone-Duo",
            "udid": "duo",
            "isAvailable": True,
        }
        only_duo = payload({runtime: [phone]})
        self.assertEqual(select_udid(only_duo, "27.2"), ("Test device", runtime, "duo"))
        with self.assertRaises(SystemExit):
            select_udid(only_duo, "27.2.1")
        preferred = payload({
            runtime: [phone],
            "com.apple.CoreSimulator.SimRuntime.iOS-26-2": [{"name": "iPhone 15", "udid": "standard"}],
        })
        self.assertEqual(select_udid(preferred, "17")[2], "standard")
        self.assertEqual(select_udid(preferred, "27")[2], "duo")

    def test_rejects_other_suffixes_and_mismatched_model_evidence(self) -> None:
        runtime = "com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4"
        phone = {"name": "iPhone Duo", "udid": "duo",
                 "deviceTypeIdentifier": "com.apple.CoreSimulator.SimDeviceType.iPhone-Duo"}
        for key, row in [
            (runtime + "-beta", phone),
            (runtime.replace("iPhone19-4", "iPhone19-5"), phone),
            (runtime, {"name": "iPhone Duo", "udid": "name-only"}),
            (runtime, {**phone, "isAvailable": False}),
            (runtime, {**phone, "deviceTypeIdentifier": "com.apple.CoreSimulator.SimDeviceType.iPhone-15"}),
        ]:
            with self.subTest(runtime=key, row=row), self.assertRaises(SystemExit):
                select_udid(payload({key: [row]}))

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
