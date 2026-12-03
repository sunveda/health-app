#!/usr/bin/env python3
"""Resolve a concrete iOS Simulator destination for xcodebuild test.

Prefer the iPhone 15 model, then the newest available iPhone runtime. Use
CoreSimulator device types when present and display names for older inventories.
Print the selected UDID for xcodebuild test.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

DEVICE_TYPE_PREFIX = "com.apple.CoreSimulator.SimDeviceType."
IOS_RUNTIME_PREFIX = "com.apple.CoreSimulator.SimRuntime.iOS-"
RUNTIME_VERSION = re.compile(r"(\d+)[^\d]+(\d+)(?:[^\d]+(\d+))?")


def runtime_sort_key(runtime_id: str) -> tuple[int, int, int]:
    match = RUNTIME_VERSION.search(runtime_id)
    if not match:
        return (0, 0, 0)
    major, minor, patch = match.group(1), match.group(2), match.group(3) or "0"
    return (int(major), int(minor), int(patch))


def select_udid(payload: dict[str, Any]) -> tuple[str, str, str]:
    """Return the selected simulator's display name, runtime identifier and UDID."""
    candidates = []
    for runtime_id, entries in (payload.get("devices") or {}).items():
        if not runtime_id.startswith(IOS_RUNTIME_PREFIX):
            continue
        version = runtime_sort_key(runtime_id)
        for entry in entries or []:
            name = entry.get("name")
            udid = entry.get("udid")
            if not name or not udid or entry.get("isAvailable") is False:
                continue
            device_type = entry.get("deviceTypeIdentifier")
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
        raise SystemExit("No available iPhone simulator was found.")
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--devices-json",
        help="Path to a simctl-style devices JSON file (for tests). Default: call simctl.",
    )
    args = parser.parse_args(argv)

    if args.devices_json:
        payload = json.loads(Path(args.devices_json).read_text(encoding="utf-8"))
    else:
        payload = load_simctl_devices()

    name, runtime_id, udid = select_udid(payload)
    print(f"Resolved iOS simulator {name} ({runtime_id}) -> {udid}", file=sys.stderr)
    print(destination_specifier(udid))
    return 0


if __name__ == "__main__":
    sys.exit(main())
