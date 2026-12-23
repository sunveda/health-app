"""Check the built HealthApp.app for the debug expense catalog, including renamed copies."""

import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys

CATALOG = Path(__file__).resolve().parents[1] / "packages/domain/native-samples/expense-review-samples.json"
READ_SIZE = 256 * 1024


def sample_markers(catalog: bytes) -> tuple[bytes, ...]:
    data = json.loads(catalog)
    cases = data.get("cases") if isinstance(data, dict) else None
    if not isinstance(cases, list) or not cases:
        raise ValueError("Invalid reference catalog")
    markers = []
    for case in cases:
        label = case.get("caseId") if isinstance(case, dict) else None
        if not isinstance(label, str) or not re.fullmatch(r"SYNTH-CASE-[A-Za-z0-9_-]+", label):
            raise ValueError("Invalid reference case")
        for encoding in ("utf-8", "utf-16-le", "utf-16-be"):
            markers.append(label.encode(encoding))
    return tuple(markers)


def check_contents(path: Path, markers: tuple[bytes, ...]) -> None:
    # Retain enough bytes to detect a case ID crossing any read boundary.
    overlap = max(map(len, markers)) - 1
    tail = b""
    with path.open("rb") as source:
        while chunk := source.read(READ_SIZE):
            block = tail + chunk
            if any(marker in block for marker in markers):
                raise ValueError("Debug catalog case found")
            tail = block[-overlap:]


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
                check_contents(entry, markers)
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
