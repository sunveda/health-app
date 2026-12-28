"""Offline S9 acceptance fixture. The journal and dummy destination commit independently."""

import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import astuple, dataclass, replace
from uuid import uuid4

from eligibility import SYNTHETIC_RULES_VERSION
from fixtures import load_fixture_document, preview_case


CASES = {case["id"]: case for case in load_fixture_document()["cases"]}
READY = "SYNTH-CASE-documented-consultation"


@dataclass(frozen=True)
class Binding:
    subject: str = "SYNTH-USER-A"
    case: str = READY
    year: int = CASES[READY]["taxYear"]
    revision: int = 1
    rules: str = SYNTHETIC_RULES_VERSION
    destination: str = "SYNTH-DEST-A"

    def key(self):
        return json.dumps(astuple(self), separators=(",", ":"))


class FixtureDestination:
    def __init__(self, db):
        self.db = db
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS calls (attempt INTEGER PRIMARY KEY)")
            db.execute("CREATE TABLE IF NOT EXISTS receipts (binding TEXT PRIMARY KEY, receipt TEXT NOT NULL)")

    @property
    def calls(self):
        return self.db.execute("SELECT COUNT(*) FROM calls").fetchone()[0]

    @property
    def receipt_count(self):
        return self.db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0]

    def lookup(self, binding):
        row = self.db.execute("SELECT receipt FROM receipts WHERE binding = ?", (binding.key(),)).fetchone()
        return row[0] if row else None

    def deliver(self, binding, outcome):
        with self.db:
            call = self.db.execute("INSERT INTO calls DEFAULT VALUES").lastrowid
            if outcome == "rejected":
                return "failed"
            if outcome == "timeout_before_commit":
                return "unknown"
            self.db.execute(
                "INSERT INTO receipts VALUES (?, ?) ON CONFLICT(binding) DO NOTHING",
                (binding.key(), f"SYNTH-RECEIPT-{call}"),
            )
        return "unknown" if outcome == "timeout_after_commit" else self.lookup(binding)


class ReviewExercise:
    def __init__(self, journal, destination):
        self.journal = journal
        with journal:
            journal.execute("""
                CREATE TABLE IF NOT EXISTS attempts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    binding TEXT NOT NULL UNIQUE,
                    receipt TEXT
                )
            """)
            journal.execute("""
                CREATE TABLE IF NOT EXISTS closed_attempts (
                    subject TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    attempt_id INTEGER NOT NULL,
                    PRIMARY KEY(subject, case_id)
                )
            """)
        self.destination = destination
        self.binding = Binding(subject="")
        self.dismiss()

    def dismiss(self):
        self.active_preview = None
        self.reviewed_attempt = None
        self.acknowledged = False

    def change(self, **fields):
        self.dismiss()
        self.binding = replace(self.binding, **fields)

    def _last_closed(self):
        row = self.journal.execute(
            "SELECT attempt_id FROM closed_attempts WHERE subject = ? AND case_id = ?",
            (self.binding.subject, self.binding.case),
        ).fetchone()
        return row[0] if row else None

    def open_preview(self):
        self.dismiss()
        self.reviewed_attempt = self._last_closed()
        self.active_preview = object()
        return self.active_preview

    def acknowledge(self, preview):
        if preview is None or preview is not self.active_preview or not self.binding.subject:
            return False
        case = dict(CASES[self.binding.case], taxYear=self.binding.year)
        self.acknowledged = preview_case(case)["calculationStatus"] == "ready_for_export"
        return self.acknowledged

    def pending_desk(self, preview):
        """Read only the two fictional destinations for these exact reviewed details."""
        if preview is not self.active_preview or not self.acknowledged:
            return None
        keys = {replace(self.binding, destination=f"SYNTH-DEST-{desk}").key(): desk for desk in ("A", "B")}
        rows = self.journal.execute(
            "SELECT binding FROM attempts WHERE receipt IS NULL AND binding IN (?, ?)", tuple(keys)
        ).fetchall()
        return keys[rows[0][0]] if len(rows) == 1 else None

    def _attempt(self):
        return self.journal.execute(
            "SELECT id, receipt FROM attempts WHERE binding = ?", (self.binding.key(),)
        ).fetchone()

    def _record(self, attempt_id, receipt):
        # Even a confirmed absence removes a reservation and changes what a
        # second client is allowed to send. Retain that fact after deletion.
        self.journal.execute(
            "INSERT INTO closed_attempts (subject, case_id, attempt_id) VALUES (?, ?, ?) "
            "ON CONFLICT(subject, case_id) DO UPDATE SET attempt_id = excluded.attempt_id",
            (self.binding.subject, self.binding.case, attempt_id),
        )
        self.reviewed_attempt = attempt_id
        if receipt is None:
            self.journal.execute("DELETE FROM attempts WHERE id = ?", (attempt_id,))
        else:
            self.journal.execute("UPDATE attempts SET receipt = ? WHERE id = ?", (receipt, attempt_id))

    def _expire_if_stale(self):
        # Call inside the journal transaction. An identical binding can refer
        # to a new attempt after a previous lookup confirmed no delivery.
        if self.reviewed_attempt == self._last_closed():
            return False
        self.dismiss()
        return True

    def confirm(self, preview, outcome="delivered"):
        if preview is not self.active_preview or not self.acknowledged:
            return "blocked"
        # Serialize the case-wide check and reservation across fixture clients.
        # Read the existing keys so journals from earlier rehearsals also work.
        with self.journal:
            self.journal.execute("BEGIN IMMEDIATE")
            existing = self._attempt()
            if existing:
                if existing[1] is not None:
                    return existing[1]
                return "superseded" if self._expire_if_stale() else "unknown"
            pending = self.journal.execute("SELECT binding FROM attempts WHERE receipt IS NULL")
            for (key,) in pending:
                original = Binding(*json.loads(key))
                if original.subject == self.binding.subject and original.case == self.binding.case:
                    self.dismiss()
                    return "resolve_original"
            if self._expire_if_stale():
                return "superseded"
            attempt_id = self.journal.execute(
                "INSERT INTO attempts (binding) VALUES (?)", (self.binding.key(),)
            ).lastrowid
        # Serialize delivery and lookup across clients sharing this fixture journal.
        # A lookup can retire the marker between transactions, before dispatch starts.
        with self.journal:
            self.journal.execute("BEGIN IMMEDIATE")
            if self._attempt() != (attempt_id, None):
                return "superseded"
            result = self.destination.deliver(self.binding, outcome)
            if result != "unknown":
                self._record(attempt_id, None if result == "failed" else result)
            return result

    def resolve(self, preview, destination_available=True):
        if preview is not self.active_preview or not self.acknowledged:
            return "blocked"
        with self.journal:
            self.journal.execute("BEGIN IMMEDIATE")
            row = self._attempt()
            if not row:
                return "blocked"
            if row[1] is not None:
                return row[1]
            if self._expire_if_stale():
                return "superseded"
            if not destination_available:
                return "unknown"
            receipt = self.destination.lookup(self.binding)
            self._record(row[0], receipt)
            return receipt if receipt is not None else "retry_allowed"


class FixtureStoreMismatch(ValueError):
    pass


def verify_store_pair(journal, recipient_path):
    # Create both IDs atomically so a missing or unrelated destination cannot
    # be mistaken for an authoritative "no delivery" result.
    journal.execute("ATTACH DATABASE ? AS recipient", (str(recipient_path),))
    try:
        with journal:
            journal.execute("BEGIN IMMEDIATE")
            journal.execute("CREATE TABLE IF NOT EXISTS main.fixture_pair (id TEXT PRIMARY KEY)")
            journal.execute("CREATE TABLE IF NOT EXISTS recipient.fixture_pair (id TEXT PRIMARY KEY)")
            local = journal.execute("SELECT id FROM main.fixture_pair").fetchone()
            remote = journal.execute("SELECT id FROM recipient.fixture_pair").fetchone()
            if local != remote:
                raise FixtureStoreMismatch("The rehearsal needs both original fixture databases.")
            if local is None:
                pair = (uuid4().hex,)
                journal.execute("INSERT INTO main.fixture_pair VALUES (?)", pair)
                journal.execute("INSERT INTO recipient.fixture_pair VALUES (?)", pair)
    finally:
        journal.execute("DETACH DATABASE recipient")


@contextmanager
def open_exercise(directory=None):
    """A fresh in-memory session by default, or reopening two databases in a fixture directory."""
    journal = directory / "fixture-journal.sqlite" if directory else ":memory:"
    recipient = directory / "fixture-destination.sqlite" if directory else ":memory:"
    with closing(sqlite3.connect(journal)) as local:
        if directory:
            verify_store_pair(local, recipient)
        with closing(sqlite3.connect(recipient)) as remote:
            yield ReviewExercise(local, FixtureDestination(remote))


def rehearse_recovery(directory, case_id, desk="A"):
    from expense_review import show_details

    case = CASES[case_id]
    details = preview_case(case)
    print("医療費の送信・復旧の練習です。架空の利用者と明細を使い、送信先もこの端末内で再現します。")
    with open_exercise(directory) as flow:
        flow.change(subject="SYNTH-USER-A", case=case_id, year=case["taxYear"], destination=f"SYNTH-DEST-{desk}")
        preview = flow.open_preview()
        show_details({**details, "titleJa": case["titleJa"]}, f"この端末の架空の送信先 {desk}")
        if details["calculationStatus"] != "ready_for_export":
            return
        if input("a 注意事項を理解しました / その他 終了 > ").strip().lower() != "a":
            return
        if not flow.acknowledge(preview):
            return
        pending = flow.pending_desk(preview)
        if pending and pending != desk:
            print(f"未確認の送信先は {pending} です。--desk {pending} で再開し、元の内容で送信結果を照会してください。")
            return
        if pending:
            print(f"送信先 {pending} の結果が未確認です。r で照会してください。")
        print("q で終了し、同じディレクトリで再開できます。")
        while True:
            command = input(
                "s 送信を確認 / b 到達前の中断を再現して終了 / l 応答消失を再現して終了\n"
                "r 結果を照会 / u 照会できない状態を再現 / q 終了 > "
            ).strip().lower()
            if command == "q":
                return
            if command in ("r", "u"):
                result = flow.resolve(preview, destination_available=command == "r")
            elif command in ("s", "b", "l"):
                outcome = {"s": "delivered", "b": "timeout_before_commit", "l": "timeout_after_commit"}
                result = flow.confirm(preview, outcome[command])
            else:
                continue
            if result == "unknown":
                print("送信結果は未確認です。再送信する前に結果を照会してください。")
            elif result == "retry_allowed":
                print("架空の送信先に記録はありません。再開して明細と送信先を確認してから再試行してください。")
                return
            elif result == "resolve_original":
                print("この明細には結果が未確認の送信があります。元の内容で送信結果を照会してください。")
                return
            elif result == "superseded":
                print("別の操作で送信状態が変わりました。内容をもう一度確認してください。")
                return
            elif result == "blocked":
                print("照会が必要な送信はありません。")
            else:
                print(f"架空の受付番号 {result}")
            if command in ("b", "l"):
                return
