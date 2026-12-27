"""Check packaged native metadata for the current, unconnected release baseline."""

from __future__ import annotations

import argparse
import plistlib
import sys
from xml.etree import ElementTree

APP_ID = "com.sunveda.healthapp"
RELEASE_VERSION = "0.1.0"
RELEASE_BUILD = "1"
ANDROID = "{http://schemas.android.com/apk/res/android}"
RESTRICTED = {
    "ACTIVITY_RECOGNITION", "BODY_SENSORS", "BODY_SENSORS_BACKGROUND",
    "USE_BIOMETRIC", "USE_FINGERPRINT", "NFC", "CAMERA", "RECORD_AUDIO",
    "READ_EXTERNAL_STORAGE", "WRITE_EXTERNAL_STORAGE", "MANAGE_EXTERNAL_STORAGE",
    "READ_MEDIA_IMAGES", "READ_MEDIA_VIDEO", "READ_MEDIA_AUDIO",
    "READ_MEDIA_VISUAL_USER_SELECTED",
}


def check_android(data: bytes) -> None:
    root = ElementTree.fromstring(data)
    if root.tag != "manifest" or root.get("package") != APP_ID:
        raise ValueError("Unexpected Android application ID")
    if (root.get(ANDROID + "versionName") != RELEASE_VERSION
            or root.get(ANDROID + "versionCode") != RELEASE_BUILD
            or root.get(ANDROID + "versionCodeMajor", "0") != "0"):
        raise ValueError("Unexpected Android version or build")
    sdk = root.findall("uses-sdk")
    if (len(sdk) != 1 or sdk[0].get(ANDROID + "minSdkVersion") != "26"
            or sdk[0].get(ANDROID + "targetSdkVersion") != "37"
            or ANDROID + "maxSdkVersion" in sdk[0].attrib):
        raise ValueError("Unexpected Android platform requirements")
    apps = root.findall("application")
    if len(apps) != 1 or apps[0].get(ANDROID + "allowBackup") != "false":
        raise ValueError("Android backups must be explicitly disabled")
    if apps[0].get(ANDROID + "debuggable", "false") != "false":
        raise ValueError("Android release must not be debuggable")
    for node in root:
        if node.tag not in {"uses-permission", "uses-permission-sdk-23", "uses-permission-sdk-m"}:
            continue
        name = node.get(ANDROID + "name")
        if not name or name.startswith("android.permission.health.") or (
            name.startswith("android.permission.") and name.removeprefix("android.permission.") in RESTRICTED
        ):
            raise ValueError("Unexpected Android permission request")


def check_ios(data: bytes, *, simulator: bool = False) -> None:
    platform = "iPhoneSimulator" if simulator else "iPhoneOS"
    info = plistlib.loads(data)
    if not isinstance(info, dict) or (
        info.get("CFBundleIdentifier") != APP_ID
        or info.get("CFBundlePackageType") != "APPL"
        or info.get("CFBundleSupportedPlatforms") != [platform]
    ):
        raise ValueError(f"Expected the HealthApp {platform} application")
    if (info.get("CFBundleShortVersionString") != RELEASE_VERSION
            or info.get("CFBundleVersion") != RELEASE_BUILD
            or info.get("MinimumOSVersion") != "17.0"):
        raise ValueError("Unexpected iOS version, build or deployment target")
    families = info.get("UIDeviceFamily")
    if (not isinstance(families, list) or not all(type(item) is int for item in families)
            or sorted(families) != [1, 2]):
        raise ValueError("Expected both iPhone and iPad targets")
    if not isinstance(info.get("UILaunchScreen"), dict):
        raise ValueError("Missing generated iOS launch screen")
    orientations = {
        "UIInterfaceOrientationPortrait", "UIInterfaceOrientationPortraitUpsideDown",
        "UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight",
    }
    # Phones can omit upside-down portrait. Both landscape directions are tested.
    phone = orientations - {"UIInterfaceOrientationPortraitUpsideDown"}
    key = "UISupportedInterfaceOrientations"
    for suffix in ("", "~ipad", "~iphone", "-iphoneos", "-iphoneos~ipad", "-iphoneos~iphone"):
        if suffix and key + suffix not in info:
            continue
        values = info.get(key + suffix)
        required = phone if suffix.endswith("~iphone") else orientations
        if (not isinstance(values, list) or not all(isinstance(item, str) for item in values)
                or not required <= set(values) <= orientations):
            raise ValueError("Unexpected iOS interface orientations")
    for key in info:
        # Include device and platform variants such as Key-iphoneos~ipad.
        base = key.split("~", 1)[0].split("-", 1)[0]
        if base.endswith("UsageDescription") or base in {
            "CFBundleURLTypes", "NSHealthRequiredReadAuthorizationTypeIdentifiers",
        }:
            raise ValueError("Unexpected iOS privacy or URL handler declaration")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=("android", "ios", "ios-simulator"))
    args = parser.parse_args()
    try:
        data = sys.stdin.buffer.read()
        if args.platform == "android":
            check_android(data)
        else:
            check_ios(data, simulator=args.platform == "ios-simulator")
    except Exception:
        # Malformed XML and plist errors can quote the original contents.
        print(f"Invalid {args.platform} package metadata. Inspect the built package locally.", file=sys.stderr)
        return 1
    print(f"Verified {args.platform} package metadata.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
