"""SQLite persistence for exam sessions, attempts and proctoring events."""

from __future__ import annotations

import hashlib
import secrets
import sqlite3
import threading
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from app.integrity import Checkpoint, load_result_key
from app.tasks import Task

# Before authenticated kiosk snapshots, every session ID was 12 random
# bytes. Reserve a distinct format so dropping a MAC cannot mark it legacy.
KIOSK_ID_BYTES = 16

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL,
    student_name TEXT NOT NULL,
    started_at REAL NOT NULL,
    deadline REAL NOT NULL,
    finished_at REAL,
    status TEXT NOT NULL DEFAULT 'active',
    finish_reason TEXT,
    ban_reason TEXT,
    banned_at REAL,
    last_seen REAL NOT NULL,
    score INTEGER NOT NULL DEFAULT 0,
    total_tasks INTEGER NOT NULL DEFAULT 5,
    client_ip TEXT,
    tab_id TEXT,
    page_ready INTEGER NOT NULL DEFAULT 0,
    heartbeat_seq INTEGER NOT NULL DEFAULT 0,
    guard_level TEXT NOT NULL DEFAULT 'unknown',
    exam_id TEXT NOT NULL DEFAULT 'abramyan',
    result_mac BLOB
);

CREATE TABLE IF NOT EXISTS session_tasks (
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    task_id TEXT NOT NULL,
    block TEXT NOT NULL,
    position INTEGER NOT NULL,
    code TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT 'python',
    attempts_used INTEGER NOT NULL DEFAULT 0,
    best_passed INTEGER NOT NULL DEFAULT 0,
    total_tests INTEGER NOT NULL,
    solved INTEGER NOT NULL DEFAULT 0,
    checking INTEGER NOT NULL DEFAULT 0,
    updated_at REAL NOT NULL,
    PRIMARY KEY (session_id, task_id)
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    task_id TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    passed INTEGER NOT NULL,
    total INTEGER NOT NULL,
    error_kind TEXT,
    duration_ms INTEGER NOT NULL,
    created_at REAL NOT NULL,
    code TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    detail TEXT,
    created_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_status ON sessions(status, last_seen);
CREATE INDEX IF NOT EXISTS idx_runs_session ON runs(session_id, created_at);
CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id, created_at);
"""


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _elapsed_time() -> float:
    # Linux CLOCK_MONOTONIC pauses during suspend. Include that time in the
    # heartbeat grace period as well as in the exam countdown.
    if hasattr(time, "CLOCK_BOOTTIME"):
        return time.clock_gettime(time.CLOCK_BOOTTIME)
    return time.monotonic()


_START_EPOCH = time.time()
_START_MONOTONIC = _elapsed_time()


def now() -> float:
    """Keep elapsed exam time independent of changes to the workstation clock."""
    return _START_EPOCH + (_elapsed_time() - _START_MONOTONIC)


class KioskOccupied(ValueError):
    pass


Session = sqlite3.Row | dict[str, Any]


class Repository:
    """Small synchronous repository.

    A process-local lock serialises writes; the app runs as a single worker so
    this is enough to keep attempt counters and state transitions consistent.
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.RLock()
        self._notice_lock = threading.Lock()
        self._watched_session: str | None = None
        self._window_notice: tuple[str, float, str] | None = None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._checkpoint: Checkpoint | None = None
        self._completed: dict[str, bytes | None] = {}
        self._archive_pinned = False
        self._result_key = load_result_key(self.path.parent)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        # The app has no stored triggers or views. Only our own statements
        # may change the state between checking it and computing the next MAC.
        connection.setconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_TRIGGER, False)
        if hasattr(sqlite3, "SQLITE_DBCONFIG_ENABLE_VIEW"):
            connection.setconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_VIEW, False)
        connection.execute("PRAGMA trusted_schema=OFF")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=15000")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _init_schema(self) -> None:
        with self._connection() as connection:
            connection.executescript(SCHEMA)
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(sessions)").fetchall()
            }
            if "tab_id" not in columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN tab_id TEXT")
            if "page_ready" not in columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN page_ready INTEGER NOT NULL DEFAULT 0")
            if "heartbeat_seq" not in columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN heartbeat_seq INTEGER NOT NULL DEFAULT 0")
            if "guard_level" not in columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN guard_level TEXT NOT NULL DEFAULT 'unknown'")
            if "result_mac" not in columns:
                connection.execute("ALTER TABLE sessions ADD COLUMN result_mac BLOB")
            if "exam_id" not in columns:
                connection.execute(
                    "ALTER TABLE sessions ADD COLUMN exam_id TEXT NOT NULL DEFAULT 'abramyan'"
                )
            task_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(session_tasks)"
                ).fetchall()
            }
            if "checking" not in task_columns:
                connection.execute("ALTER TABLE session_tasks ADD COLUMN checking INTEGER NOT NULL DEFAULT 0")
            if "language" not in task_columns:
                connection.execute(
                    "ALTER TABLE session_tasks ADD COLUMN language TEXT NOT NULL DEFAULT 'python'"
                )

    def _seal(self, connection: sqlite3.Connection, session_id: str) -> Checkpoint:
        # A grading worker can release its reservation after the next exam
        # has already started. Do not let that alter a finalized result.
        connection.execute(
            "UPDATE session_tasks SET checking = 0 WHERE session_id = ? AND checking != 0 "
            "AND EXISTS (SELECT 1 FROM sessions WHERE id = ? AND status != 'active')",
            (session_id, session_id),
        )
        state = Checkpoint.read(connection, session_id)
        if state is None:
            raise sqlite3.IntegrityError("missing kiosk attempt")
        mac = state.mac(self._result_key)
        row = connection.execute(
            "UPDATE sessions SET result_mac = ? WHERE id = ? RETURNING *", (mac, session_id)
        ).fetchone()
        return Checkpoint(row, state.tasks)

    @contextmanager
    def _transaction(self, *, new_kiosk: str | None = None) -> Iterator[sqlite3.Connection]:
        """Check and advance the live kiosk state under the same SQLite write lock."""
        with self._lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            previous = self._checkpoint
            if new_kiosk is not None:
                with self._notice_lock:
                    prior_notice = self._window_notice
            if previous is not None:
                session_id = previous.session["id"]
                changed = Checkpoint.read(connection, session_id) != previous
                if changed:
                    # The on-disk state may even be a valid but older copy.
                    previous.restore(connection)
                self._apply_window_notice(connection)
                if changed:
                    self._ban(connection, session_id, "integrity_lost", now())
            try:
                yield connection
                if not connection.total_changes or (previous is None and new_kiosk is None):
                    return
                current = self._seal(connection, previous.session["id"]) if previous else None
                completed = current if current and current.session["status"] != "active" else None
                if new_kiosk is not None:
                    current = self._seal(connection, new_kiosk)
                # A rolled back write never becomes the next trusted checkpoint.
                connection.commit()
            except BaseException:
                if new_kiosk is not None:
                    with self._notice_lock:
                        if self._watched_session == new_kiosk:
                            self._watched_session = previous.session["id"] if previous else None
                            self._window_notice = prior_notice
                raise
            self._checkpoint = current
            if completed is not None:
                self._completed[completed.session["id"]] = completed.session["result_mac"]

    def _checked_result(
        self, session: sqlite3.Row, tasks: list[sqlite3.Row],
    ) -> tuple[Session, list[sqlite3.Row]]:
        session_id = session["id"]
        if self._checkpoint is not None and session_id == self._checkpoint.session["id"]:
            # Already checked inside this transaction, possibly just banned.
            return session, tasks
        expected = self._completed.get(session_id)
        # A running desktop instance is the only writer of kiosk results.
        # Knowing the installation key alone must not permit injecting a row.
        known = not self._archive_pinned or session_id in self._completed
        if known and session["result_mac"] is None and expected is None and len(session_id) != 2 * KIOSK_ID_BYTES:
            if session["guard_level"] not in ("web", "unknown"):
                return {**dict(session), "guard_level": "unknown"}, tasks
            return session, tasks
        if (not self._archive_pinned or expected is not None) and Checkpoint(
            session, tuple(tasks)
        ).matches(self._result_key, expected):
            return session, tasks
        # Do not sign over, delete or display altered archived marks. The
        # original database may need its own key restored from a backup.
        return {
            **dict(session), "status": "banned", "finish_reason": "banned",
            "ban_reason": "integrity_lost", "score": 0, "total_tasks": 0,
            "guard_level": "unknown", "result_mac": None, "started_at": None, "finished_at": None,
        }, []

    def _attempt(self, session_id: str) -> tuple[Session | None, list[sqlite3.Row]]:
        with self._transaction() as connection:
            state = Checkpoint.read(connection, session_id)
            if state is None:
                return None, []
            return self._checked_result(state.session, list(state.tasks))

    # ------------------------------------------------------------------ sessions
    def create_session(
        self,
        student_name: str,
        tasks: Iterable[Task],
        started_at: float,
        deadline: float,
        client_ip: str | None,
        exam_id: str = "abramyan",
        guard_level: str = "web",
    ) -> tuple[str, str]:
        kiosk = guard_level != "web"
        session_id = secrets.token_hex(KIOSK_ID_BYTES if kiosk else 12)
        token = secrets.token_urlsafe(32)
        task_list = list(tasks)
        with self._transaction(new_kiosk=session_id if kiosk else None) as connection:
            if kiosk and connection.execute(
                "SELECT 1 FROM sessions WHERE status = 'active' LIMIT 1"
            ).fetchone():
                raise KioskOccupied
            if kiosk:
                with self._notice_lock:
                    self._watched_session = session_id
                    self._window_notice = None
            connection.execute(
                "INSERT INTO sessions (id, token_hash, student_name, started_at, deadline, "
                "last_seen, total_tasks, client_ip, exam_id, guard_level) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    session_id,
                    hash_token(token),
                    student_name,
                    started_at,
                    deadline,
                    started_at,
                    len(task_list),
                    client_ip,
                    exam_id,
                    guard_level,
                ),
            )
            for position, task in enumerate(task_list):
                connection.execute(
                    "INSERT INTO session_tasks (session_id, task_id, block, position, "
                    "total_tests, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (session_id, task.id, task.block, position, task.total_tests, started_at),
                )
            connection.execute(
                "INSERT INTO events (session_id, kind, detail, created_at) VALUES (?, ?, ?, ?)",
                (session_id, "started", None, started_at),
            )
        return session_id, token

    def get_session(self, session_id: str) -> Session | None:
        return self._attempt(session_id)[0]

    def authenticate(self, session_id: str, token: str) -> Session | None:
        row = self.get_session(session_id)
        if row is None:
            return None
        if not isinstance(row["token_hash"], str) or not secrets.compare_digest(
            row["token_hash"].encode(), hash_token(token).encode()
        ):
            return None
        return row

    def get_session_tasks(self, session_id: str) -> list[sqlite3.Row]:
        return self._attempt(session_id)[1]

    def get_session_task(self, session_id: str, task_id: str) -> sqlite3.Row | None:
        return next((row for row in self.get_session_tasks(session_id) if row["task_id"] == task_id), None)

    def active_kiosk_session(self) -> Session | None:
        with self._notice_lock:
            session_id = self._watched_session
        if session_id is None:
            return None
        row = self.get_session(session_id)
        return row if row and row["status"] == "active" else None

    def watches(self, session_id: str) -> bool:
        with self._notice_lock:
            return self._watched_session == session_id

    def close_interrupted_kiosks(self) -> None:
        """Only called on a fresh startup under the desktop instance lock."""
        with self._lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            interrupted = connection.execute(
                "SELECT id FROM sessions WHERE status = 'active' AND "
                "(guard_level IN ('hard', 'focus', 'off') OR result_mac IS NOT NULL OR length(id) = ?)",
                (2 * KIOSK_ID_BYTES,),
            ).fetchall()
            for row in interrupted:
                before = Checkpoint.read(connection, row["id"])
                verified = before is not None and before.matches(self._result_key, None)
                self._ban(connection, row["id"], "guard_lost", now())
                if verified:
                    self._seal(connection, row["id"])
            completed = dict(connection.execute("SELECT id, result_mac FROM sessions"))
            connection.commit()
            self._completed = completed
            self._archive_pinned = True

    def report_window_violation(self, reason: str) -> bool:
        # Native callbacks never wait for SQLite or the browser. Latch the
        # first observation even if the window is restored before the next poll.
        with self._notice_lock:
            if self._watched_session is not None and self._window_notice is None:
                self._window_notice = (self._watched_session, now(), reason)
                return True
            return False

    def window_violation_pending(self, session_id: str) -> bool:
        with self._notice_lock:
            return self._window_notice is not None and self._window_notice[0] == session_id

    def _apply_window_notice(self, connection: sqlite3.Connection) -> None:
        with self._notice_lock:
            notice = self._window_notice
        if notice is None:
            return
        session_id, at, reason = notice
        if connection.execute(
            "SELECT 1 FROM sessions WHERE id = ? AND status = 'active' AND deadline > ?",
            (session_id, at),
        ).fetchone():
            self._ban(connection, session_id, reason, at)

    def claim_page(self, session_id: str, page_key: str) -> bool:
        """Only the first rendering may issue a key for an active session."""
        with self._transaction() as connection:
            claimed = connection.execute(
                "UPDATE sessions SET tab_id = ? WHERE id = ? AND status = 'active' "
                "AND tab_id IS NULL",
                (hash_token(page_key), session_id),
            )
            if claimed.rowcount:
                return True
            self._ban(connection, session_id, "duplicate_tab", now())
            return False

    def heartbeat(
        self, session_id: str, at: float, grace: float, ready: bool, sequence: int,
    ) -> bool:
        with self._transaction() as connection:
            return connection.execute(
                "UPDATE sessions SET last_seen = MAX(last_seen, ?), page_ready = ?, "
                "heartbeat_seq = heartbeat_seq + 1 "
                "WHERE id = ? AND status = 'active' AND deadline > ? "
                "AND last_seen >= ? AND tab_id IS NOT NULL AND page_ready <= ? "
                "AND heartbeat_seq = ?",
                (at, int(ready), session_id, at, at - grace, int(ready), sequence),
            ).rowcount == 1

    def save_code(
        self,
        session_id: str,
        task_id: str,
        code: str,
        at: float | None = None,
        language: str | None = None,
    ) -> bool:
        at = now() if at is None else at
        with self._transaction() as connection:
            return connection.execute(
                "UPDATE session_tasks SET code = ?, language = COALESCE(?, language), "
                "updated_at = ? WHERE session_id = ? AND task_id = ? "
                "AND EXISTS (SELECT 1 FROM sessions WHERE id = ? AND status = 'active' "
                "AND deadline > ?)",
                (code, language, at, session_id, task_id, session_id, at),
            ).rowcount == 1

    def add_event(self, session_id: str, kind: str, detail: str | None = None) -> None:
        with self._lock, self._connection() as connection:
            connection.execute(
                "INSERT INTO events (session_id, kind, detail, created_at) VALUES (?, ?, ?, ?)",
                (session_id, kind, detail, now()),
            )

    # ------------------------------------------------------------------ attempts
    def consume_attempt(
        self,
        session_id: str,
        task_id: str,
        at: float,
        max_attempts: int,
    ) -> tuple[int | None, str | None]:
        """Reserve one attempt.

        Returns ``(attempt_number, error)``. The attempt is consumed even if the
        submitted program later crashes or times out.
        """
        with self._transaction() as connection:
            session = connection.execute(
                "SELECT status, deadline FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if session is None:
                return None, "not_found"
            if session["status"] != "active":
                return None, "not_active"
            if session["deadline"] <= at:
                return None, "timeout"
            task = connection.execute(
                "SELECT attempts_used, solved, checking FROM session_tasks "
                "WHERE session_id = ? AND task_id = ?",
                (session_id, task_id),
            ).fetchone()
            if task is None:
                return None, "task_not_found"
            if task["checking"]:
                return None, "checking"
            if task["solved"]:
                return None, "solved"
            if task["attempts_used"] >= max_attempts:
                return None, "attempts_exhausted"
            attempt = int(task["attempts_used"]) + 1
            connection.execute(
                "UPDATE session_tasks SET attempts_used = ?, updated_at = ?, checking = 1 "
                "WHERE session_id = ? AND task_id = ?",
                (attempt, at, session_id, task_id),
            )
            return attempt, None

    def abort_check(self, session_id: str, task_id: str, attempt: int) -> None:
        with self._transaction() as connection:
            connection.execute(
                "UPDATE session_tasks SET checking = 0 WHERE session_id = ? "
                "AND task_id = ? AND attempts_used = ?",
                (session_id, task_id, attempt),
            )

    def record_result(
        self,
        session_id: str,
        task_id: str,
        attempt: int,
        passed: int,
        total: int,
        error_kind: str | None,
        duration_ms: int,
        code: str,
        at: float | None = None,
    ) -> bool:
        with self._transaction() as connection:
            at = now() if at is None else at
            # Reserve, complete or cancel each attempt exactly once. A late
            # result cannot change a closed exam or replace a newer submission.
            current = connection.execute(
                "UPDATE session_tasks SET checking = 0 WHERE session_id = ? AND task_id = ? "
                "AND checking = 1 AND attempts_used = ? AND total_tests = ? "
                "AND EXISTS (SELECT 1 FROM sessions WHERE id = ? AND status = 'active' "
                "AND deadline > ?)",
                (session_id, task_id, attempt, total, session_id, at),
            )
            if current.rowcount != 1:
                return False
            connection.execute(
                "INSERT INTO runs (session_id, task_id, attempt, passed, total, error_kind, "
                "duration_ms, created_at, code) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (session_id, task_id, attempt, passed, total, error_kind, duration_ms, at, code),
            )
            connection.execute(
                "UPDATE session_tasks SET best_passed = MAX(best_passed, ?), "
                "solved = CASE WHEN ? = total_tests THEN 1 ELSE solved END, "
                "code = ?, updated_at = ? WHERE session_id = ? AND task_id = ?",
                (passed, passed, code, at, session_id, task_id),
            )
            connection.execute(
                "UPDATE sessions SET score = "
                "(SELECT COUNT(*) FROM session_tasks WHERE session_id = ? AND solved = 1) "
                "WHERE id = ?",
                (session_id, session_id),
            )
            return True

    def finish_session(self, session_id: str, reason: str, at: float | None = None) -> None:
        at = now() if at is None else at
        with self._transaction() as connection:
            connection.execute(
                "UPDATE sessions SET status = 'finished', finished_at = ?, finish_reason = ?, "
                "score = (SELECT COUNT(*) FROM session_tasks WHERE session_id = ? AND solved = 1) "
                "WHERE id = ? AND status = 'active'",
                (at, reason, session_id, session_id),
            )

    @staticmethod
    def _ban(connection: sqlite3.Connection, session_id: str, reason: str, at: float) -> None:
        changed = connection.execute(
            "UPDATE sessions SET status = 'banned', banned_at = ?, ban_reason = ?, "
            "finished_at = ?, finish_reason = 'banned' "
            "WHERE id = ? AND status = 'active'",
            (at, reason, at, session_id),
        )
        if changed.rowcount:
            connection.execute(
                "INSERT INTO events (session_id, kind, detail, created_at) VALUES (?, ?, ?, ?)",
                (session_id, "banned", reason, at),
            )

    def ban_session(self, session_id: str, reason: str, at: float | None = None) -> None:
        with self._transaction() as connection:
            self._ban(connection, session_id, reason, now() if at is None else at)

    # ------------------------------------------------------------------ sweep/results
    def sweep(self, at: float, grace_seconds: float) -> None:
        # Keep the check and the transition in the same transaction. An overdue
        # heartbeat cannot be revived by a save or a delayed browser request.
        with self._transaction() as connection:
            stale = connection.execute(
                "SELECT id FROM sessions WHERE status = 'active' AND last_seen < ? "
                "AND (result_mac IS NULL OR id = ?) "
                "AND (deadline > ? OR (tab_id IS NOT NULL AND last_seen + ? < deadline))",
                (at - grace_seconds, self._watched_session, at, grace_seconds),
            ).fetchall()
            for row in stale:
                self._ban(connection, row["id"], "browser_closed", at)
            connection.execute(
                "UPDATE sessions SET status = 'finished', finished_at = deadline, "
                "finish_reason = 'timeout' "
                "WHERE status = 'active' AND deadline <= ? AND (result_mac IS NULL OR id = ?)",
                (at, self._watched_session),
            )

    def results(self, limit: int = 500) -> tuple[list[Session], dict[str, list[sqlite3.Row]]]:
        """Check status and task marks from one snapshot for both teacher views."""
        with self._transaction() as connection:
            sessions = list(
                connection.execute(
                    "SELECT * FROM sessions ORDER BY started_at DESC LIMIT ?", (limit,)
                )
            )
            mapping = self._tasks_for_many(connection, [session["id"] for session in sessions])
            checked = []
            for session in sessions:
                session_id = session["id"]
                result, mapping[session_id] = self._checked_result(session, mapping[session_id])
                checked.append(result)
            return checked, mapping

    def list_sessions(self, limit: int = 500) -> list[Session]:
        return self.results(limit)[0]

    @staticmethod
    def _tasks_for_many(
        connection: sqlite3.Connection, session_ids: list[str],
    ) -> dict[str, list[sqlite3.Row]]:
        if not session_ids:
            return {}
        placeholders = ",".join("?" for _ in session_ids)
        rows = connection.execute(
            f"SELECT * FROM session_tasks WHERE session_id IN ({placeholders}) "
            "ORDER BY session_id, position, task_id",
            session_ids,
        )
        result: dict[str, list[sqlite3.Row]] = {session_id: [] for session_id in session_ids}
        for row in rows:
            result[row["session_id"]].append(row)
        return result

    def count_runs(self, session_id: str) -> int:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS n FROM runs WHERE session_id = ?", (session_id,)
            ).fetchone()
            return int(row["n"]) if row else 0


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row}
