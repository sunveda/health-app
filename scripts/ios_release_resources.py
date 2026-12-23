"""Check the built HealthApp.app for the debug expense catalog, including renamed copies."""

import argparse
import os
from pathlib import Path
import stat
import sys

from release_samples import CATALOG, check_contents, sample_markers


def verify_app(app: Path, catalog: bytes) -> None:
    if not catalog or not stat.S_ISDIR(app.lstat().st_mode):
        raise ValueError("Missing catalog or application directory")

    markers = sample_markers(catalog)
    pending = [app]
    required = {app / "HealthApp", app / "Info.plist"}
    while pending:
        for entry in pending.pop().iterdir():
            info = entry.lstat()
            if entry.name.casefold() == CATALOG.name.casefold():
                raise ValueError("Debug catalog name found")
            if stat.S_ISDIR(info.st_mode):
                pending.append(entry)
            elif stat.S_ISREG(info.st_mode):
                if entry in required:
                    if not info.st_size or (entry.name == "HealthApp" and not os.access(entry, os.X_OK)):
                        raise ValueError("Invalid application component")
                    required.remove(entry)
                if info.st_size == len(catalog) and entry.read_bytes() == catalog:
                    raise ValueError("Debug catalog contents found")
                with entry.open("rb") as source:
                    check_contents(source, markers)
            else:
                raise ValueError("Unexpected file type")
    if required:
        raise ValueError("Incomplete application")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    args = parser.parse_args()
    try:
        verify_app(args.app, CATALOG.read_bytes())
    except (OSError, ValueError, RecursionError):
        print("iOS release resource verification failed. Inspect the built app locally.", file=sys.stderr)
        return 1
    print("Verified iOS app structure and debug catalog exclusion.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
