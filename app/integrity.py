"""Kiosk checkpoints held by the server and local authentication of saved results."""

from __future__ import annotations

import hmac
import json
import os
import secrets
import sqlite3
from dataclasses import dataclass
from pathlib import Path


def load_result_key(directory: Path) -> bytes:
    """Keep the per-installation key out of the source, database and browser."""
    path = directory / ".result-key"
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        key = path.read_bytes()
        if len(key) != 32:
            raise ValueError("Повреждён ключ проверки результатов экзамена")
        return key
    key = secrets.token_bytes(32)
    with os.fdopen(fd, "wb") as stream:
        stream.write(key)
    return key


@dataclass(frozen=True)
class Checkpoint:
    """One consistent SQLite snapshot. Rows returned by sqlite3 are immutable."""

    session: sqlite3.Row
    tasks: tuple[sqlite3.Row, ...]

    @classmethod
    def read(cls, connection: sqlite3.Connection, session_id: str) -> Checkpoint | None:
        session = connection.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if session is None:
            return None
        tasks = connection.execute(
            "SELECT * FROM session_tasks WHERE session_id = ? ORDER BY position, task_id",
            (session_id,),
        )
        return cls(session, tuple(tasks))

    def mac(self, key: bytes) -> bytes:
        # Stable across schema column order and independent of the UI locale.
        session = dict(self.session)
        session.pop("result_mac")
        data = json.dumps(
            ["exam-result-v1", session, [dict(task) for task in self.tasks]],
            sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False,
        )
        return hmac.digest(key, data.encode("utf-8"), "sha256")

    def matches(self, key: bytes, expected: bytes | None) -> bool:
        stored = self.session["result_mac"]
        if not isinstance(stored, bytes) or len(stored) != 32:
            return False
        if expected is not None and (not isinstance(expected, bytes) or not hmac.compare_digest(stored, expected)):
            return False
        try:
            return hmac.compare_digest(stored, self.mac(key))
        except (TypeError, ValueError):
            # A BLOB or a non-finite value in a text/number field is invalid.
            return False

    def restore(self, connection: sqlite3.Connection) -> None:
        """Recover the last committed work before invalidating an altered attempt."""
        # Never REPLACE the parent row: that would cascade to runs and events.
        connection.execute(
            "INSERT INTO sessions (id, token_hash, student_name, started_at, deadline, "
            "last_seen, total_tasks, exam_id, guard_level) VALUES (:id, :token_hash, "
            ":student_name, :started_at, :deadline, :last_seen, :total_tasks, :exam_id, :guard_level) "
            "ON CONFLICT(id) DO NOTHING", dict(self.session),
        )
        connection.execute(
            "UPDATE sessions SET token_hash=:token_hash, student_name=:student_name, "
            "started_at=:started_at, deadline=:deadline, finished_at=:finished_at, "
            "status=:status, finish_reason=:finish_reason, ban_reason=:ban_reason, "
            "banned_at=:banned_at, last_seen=:last_seen, score=:score, total_tasks=:total_tasks, "
            "client_ip=:client_ip, tab_id=:tab_id, page_ready=:page_ready, heartbeat_seq=:heartbeat_seq, "
            "guard_level=:guard_level, exam_id=:exam_id, result_mac=:result_mac WHERE id=:id",
            dict(self.session),
        )
        connection.execute("DELETE FROM session_tasks WHERE session_id = ?", (self.session["id"],))
        connection.executemany(
            "INSERT INTO session_tasks (session_id, task_id, block, position, code, language, "
            "attempts_used, best_passed, total_tests, solved, checking, updated_at) VALUES "
            "(:session_id, :task_id, :block, :position, :code, :language, :attempts_used, "
            ":best_passed, :total_tests, :solved, :checking, :updated_at)",
            (dict(task) for task in self.tasks),
        )
