#!/usr/bin/env python3
"""Resolve a concrete iOS Simulator destination for xcodebuild test.

Among compatible runtimes, prefer the iPhone 15 model, then the newest iPhone runtime. Use
CoreSimulator device types when present and display names for older inventories.
Optionally wait for startup before printing the destination for xcodebuild test.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

BOOT_TIMEOUT_SECONDS = 360
DEVICE_TYPE_PREFIX = "com.apple.CoreSimulator.SimDeviceType."
IOS_RUNTIME_PREFIX = "com.apple.CoreSimulator.SimRuntime.iOS-"
DUO_RUNTIME_SUFFIX = "-iPhone19-4"
VERSION = re.compile(r"([0-9]+)(?:\.([0-9]+))?(?:\.([0-9]+))?")


def version_parts(value: str) -> tuple[int, int, int]:
    match = VERSION.fullmatch(value)
    if not match:
        raise ValueError(f"Invalid iOS version: {value!r}")
    major, minor, patch = match.groups("0")
    return int(major), int(minor), int(patch)


def select_udid(payload: dict[str, Any], minimum_ios: str | None = None) -> tuple[str, str, str]:
    """Return the selected simulator's display name, runtime identifier and UDID."""
    try:
        minimum = version_parts(minimum_ios) if minimum_ios is not None else None
    except ValueError as error:
        raise ValueError(f"Invalid iOS deployment target: {minimum_ios!r}") from error
    candidates = []
    for runtime_id, entries in (payload.get("devices") or {}).items():
        if not runtime_id.startswith(IOS_RUNTIME_PREFIX):
            continue
        try:
            # The model-specific runtime appends a hardware identifier to the OS version.
            suffix = runtime_id[len(IOS_RUNTIME_PREFIX):]
            duo = suffix.endswith(DUO_RUNTIME_SUFFIX)
            version = version_parts(suffix.removesuffix(DUO_RUNTIME_SUFFIX).replace("-", "."))
        except ValueError:
            continue
        if minimum is not None and version < minimum:
            continue
        for entry in entries or []:
            name = entry.get("name")
            udid = entry.get("udid")
            if not name or not udid or entry.get("isAvailable") is False:
                continue
            device_type = entry.get("deviceTypeIdentifier")
            if duo and device_type != DEVICE_TYPE_PREFIX + "iPhone-Duo":
                continue
            if device_type:
                if not device_type.startswith(DEVICE_TYPE_PREFIX + "iPhone-"):
                    continue
                preferred = device_type == DEVICE_TYPE_PREFIX + "iPhone-15"
            else:
                if not name.startswith("iPhone"):
                    continue
                preferred = name == "iPhone 15"
            candidates.append((preferred, version, name, udid, runtime_id))

    if not candidates:
        requirement = f" running iOS {minimum_ios} or later" if minimum else ""
        raise SystemExit(f"No available iPhone simulator{requirement} was found.")
    # Prefer the target model, then runtime, with stable display name and UDID ties.
    _, _, name, udid, runtime_id = max(candidates)
    return name, runtime_id, udid


def destination_specifier(udid: str) -> str:
    return f"platform=iOS Simulator,id={udid}"


def load_simctl_devices() -> dict[str, Any]:
    result = subprocess.run(
        ["xcrun", "simctl", "list", "devices", "available", "-j"],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def boot_simulator(udid: str) -> None:
    # simctl can exit successfully after reporting a failed data migration.
    # Keep the full diagnostics off the destination stream, even on timeout.
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as log:
        try:
            subprocess.run(
                ["xcrun", "simctl", "bootstatus", udid, "-b"],
                check=True, stdout=log, stderr=subprocess.STDOUT, timeout=BOOT_TIMEOUT_SECONDS,
            )
        finally:
            log.seek(0)
            output = log.read()
            sys.stderr.write(output)
    if any(line.strip() == "Data Migration Failed" for line in output.splitlines()):
        raise ValueError("Simulator data migration failed. Check the runtime before testing.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--boot", action="store_true", help="Wait for the selected iPhone to boot.")
    mode.add_argument(
        "--devices-json",
        help="Path to a simctl-style devices JSON file (for tests). Default: call simctl.",
    )
    parser.add_argument("--minimum-ios", help="Minimum iOS deployment target for the app under test.")
    args = parser.parse_args(argv)

    if args.devices_json:
        payload = json.loads(Path(args.devices_json).read_text(encoding="utf-8"))
    else:
        payload = load_simctl_devices()

    try:
        name, runtime_id, udid = select_udid(payload, args.minimum_ios)
    except ValueError as error:
        parser.error(str(error))
    print(f"Resolved iOS simulator {name} ({runtime_id}) -> {udid}", file=sys.stderr)
    if args.boot:
        try:
            boot_simulator(udid)
        except subprocess.TimeoutExpired:
            parser.error(f"Simulator did not finish booting within {BOOT_TIMEOUT_SECONDS} seconds.")
        except (OSError, subprocess.CalledProcessError, ValueError) as error:
            parser.error(f"Simulator startup failed. {error}")
    print(destination_specifier(udid))
    return 0


if __name__ == "__main__":
    sys.exit(main())
