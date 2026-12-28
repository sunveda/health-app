"""In-memory clinical acceptance fixture. Object presence is a marker, never file content."""

from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Revision:
    document: str
    number: int


@dataclass(frozen=True)
class UploadGrant:
    owner: str
    ref: Revision
    expires: int  # Exercise clock ticks.


@dataclass(frozen=True)
class ReadHandle:
    owner: str
    ref: Revision
    session: int
    generation: int


@dataclass
class Document:
    owner: str
    ref: Revision
    size: int
    stage: str = "transferring"
    received_size: int | None = None
    object_present: bool = False


class ClinicalExercise:
    """Rehearse one document revision with synthetic actors and a simulated store."""

    def __init__(self, *, configured=False):
        self.configured = configured
        self.account = None
        self.session = 0
        self.generation = 0  # Never part of a document backup.
        self.tick = 0
        self.document = None
        self.grant = None
        self._read_handle = None
        self.erasure = None  # Kept outside the simulated object/metadata backup.
        self.quarantine_writes = 0
        self.confirmations = 0

    def switch_account(self, account):
        # A new session cannot resume the previous session's transfer or
        # recover a finalization reply, even if the owner signs in again.
        self.grant = None
        self._read_handle = None
        self.session += 1
        self.account = account

    def select(self, ref, declared_size):
        if not self.configured or self.account is None or self.document or self.erasure:
            return None
        if ref is None or type(declared_size) is not int or declared_size <= 0:
            return None
        self.document = Document(self.account, ref, declared_size)
        self.grant = UploadGrant(self.account, ref, self.tick + 1)
        return self.grant

    def status(self, ref):
        if self.account is None:
            return None
        if self.erasure == (self.account, ref):
            return "deleting" if self.document else "removed"
        if self.document and (self.document.owner, self.document.ref) == (self.account, ref):
            return self.document.stage
        return None

    def _can_transfer(self, grant):
        return (grant is not None and self.grant == grant and self.account == grant.owner
                and self.tick < grant.expires and self.status(grant.ref) == "transferring")

    def receive(self, grant, observed_size):
        if not self._can_transfer(grant) or type(observed_size) is not int or observed_size < 0:
            return False
        if self.document.received_size is not None:
            return False
        self.document.received_size = observed_size
        self.document.object_present = True
        return True

    def finalize(self, grant):
        if (grant is None or grant != self.grant or self.account != grant.owner
                or self.tick >= grant.expires or self.erasure):
            return None
        doc = self.document
        if doc.stage == "transferring" and doc.received_size is not None:
            if doc.received_size == doc.size:
                doc.stage = "quarantined"
                self.quarantine_writes += 1
            else:
                doc.stage = "rejected"
        return doc.stage

    def scan(self, ref, outcome):
        doc = self.document
        if not doc or doc.ref != ref or self.erasure or doc.stage != "quarantined":
            return
        doc.stage = "ready" if outcome == "clean" else "rejected"

    def open_review(self, ref):
        if self.status(ref) in ("ready", "reviewed"):
            if self._read_handle is None:
                self._read_handle = ReadHandle(self.account, ref, self.session, self.generation)
            return self._read_handle
        return None

    def can_read(self, handle):
        return (handle is not None and handle is self._read_handle and handle.owner == self.account
                and handle.generation == self.generation and self.status(handle.ref) in ("ready", "reviewed"))

    def confirm(self, handle):
        if not self.can_read(handle):
            return False
        if self.document.stage == "ready":
            self.document.stage = "reviewed"
            self.confirmations += 1
        return True

    def discard_unfinished(self, ref):
        # The owner can discard the partial copy after the upload permission
        # lapses. A lost reply may already have left the document in quarantine.
        if self.status(ref) != "transferring" or not self.document.object_present:
            return False
        if self.grant and self.tick < self.grant.expires:
            return False
        return self.delete(ref)

    def delete(self, ref):
        if self.status(ref) is None:
            return False
        self.erasure = (self.account, ref)
        self.grant = None
        return True

    def expire_retention(self, ref):
        if self.document and self.document.ref == ref:
            self.erasure = (self.document.owner, ref)
            self.grant = None

    def cleanup(self, *, store_available=True):
        doc = self.document
        if not doc or not (self.erasure or doc.stage == "rejected"):
            return
        if doc.object_present and not store_available:
            return
        doc.object_present = False
        if self.erasure:
            self.document = None

    def backup(self):
        return replace(self.document) if self.document else None

    def restore_pending_scan(self, image):
        """Replay the pre-scan snapshot for the same unconfirmed sample only."""
        doc = self.document
        if (self.erasure or not doc or doc.stage not in ("quarantined", "ready")
                or image != replace(doc, stage="quarantined")):
            raise ValueError("Expected this exercise document before its scan")
        self.generation += 1
        self._read_handle = None
        self.grant = None
        self.document = replace(image)

    def restore_after_deletion(self, image, *, store_available=True):
        if not image or (image.owner, image.ref) != self.erasure:
            raise ValueError("Expected a pre-deletion backup of this exercise document")
        # A metadata restore cannot remove an object left by interrupted storage cleanup.
        pending_object = self.document is not None and self.document.object_present
        self.document = replace(image, object_present=image.object_present or pending_object)
        self.cleanup(store_available=store_available)


def rehearse_restore(*, rescan=False):
    """Trace either a pre-scan restore or interrupted deletion and cleanup."""
    ref = Revision("doc-a", 1)
    exercise = ClinicalExercise(configured=True)
    exercise.switch_account("SYNTH-OWNER-A")
    grant = exercise.select(ref, declared_size=8)
    exercise.receive(grant, observed_size=8)
    exercise.finalize(grant)
    pending = exercise.backup()
    exercise.scan(ref, "clean")
    handle = exercise.open_review(ref)
    image = exercise.backup()

    def observation(action):
        return {"action": action, "status": exercise.status(ref),
                "oldHandleReadable": exercise.can_read(handle),
                "objectMarkerPresent": bool(exercise.document and exercise.document.object_present)}

    yield observation("clean_scan")
    if rescan:
        exercise.restore_pending_scan(pending)
        yield observation("restored_before_scan")
        exercise.scan(ref, "clean")
        yield observation("rescanned")
        fresh = exercise.open_review(ref)
        yield {**observation("reopened"), "freshHandleReadable": exercise.can_read(fresh)}
        return

    exercise.delete(ref)
    exercise.cleanup(store_available=False)
    yield observation("cleanup_interrupted")
    exercise.cleanup()
    yield observation("cleanup_retried")
    exercise.restore_after_deletion(image, store_available=False)
    yield observation("restore_before_cleanup")
    exercise.cleanup()
    yield observation("restored_copy_removed")


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rescan", action="store_true",
                        help="Restore the pre-scan sample and retry the previous read permission.")
    for row in rehearse_restore(rescan=parser.parse_args().rescan):
        print(json.dumps(row))
