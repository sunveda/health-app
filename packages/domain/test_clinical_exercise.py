"""Executable S8 scenarios using fixed identities and size markers."""
import unittest
from dataclasses import replace

from clinical_exercise import ClinicalExercise, Revision, rehearse_restore


DOC = Revision("doc-a", 1)
OTHER_REVISION = Revision("doc-a", 2)
OWNER = "SYNTH-OWNER-A"
OTHER = "SYNTH-OWNER-B"


def transfer(*, size=8):
    exercise = ClinicalExercise(configured=True)
    exercise.switch_account(OWNER)
    grant = exercise.select(DOC, declared_size=8)
    if not exercise.receive(grant, observed_size=size):
        raise AssertionError("Expected the synthetic transfer to be received")
    return exercise, grant


class ClinicalAcceptance(unittest.TestCase):
    def test_disabled_selection_creates_no_document_or_authorization(self):
        exercise = ClinicalExercise()
        exercise.switch_account(OWNER)
        self.assertIsNone(exercise.select(DOC, 8))
        self.assertIsNone(exercise.document)
        self.assertIsNone(exercise.status(DOC))
        self.assertIsNone(exercise.open_review(DOC))
        dummy = ClinicalExercise(configured=True)
        dummy.switch_account(OWNER)
        self.assertIsNone(dummy.select(None, 8))  # Canceled selection
        self.assertIsNone(dummy.select(DOC, 0))
        self.assertIsNone(dummy.document)

    def test_discarding_unfinished_data_requires_the_owner_and_a_lapsed_grant(self):
        for expiry in (True, False):
            exercise, grant = transfer()
            self.assertFalse(exercise.discard_unfinished(DOC))
            if expiry:
                exercise.tick = grant.expires
            else:
                for account in (None, OTHER):
                    exercise.switch_account(account)
                    self.assertFalse(exercise.discard_unfinished(DOC))
                exercise.switch_account(OWNER)
            self.assertFalse(exercise.discard_unfinished(OTHER_REVISION))
            self.assertTrue(exercise.discard_unfinished(DOC))
            exercise.cleanup(store_available=False)
            self.assertEqual(exercise.status(DOC), "deleting")
            self.assertTrue(exercise.document.object_present)
            self.assertIsNone(exercise.finalize(grant))
            self.assertFalse(exercise.receive(grant, 8))
            exercise.cleanup()
            self.assertEqual(exercise.status(DOC), "removed")
            self.assertFalse(exercise.discard_unfinished(DOC))
            self.assertEqual(exercise.quarantine_writes, 0)

    def test_discarding_unfinished_data_cannot_erase_a_finalized_transfer(self):
        for size, stage in [(8, "quarantined"), (7, "rejected")]:
            exercise, grant = transfer(size=size)
            self.assertEqual(exercise.finalize(grant), stage)
            exercise.tick = grant.expires
            self.assertFalse(exercise.discard_unfinished(DOC))
            self.assertEqual(exercise.status(DOC), stage)

    def test_interrupted_transfer_retries_once_and_expiry_cannot_be_extended(self):
        exercise, grant = transfer()
        self.assertEqual(exercise.finalize(grant), "quarantined")  # Simulated lost response.
        self.assertEqual(exercise.finalize(grant), "quarantined")
        self.assertEqual(exercise.quarantine_writes, 1)
        self.assertFalse(exercise.receive(grant, 2))
        expired, grant = transfer()
        expired.tick = grant.expires
        self.assertFalse(expired.receive(grant, 8))
        self.assertIsNone(expired.finalize(grant))
        self.assertIsNone(expired.finalize(replace(grant, expires=expired.tick + 1)))
        self.assertIsNone(expired.open_review(DOC))
        expired.expire_retention(DOC)
        expired.cleanup()
        self.assertEqual(expired.status(DOC), "removed")

    def test_single_use_grant_does_not_replace_the_received_marker(self):
        exercise, grant = transfer(size=7)
        self.assertFalse(exercise.receive(grant, 8))
        self.assertEqual(exercise.finalize(grant), "rejected")
        self.assertEqual(exercise.finalize(grant), "rejected")
        self.assertEqual(exercise.quarantine_writes, 0)

    def test_mismatch_scan_rejection_and_scanner_error_are_unreadable(self):
        for failure in ("size mismatch", "rejected", "scanner error"):
            with self.subTest(failure=failure):
                exercise, grant = transfer(size=7 if failure == "size mismatch" else 8)
                exercise.finalize(grant)
                if failure != "size mismatch":
                    exercise.scan(DOC, failure)
                self.assertEqual(exercise.status(DOC), "rejected")
                exercise.cleanup(store_available=False)
                self.assertTrue(exercise.document.object_present)
                self.assertIsNone(exercise.open_review(DOC))
                exercise.scan(DOC, "clean")  # A late success cannot reopen a rejection.
                exercise.cleanup()
                self.assertFalse(exercise.document.object_present)
                self.assertEqual(exercise.status(DOC), "rejected")

    def test_only_owner_can_review_and_confirm_the_clean_revision(self):
        exercise, grant = transfer()
        exercise.finalize(grant)
        exercise.scan(OTHER_REVISION, "clean")
        for account in (OWNER, OTHER):
            exercise.switch_account(account)
            self.assertIsNone(exercise.open_review(DOC))
        exercise.scan(DOC, "clean")
        self.assertIsNone(exercise.status(DOC))
        self.assertIsNone(exercise.open_review(DOC))
        self.assertFalse(exercise.delete(DOC))
        self.assertIsNone(exercise.finalize(grant))
        exercise.switch_account(OWNER)
        handle = exercise.open_review(DOC)
        self.assertTrue(exercise.can_read(handle))
        self.assertFalse(exercise.confirm(replace(handle, ref=OTHER_REVISION)))
        self.assertTrue(exercise.confirm(handle))
        self.assertTrue(exercise.confirm(handle))  # Retry after a lost acknowledgement.
        self.assertEqual(exercise.confirmations, 1)
        self.assertEqual(exercise.status(DOC), "reviewed")

    def test_transfer_permission_does_not_return_with_the_owner(self):
        for account in (None, OTHER, OWNER):
            for stage in ("selected", "received", "quarantined", "rejected"):
                with self.subTest(account=account, stage=stage):
                    exercise = ClinicalExercise(configured=True)
                    exercise.switch_account(OWNER)
                    grant = exercise.select(DOC, declared_size=8)
                    if stage != "selected":
                        self.assertTrue(exercise.receive(grant, 7 if stage == "rejected" else 8))
                    if stage in ("quarantined", "rejected"):
                        self.assertEqual(exercise.finalize(grant), stage)
                    for current in (account, OWNER):
                        exercise.switch_account(current)
                        self.assertFalse(exercise.receive(grant, 8))
                        self.assertIsNone(exercise.finalize(grant))
                        if current != OWNER:
                            self.assertIsNone(exercise.status(DOC))
                    self.assertEqual(exercise.quarantine_writes, int(stage == "quarantined"))
                    if stage == "rejected":
                        exercise.cleanup()
                        self.assertFalse(exercise.document.object_present)

    def test_session_change_revokes_the_open_review(self):
        exercise, grant = transfer()
        exercise.finalize(grant)
        exercise.scan(DOC, "clean")
        handle = exercise.open_review(DOC)
        for account in (None, OTHER, OWNER):
            exercise.switch_account(account)
            self.assertFalse(exercise.can_read(handle))
            self.assertFalse(exercise.confirm(handle))
            if account != OWNER:
                self.assertIsNone(exercise.status(DOC))
        fresh = exercise.open_review(DOC)
        self.assertFalse(exercise.confirm(replace(handle, session=fresh.session)))
        self.assertTrue(exercise.can_read(fresh))

    def test_delete_or_retention_during_scan_ignores_late_results(self):
        for initiator in ("owner", "retention"):
            with self.subTest(initiator=initiator):
                exercise, grant = transfer()
                exercise.finalize(grant)
                if initiator == "owner":
                    self.assertTrue(exercise.delete(DOC))
                else:
                    exercise.switch_account(None)
                    exercise.expire_retention(DOC)
                    exercise.switch_account(OWNER)
                exercise.scan(DOC, "clean")
                self.assertIsNone(exercise.open_review(DOC))
                self.assertIsNone(exercise.finalize(grant))
                self.assertEqual(exercise.status(DOC), "deleting")
                self.assertTrue(exercise.delete(DOC))
                exercise.cleanup()
                self.assertEqual(exercise.status(DOC), "removed")
                self.assertTrue(exercise.delete(DOC))
                exercise.cleanup()
                self.assertIsNone(exercise.document)

    def test_partial_cleanup_and_restore_keep_a_previously_open_handle_closed(self):
        exercise, grant = transfer()
        exercise.finalize(grant)
        exercise.scan(DOC, "clean")
        handle = exercise.open_review(DOC)
        self.assertTrue(exercise.can_read(handle))
        image = exercise.backup()
        self.assertTrue(exercise.delete(DOC))
        exercise.cleanup(store_available=False)
        self.assertEqual(exercise.status(DOC), "deleting")
        self.assertFalse(exercise.can_read(handle))
        self.assertFalse(exercise.confirm(handle))
        exercise.cleanup()
        self.assertEqual(exercise.status(DOC), "removed")
        exercise.restore_after_deletion(image, store_available=False)
        self.assertEqual(exercise.status(DOC), "deleting")
        self.assertIsNone(exercise.open_review(DOC))
        self.assertFalse(exercise.can_read(handle))
        exercise.cleanup()
        self.assertIsNone(exercise.document)
        self.assertEqual(exercise.status(DOC), "removed")

    def test_restoring_older_metadata_preserves_pending_object_cleanup(self):
        exercise = ClinicalExercise(configured=True)
        exercise.switch_account(OWNER)
        grant = exercise.select(DOC, 8)
        before_transfer = exercise.backup()
        self.assertTrue(exercise.receive(grant, 8))
        self.assertTrue(exercise.delete(DOC))
        exercise.cleanup(store_available=False)
        exercise.restore_after_deletion(before_transfer, store_available=False)
        self.assertEqual(exercise.status(DOC), "deleting")
        self.assertTrue(exercise.document.object_present)
        self.assertIsNone(exercise.open_review(DOC))
        self.assertIsNone(exercise.finalize(grant))
        exercise.cleanup()
        self.assertEqual(exercise.status(DOC), "removed")
        self.assertIsNone(exercise.document)

    def test_restore_and_clean_rescan_require_a_fresh_review_in_the_same_session(self):
        exercise, grant = transfer()
        exercise.finalize(grant)
        image = exercise.backup()
        exercise.scan(DOC, "clean")
        old = exercise.open_review(DOC)
        self.assertTrue(exercise.can_read(old))
        for _ in range(2):
            exercise.restore_pending_scan(image)
            self.assertEqual(exercise.status(DOC), "quarantined")
            self.assertIsNone(exercise.finalize(grant))
            self.assertIsNone(exercise.open_review(DOC))
            self.assertFalse(exercise.can_read(old))
            exercise.scan(DOC, "clean")
            self.assertFalse(exercise.confirm(old))
            fresh = exercise.open_review(DOC)
            self.assertEqual(fresh.session, old.session)
            self.assertNotEqual(fresh, old)
            self.assertTrue(exercise.can_read(fresh))
            self.assertFalse(exercise.can_read(old))
            old = fresh
        self.assertTrue(exercise.confirm(fresh))
        self.assertEqual(exercise.confirmations, 1)
        self.assertEqual(image.stage, "quarantined")

    def test_restore_requires_the_same_quarantined_marker_and_preserves_removal(self):
        exercise, grant = transfer()
        exercise.finalize(grant)
        image = exercise.backup()
        exercise.scan(DOC, "clean")
        for change in ({"owner": OTHER}, {"ref": OTHER_REVISION}, {"object_present": False},
                       {"stage": "ready"}, {"received_size": 7}, {"size": 7}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                exercise.restore_pending_scan(replace(image, **change))
            self.assertEqual(exercise.status(DOC), "ready")
        exercise.expire_retention(DOC)
        for status in ("deleting", "removed"):
            with self.assertRaises(ValueError):
                exercise.restore_pending_scan(image)
            exercise.scan(DOC, "clean")
            self.assertEqual(exercise.status(DOC), status)
            self.assertIsNone(exercise.open_review(DOC))
            exercise.cleanup()

    def test_a_rejected_or_confirmed_revision_cannot_be_rolled_back_for_a_rescan(self):
        for outcome in ("clean", "scanner error"):
            exercise, grant = transfer()
            exercise.finalize(grant)
            image = exercise.backup()
            exercise.scan(DOC, outcome)
            if outcome == "clean":
                self.assertTrue(exercise.confirm(exercise.open_review(DOC)))
            with self.assertRaises(ValueError):
                exercise.restore_pending_scan(image)
            self.assertEqual(exercise.status(DOC), "reviewed" if outcome == "clean" else "rejected")

    def test_rescan_trace_does_not_reactivate_the_old_permission(self):
        rows = list(rehearse_restore(rescan=True))
        self.assertEqual([(row["action"], row["status"], row["oldHandleReadable"])
                          for row in rows], [
            ("clean_scan", "ready", True),
            ("restored_before_scan", "quarantined", False),
            ("rescanned", "ready", False),
            ("reopened", "ready", False),
        ])
        self.assertTrue(rows[-1]["freshHandleReadable"])

    def test_restore_walkthrough_reports_observed_access_and_object_presence(self):
        rows = list(rehearse_restore())
        self.assertEqual([(row["status"], row["oldHandleReadable"], row["objectMarkerPresent"])
                          for row in rows], [
            ("ready", True, True), ("deleting", False, True), ("removed", False, False),
            ("deleting", False, True), ("removed", False, False),
        ])


if __name__ == "__main__":
    unittest.main(verbosity=2)
