import plistlib
import subprocess
import sys
import unittest
from pathlib import Path

from release_metadata import check_android, check_ios

IOS = {
    "CFBundleIdentifier": "com.sunveda.healthapp",
    "CFBundleShortVersionString": "0.1.0",
    "CFBundleVersion": "1",
    "MinimumOSVersion": "17.0",
    "CFBundlePackageType": "APPL",
    "CFBundleSupportedPlatforms": ["iPhoneOS"],
    "UIDeviceFamily": [1, 2],
    "UILaunchScreen": {},
    "UISupportedInterfaceOrientations": [
        "UIInterfaceOrientationPortrait", "UIInterfaceOrientationLandscapeLeft",
        "UIInterfaceOrientationLandscapeRight", "UIInterfaceOrientationPortraitUpsideDown",
    ],
}


def manifest(permissions="", backup='android:allowBackup="false"', debug=""):
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
        package="com.sunveda.healthapp" android:versionName="0.1.0" android:versionCode="1">
        <uses-sdk android:minSdkVersion="26" android:targetSdkVersion="37"/>{permissions}
        <application {backup} {debug}/></manifest>""".encode()


class ReleaseMetadataTests(unittest.TestCase):
    def test_accepts_release_metadata_in_both_plist_formats(self):
        for fmt in (plistlib.FMT_BINARY, plistlib.FMT_XML):
            check_ios(plistlib.dumps(IOS, fmt=fmt))
        check_android(manifest('<uses-permission android:name="com.sunveda.healthapp.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"/>'))

    def test_checks_ios_launch_screen_and_phone_and_tablet_targets(self):
        for key, invalid in (("UILaunchScreen", "true"), ("UIDeviceFamily", [1]),
                             ("UIDeviceFamily", [True, 2]), ("UIDeviceFamily", [2])):
            missing = IOS.copy()
            del missing[key]
            for metadata in (missing, {**IOS, key: invalid}):
                with self.subTest(key=key, value=metadata.get(key)), self.assertRaises(ValueError):
                    check_ios(plistlib.dumps(metadata))

    def test_checks_tablet_orientations_including_device_specific_overrides(self):
        key = "UISupportedInterfaceOrientations"
        orientations = IOS[key]
        check_ios(plistlib.dumps({**IOS, key: orientations[::-1]}))
        for suffix in ("", "~ipad", "-iphoneos~ipad", "-iphoneos"):
            for invalid in (orientations[1:], [orientations[0]] * 4, "portrait", [[]]):
                with self.subTest(suffix=suffix, value=invalid), self.assertRaises(ValueError):
                    check_ios(plistlib.dumps({**IOS, key + suffix: invalid}))
        with self.assertRaises(ValueError):
            check_ios(plistlib.dumps({k: v for k, v in IOS.items() if k != key}))

    def test_phone_overrides_require_portrait_and_both_landscapes(self):
        key = "UISupportedInterfaceOrientations"
        orientations = IOS[key]
        for suffix in ("~iphone", "-iphoneos~iphone"):
            for valid in (orientations, orientations[:3]):
                check_ios(plistlib.dumps({**IOS, key + suffix: valid}))
            for invalid in (orientations[1:], orientations[::2], orientations[:2],
                            orientations + ["unknown"], "portrait", [[]]):
                with self.subTest(suffix=suffix, value=invalid), self.assertRaises(ValueError):
                    check_ios(plistlib.dumps({**IOS, key + suffix: invalid}))

    def test_simulator_cli_checks_platform_and_package_contract(self):
        simulator = {**IOS, "CFBundleSupportedPlatforms": ["iPhoneSimulator"]}
        for info, expected in (
            (simulator, 0), (IOS, 1), ({**simulator, "CFBundleVersion": "9"}, 1),
            ({**simulator, "NSCameraUsageDescription~iphone": ""}, 1),
            ({**simulator, "UISupportedInterfaceOrientations~iphone": []}, 1),
        ):
            with self.subTest(info=info):
                result = subprocess.run(
                    [sys.executable, str(Path(__file__).with_name("release_metadata.py")), "ios-simulator"],
                    input=plistlib.dumps(info, fmt=plistlib.FMT_BINARY), capture_output=True,
                )
                self.assertEqual(result.returncode, expected)

    def test_rejects_missing_and_mismatched_ios_versions(self):
        for key, unexpected in (
            ("CFBundleShortVersionString", "0.1.1"),
            ("CFBundleVersion", "2"),
            ("CFBundleVersion", 1),
            ("MinimumOSVersion", "18.0"),
        ):
            missing = IOS.copy()
            del missing[key]
            for metadata in (missing, {**IOS, key: unexpected}):
                with self.subTest(key=key, value=metadata.get(key)), self.assertRaises(ValueError):
                    check_ios(plistlib.dumps(metadata))

    def test_rejects_android_version_or_sdk_drift(self):
        for attribute in (b'versionName="0.1.0"', b'versionCode="1"',
                          b'minSdkVersion="26"', b'targetSdkVersion="37"'):
            for replacement in (b"", b"android:" + attribute.split(b"=")[0] + b'="38"'):
                with self.subTest(attribute=attribute, replacement=replacement), self.assertRaises(ValueError):
                    check_android(manifest().replace(b"android:" + attribute, replacement))
        for data in (
            manifest().replace(b"<uses-sdk ", b'<uses-sdk android:maxSdkVersion="30" '),
            manifest().replace(b"<uses-sdk ", b"<uses-sdk/><uses-sdk "),
            manifest().replace(b"android:versionCode=", b'android:versionCodeMajor="1" android:versionCode='),
            manifest().replace(b"uses-sdk", b"other"),
        ):
            with self.assertRaises(ValueError):
                check_android(data)

    def test_rejects_other_packages_and_simulators(self):
        for changes in (
            {"CFBundleIdentifier": "sample"},
            {"CFBundlePackageType": "XPC!"},
            {"CFBundleSupportedPlatforms": ["iPhoneSimulator"]},
        ):
            with self.assertRaises(ValueError):
                check_ios(plistlib.dumps({**IOS, **changes}))
        with self.assertRaises(ValueError):
            check_android(manifest().replace(b"com.sunveda.healthapp", b"unexpected"))

    def test_rejects_privacy_prompts_and_url_handlers_even_when_empty(self):
        for key in ("NSHealthShareUsageDescription", "NSHealthUpdateUsageDescription~ipad",
                    "NFCReaderUsageDescription-iphoneos", "NSCameraUsageDescription",
                    "NSFaceIDUsageDescription", "CFBundleURLTypes"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_ios(plistlib.dumps({**IOS, key: ""}))

    def test_rejects_implicit_backups_and_debugging(self):
        for data in (manifest(backup=""), manifest(backup='android:allowBackup="true"'),
                     manifest(debug='android:debuggable="true"')):
            with self.assertRaises(ValueError):
                check_android(data)

    def test_rejects_restricted_permissions_including_sdk_variants(self):
        for element in ("uses-permission", "uses-permission-sdk-23", "uses-permission-sdk-m"):
            for name in ("health.READ_STEPS", "health.WRITE_HEART_RATE", "NFC", "CAMERA",
                         "USE_BIOMETRIC", "READ_MEDIA_IMAGES", "BODY_SENSORS"):
                with self.subTest(element=element, name=name), self.assertRaises(ValueError):
                    check_android(manifest(f'<{element} android:name="android.permission.{name}"/>'))

    def test_malformed_input_fails_without_echoing_contents(self):
        for platform in ("android", "ios", "ios-simulator"):
            for raw in (b"", b"<broken>synthetic-marker"):
                result = subprocess.run(
                    [sys.executable, str(Path(__file__).with_name("release_metadata.py")), platform],
                    input=raw, capture_output=True, check=False,
                )
                self.assertEqual(result.returncode, 1)
                self.assertNotIn(b"synthetic-marker", result.stdout + result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)
