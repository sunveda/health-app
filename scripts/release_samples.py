"""Check native release resources for literal case IDs from the synthetic debug catalog."""

import json
from pathlib import Path
import re
from typing import BinaryIO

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


def check_contents(source: BinaryIO, markers: tuple[bytes, ...]) -> None:
    # Retain enough bytes to detect a case ID crossing any read boundary.
    overlap = max(map(len, markers)) - 1
    tail = b""
    while chunk := source.read(READ_SIZE):
        block = tail + chunk
        if any(marker in block for marker in markers):
            raise ValueError("Debug catalog case found")
        tail = block[-overlap:]
