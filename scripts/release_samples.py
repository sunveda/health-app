"""Check native releases for debug expense cases and the synthetic wellness walkthrough."""

import gzip
import io
import json
from pathlib import Path
import re
from typing import BinaryIO, Iterable
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib

CATALOG = Path(__file__).resolve().parents[1] / "packages/domain/native-samples/expense-review-samples.json"
READ_SIZE = 256 * 1024
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 4096
MAX_ARCHIVE_DEPTH = 3
ZIP_HEADERS = (b"PK\x03\x04", b"PK\x05\x06")
GZIP_HEADER = b"\x1f\x8b"

# Both debug apps share the Japanese entry title. SwiftUI also assigns the
# following identifiers to the entry point and the date selector.
WELLNESS_LABELS = ("健康データの読み取り（見本）", "wellness-sample-entry", "wellness-sample-period")


def encoded_markers(labels: Iterable[str]) -> tuple[bytes, ...]:
    return tuple(label.encode(encoding) for label in labels
                 for encoding in ("utf-8", "utf-16-le", "utf-16-be"))


def sample_markers(catalog: bytes) -> tuple[bytes, ...]:
    data = json.loads(catalog)
    cases = data.get("cases") if isinstance(data, dict) else None
    if not isinstance(cases, list) or not cases:
        raise ValueError("Invalid reference catalog")
    labels = []
    for case in cases:
        label = case.get("caseId") if isinstance(case, dict) else None
        if not isinstance(label, str) or not re.fullmatch(r"SYNTH-CASE-[A-Za-z0-9_-]+", label):
            raise ValueError("Invalid reference case")
        labels.append(label)
    return encoded_markers(labels)


class ReleaseScanner:
    """Scan one package, sharing the nested resource limits across all its files."""

    def __init__(self, catalog: bytes):
        self.markers = sample_markers(catalog)
        self.wellness = encoded_markers(WELLNESS_LABELS)
        self.overlap = max(map(len, self.markers + self.wellness)) - 1
        self.remaining = MAX_ARCHIVE_BYTES
        self.entries = MAX_ARCHIVE_ENTRIES

    def check(self, source: BinaryIO) -> None:
        try:
            self._scan(source, 0)
        except (BadZipFile, OSError, EOFError, RuntimeError, zlib.error) as exc:
            raise ValueError("Unreadable release resource") from exc

    def _scan(self, source: BinaryIO, depth: int) -> None:
        chunk = source.read(READ_SIZE)
        is_zip = chunk.startswith(ZIP_HEADERS)
        compressed = is_zip or chunk.startswith(GZIP_HEADER)
        if compressed and depth >= MAX_ARCHIVE_DEPTH:
            raise ValueError("Archive nesting limit exceeded")
        # Keep ordinary resources streaming. Only recognized archives need replay.
        buffer = io.BytesIO() if compressed else None
        tail = b""
        while chunk:
            if depth or compressed:
                self.remaining -= len(chunk)
                if self.remaining < 0:
                    raise ValueError("Archive byte limit exceeded")
            block = tail + chunk
            if any(marker in block for marker in self.markers):
                raise ValueError("Debug catalog case found")
            if any(marker in block for marker in self.wellness):
                raise ValueError("Debug wellness sample found")
            tail = block[-self.overlap:]
            if buffer is not None:
                buffer.write(chunk)
            chunk = source.read(READ_SIZE)
        if buffer is None:
            return
        buffer.seek(0)
        if not is_zip:
            with gzip.GzipFile(fileobj=buffer, mode="rb") as decoded:
                self._scan(decoded, depth + 1)
            return
        with ZipFile(buffer) as archive:
            self.entries -= len(archive.infolist())
            if self.entries < 0:
                raise ValueError("Archive entry limit exceeded")
            for entry in archive.infolist():
                if entry.filename.replace("\\", "/").rsplit("/", 1)[-1].casefold() == CATALOG.name:
                    raise ValueError("Debug catalog filename found")
                if entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED) or entry.flag_bits & 1:
                    raise ValueError("Unsupported archive member")
                if entry.file_size > self.remaining or (entry.is_dir() and entry.file_size):
                    raise ValueError("Unexpected archive member size")
                with archive.open(entry) as member:
                    self._scan(member, depth + 1)
