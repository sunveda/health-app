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
        self.destination = destination
        self.binding = Binding(subject="")
        self.dismiss()

    def dismiss(self):
        self.active_preview = None
        self.acknowledged = False

    def change(self, **fields):
        self.dismiss()
        self.binding = replace(self.binding, **fields)

    def open_preview(self):
        self.dismiss()
        self.active_preview = object()
        return self.active_preview

    def acknowledge(self, preview):
        if preview is None or preview is not self.active_preview or not self.binding.subject:
            return False
        case = dict(CASES[self.binding.case], taxYear=self.binding.year)
        self.acknowledged = preview_case(case)["calculationStatus"] == "ready_for_export"
        return self.acknowledged

    def _attempt(self):
        return self.journal.execute(
            "SELECT id, receipt FROM attempts WHERE binding = ?", (self.binding.key(),)
        ).fetchone()

    def _record(self, attempt_id, receipt):
        if receipt is None:
            self.journal.execute("DELETE FROM attempts WHERE id = ?", (attempt_id,))
        else:
            self.journal.execute("UPDATE attempts SET receipt = ? WHERE id = ?", (receipt, attempt_id))

    def confirm(self, preview, outcome="delivered"):
        if preview is not self.active_preview or not self.acknowledged:
            return "blocked"
        # Commit the marker before the destination can see a request.
        with self.journal:
            inserted = self.journal.execute(
                "INSERT INTO attempts (binding) VALUES (?) ON CONFLICT(binding) DO NOTHING",
                (self.binding.key(),),
            )
            if not inserted.rowcount:
                return self._attempt()[1] or "unknown"
            attempt_id = inserted.lastrowid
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


def rehearse_recovery(directory, case_id, resident="A"):
    from expense_review import show_details

    case = CASES[case_id]
    details = {**preview_case(case), "titleJa": case["titleJa"]}
    print("医療費の送信・復旧の練習です。架空の利用者と明細を使い、送信先もこの端末内で再現します。")
    with open_exercise(directory) as flow:
        while resident:
            flow.change(subject=f"SYNTH-USER-{resident}", case=case_id, year=case["taxYear"])
            print(f"現在の架空の利用者：{resident}")
            show_details(details, "この端末の架空の送信先")
            if details["calculationStatus"] != "ready_for_export":
                return
            preview = flow.open_preview()
            command = input("a 注意事項を理解しました / x ログアウト / その他 終了 > ").strip().lower()
            if command == "a" and flow.acknowledge(preview):
                command = rehearse_delivery(flow, preview)
            if command != "x":
                return
            flow.change(subject="")
            print("ログアウトしました。")
            resident = select_fixture_resident()


def select_fixture_resident():
    while True:
        choice = input("1 架空の利用者A / 2 架空の利用者B / q 終了 > ").strip().lower()
        if choice == "q":
            return None
        if choice in ("1", "2"):
            return {"1": "A", "2": "B"}[choice]
        print("利用者を選択してください。")


def rehearse_delivery(flow, preview):
    print("q で終了し、同じディレクトリで再開できます。")
    outcomes = {
        "s": "delivered",
        "l": "timeout_after_commit",
        "b": "timeout_before_commit",
        "f": "rejected",
    }
    while True:
        command = input(
            "s 送信を確認 / r 結果を照会 / x ログアウト / q 終了\n"
            "障害の練習：l 受付後に応答が消失して終了 / b 受付前に通信が途切れて終了 / "
            "f 受付拒否 / u 照会先に接続できない > "
        ).strip().lower()
        if command in ("q", "x"):
            return command
        if command in ("r", "u"):
            result = flow.resolve(preview, destination_available=command == "r")
        elif command in outcomes:
            result = flow.confirm(preview, outcomes[command])
        else:
            continue
        if result == "unknown":
            if command == "u":
                print("現在、架空の送信先に接続できません。")
            print("送信結果は未確認です。再送信する前に結果を照会してください。")
        elif result == "failed":
            print("架空の送信先が受付を拒否しました。内容を確認してから再試行できます。")
        elif result == "retry_allowed":
            print("架空の送信先に記録はありません。内容を確認してから再試行できます。")
        elif result == "superseded":
            print("別の操作で送信状態が変わりました。内容をもう一度確認してください。")
            return
        elif result == "blocked":
            print("照会が必要な送信はありません。")
        else:
            print(f"架空の受付番号 {result}")
        if command in ("l", "b"):
            return
