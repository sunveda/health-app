"""Check the unsigned release APK and every module in the Android App Bundle."""

import argparse
import sys
import zlib
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from release_samples import CATALOG, check_contents, sample_markers

APK_FILES = {"AndroidManifest.xml", "classes.dex"}
BUNDLE_FILES = {"BundleConfig.pb", "base/manifest/AndroidManifest.xml", "base/dex/classes.dex"}


def verify_package(path: Path, required: set[str], catalog: bytes) -> None:
    markers = sample_markers(catalog)
    with ZipFile(path) as archive:
        found = set()
        for entry in archive.infolist():
            name = entry.filename
            if name.replace("\\", "/").rsplit("/", 1)[-1].casefold() == CATALOG.name:
                raise ValueError("Debug catalog filename found")
            if entry.is_dir() and entry.file_size:
                raise ValueError("Unexpected directory contents")
            if name in required:
                if name in found or not entry.file_size:
                    raise ValueError("Empty or repeated application component")
                found.add(name)
            if entry.file_size == len(catalog) and archive.read(entry) == catalog:
                raise ValueError("Debug catalog contents found")
            # Reading each member through EOF also verifies its ZIP checksum.
            with archive.open(entry) as source:
                check_contents(source, markers)
        if found != required:
            raise ValueError("Incomplete or damaged package")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()
    try:
        catalog = CATALOG.read_bytes()
        for label, path, required in (("APK", args.apk, APK_FILES), ("App Bundle", args.bundle, BUNDLE_FILES)):
            verify_package(path, required, catalog)
            print(f"Verified Android release {label} structure and debug catalog exclusion.")
    except (OSError, BadZipFile, RuntimeError, ValueError, EOFError, zlib.error):
        print("Android release package verification failed. Inspect both archives locally.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
