from __future__ import annotations

import random
import sqlite3
from collections import Counter
from pathlib import Path

import pytest

from app.config import Settings
from app.db import Repository
from app.exam import attempts_limit, build_exam_view, choose_tasks, start_exam
from app.grading import compare_output
from app.tasks import BLOCK_ORDER, get_exam


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path, teacher_token="test-token")


@pytest.fixture
def repo(settings: Settings) -> Repository:
    return Repository(settings.db_path)


def test_choose_tasks_one_per_block() -> None:
    tasks = choose_tasks()
    assert len(tasks) == 5
    assert {task.block for task in tasks} == set(BLOCK_ORDER)


def test_kaggle_ticket_covers_every_course() -> None:
    tasks = choose_tasks("kaggle", rng=random.Random(11))
    assert len(tasks) == 17
    assert {task.block for task in tasks} == {
        section.id for section in get_exam("kaggle").sections
    }


def test_codewars_ticket_has_requested_kyu_distribution() -> None:
    tasks = choose_tasks("codewars", rng=random.Random(7))
    assert len(tasks) == 10
    assert Counter(task.block for task in tasks) == {
        "cw-8kyu": 3,
        "cw-7kyu": 3,
        "cw-6kyu": 2,
        "cw-5kyu": 2,
    }


def test_session_authentication_and_view(repo: Repository, settings: Settings) -> None:
    session_id, token = start_exam(repo, settings, "  Анна  ", "127.0.0.1", at=1000.0)
    session = repo.authenticate(session_id, token)
    assert session is not None
    assert session["student_name"] == "Анна"
    assert session["status"] == "active"
    assert repo.authenticate(session_id, "wrong") is None

    tasks = repo.get_session_tasks(session_id)
    assert len(tasks) == 5
    view = build_exam_view(session, tasks, settings, at=1010.0)
    assert view["remaining_seconds"] == 30 * 60 - 10
    assert all(task["attempts_left"] == 15 for task in view["tasks"])
    assert all("tests" not in task for task in view["tasks"])


def test_attempts_and_scoring(repo: Repository, settings: Settings) -> None:
    session_id, _ = start_exam(repo, settings, "Иван", None, at=1000.0)
    task_id = repo.get_session_tasks(session_id)[0]["task_id"]

    attempt, error = repo.consume_attempt(session_id, task_id, 1001.0, 10)
    assert (attempt, error) == (1, None)
    repo.record_result(
        session_id,
        task_id,
        attempt=attempt or 0,
        passed=3,
        total=8,
        error_kind="wrong_answer",
        duration_ms=120,
        code="print(1)",
        at=1001.5,
    )
    row = repo.get_session_task(session_id, task_id)
    assert row is not None
    assert row["attempts_used"] == 1
    assert row["best_passed"] == 3
    assert row["solved"] == 0
    assert repo.get_session(session_id)["score"] == 0

    attempt, error = repo.consume_attempt(session_id, task_id, 1002.0, 10)
    repo.record_result(
        session_id,
        task_id,
        attempt=attempt or 0,
        passed=8,
        total=8,
        error_kind=None,
        duration_ms=120,
        code="print(2)",
        at=1002.5,
    )
    assert repo.get_session_task(session_id, task_id)["solved"] == 1
    assert repo.get_session(session_id)["score"] == 1

    attempt, error = repo.consume_attempt(session_id, task_id, 1003.0, 10)
    assert attempt is None
    assert error == "solved"


def test_attempt_limit(repo: Repository, settings: Settings) -> None:
    session_id, _ = start_exam(repo, settings, "Пётр", None, at=1000.0)
    task_id = repo.get_session_tasks(session_id)[0]["task_id"]
    for _ in range(3):
        attempt, error = repo.consume_attempt(session_id, task_id, 1001.0, 3)
        assert error is None
        assert attempt is not None
        repo.abort_check(session_id, task_id, attempt)
    attempt, error = repo.consume_attempt(session_id, task_id, 1001.0, 3)
    assert attempt is None
    assert error == "attempts_exhausted"


def test_finish_and_ban(repo: Repository, settings: Settings) -> None:
    session_id, _ = start_exam(repo, settings, "Ольга", None, at=1000.0)
    repo.finish_session(session_id, "submitted", at=1100.0)
    session = repo.get_session(session_id)
    assert session["status"] == "finished"
    assert session["finish_reason"] == "submitted"

    other_id, _ = start_exam(repo, settings, "Сергей", None, at=1000.0)
    repo.ban_session(other_id, "tab_switch", at=1010.0)
    other = repo.get_session(other_id)
    assert other["status"] == "banned"
    assert other["ban_reason"] == "tab_switch"


def test_sweep_expires_and_bans(repo: Repository, settings: Settings) -> None:
    expired_id, _ = start_exam(repo, settings, "A", None, at=1000.0)
    repo.sweep(at=2900.0, grace_seconds=35.0)
    assert repo.get_session(expired_id)["status"] == "finished"
    assert repo.get_session(expired_id)["finish_reason"] == "timeout"

    stale_id, _ = start_exam(repo, settings, "B", None, at=3000.0)
    assert repo.claim_page(stale_id, "test-page")
    assert repo.heartbeat(stale_id, 3020.0, 35.0, ready=True, sequence=0)
    repo.sweep(at=3600.0, grace_seconds=35.0)
    assert repo.get_session(stale_id)["status"] == "banned"
    assert repo.get_session(stale_id)["ban_reason"] == "browser_closed"


def test_per_exam_attempt_limits(settings: Settings) -> None:
    assert attempts_limit("kaggle", settings) == 15
    assert attempts_limit("abramyan", settings) == 15
    assert attempts_limit("codewars", settings) == 15
    override = Settings(
        data_dir=settings.data_dir,
        teacher_token=settings.teacher_token,
        attempts_per_task=10,
    )
    assert attempts_limit("abramyan", override) == 10


def test_old_schema_gets_language_column(tmp_path: Path) -> None:
    path = tmp_path / "old.sqlite3"
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE session_tasks ("
        "session_id TEXT, task_id TEXT, block TEXT, position INTEGER, "
        "code TEXT, attempts_used INTEGER, best_passed INTEGER, "
        "total_tests INTEGER, solved INTEGER, updated_at REAL)"
    )
    connection.commit()
    connection.close()
    Repository(path)
    connection = sqlite3.connect(path)
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(session_tasks)")
    }
    connection.close()
    assert "language" in columns


def test_output_comparison() -> None:
    assert compare_output("1 2 3", "1\n2 3\n")
    assert compare_output("1.0 2.5", "1 2.500000")
    assert compare_output("True", "True")
    assert compare_output("42", "DEBUG: value=42\n42")
    assert not compare_output("True", "False")
    assert not compare_output("1 2", "1 2 3")
    assert not compare_output("1.0", "1.1")
    assert not compare_output("1", "1\nподсказка")


def test_output_comparison_json_mode() -> None:
    assert compare_output('"a b"', '"a b"', json_mode=True)
    assert compare_output('["Hello","hEllo"]', '["Hello", "hEllo"]', json_mode=True)
    assert compare_output('{"value": 1.0000001}', '{"value": 1}', json_mode=True)
    assert compare_output('"42"', '"42"', json_mode=True)
    # Whitespace inside JSON strings is significant.
    assert not compare_output('"a b"', '"a  b"', json_mode=True)
    assert not compare_output('"ha ha "', '"ha ha"', json_mode=True)
    assert not compare_output('["  *  "]', '[" * "]', json_mode=True)
    assert not compare_output('"x"', '"y"', json_mode=True)
    assert not compare_output('"x"', "x", json_mode=True)

def test_exam_durations_and_task_sets(repo: Repository, settings: Settings) -> None:
    for exam_id, minutes, count in (
        ("abramyan", 30, 5),
        ("codewars", 60, 10),
        ("kaggle", 90, 17),
    ):
        session_id, _ = start_exam(
            repo, settings, f"Student {exam_id}", None, at=1000.0, exam_id=exam_id
        )
        session = repo.get_session(session_id)
        assert session is not None
        assert session["exam_id"] == exam_id
        assert int(session["deadline"] - session["started_at"]) == minutes * 60
        rows = repo.get_session_tasks(session_id)
        assert len(rows) == count
        if exam_id == "abramyan":
            assert len({row["block"] for row in rows}) == 5
        if exam_id == "codewars":
            assert len({row["block"] for row in rows}) == 4
        if exam_id == "kaggle":
            assert len({row["block"] for row in rows}) == 17


def test_simultaneous_runs_reserve_one_attempt(repo: Repository, settings: Settings) -> None:
    from concurrent.futures import ThreadPoolExecutor

    session_id, _ = start_exam(repo, settings, "Анна", None, at=1000)
    task = repo.get_session_tasks(session_id)[0]

    def reserve(_):
        return repo.consume_attempt(session_id, task["task_id"], 1001, 15)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(reserve, range(16)))
    assert results.count((1, None)) == 1
    assert results.count((None, "checking")) == 15
    total = task["total_tests"]
    args = (session_id, task["task_id"], 1, total, total, None, 25, "answer")
    assert repo.record_result(*args, at=1002)
    assert not repo.record_result(*args, at=1003)
    assert repo.get_session(session_id)["score"] == 1
    assert repo.count_runs(session_id) == 1


@pytest.mark.parametrize("reason", ["timeout", "submitted", "window_minimized"])
def test_closed_attempt_rejects_late_grades_and_saves(repo, settings, reason) -> None:
    session_id, _ = start_exam(repo, settings, "Анна", None, at=1000)
    task = repo.get_session_tasks(session_id)[0]
    task_id, total = task["task_id"], task["total_tests"]
    assert repo.consume_attempt(session_id, task_id, 1002, 15) == (1, None)
    if reason == "submitted":
        repo.finish_session(session_id, reason, at=1003)
    elif reason == "window_minimized":
        repo.ban_session(session_id, reason, at=1003)
    at = repo.get_session(session_id)["deadline"] if reason == "timeout" else 1004
    assert not repo.record_result(session_id, task_id, 1, total, total, None, 25, "answer", at=at)
    assert not repo.save_code(session_id, task_id, "late", at=at)
    assert repo.get_session(session_id)["score"] == 0
    assert repo.get_session_task(session_id, task_id)["code"] == ""
    assert repo.count_runs(session_id) == 0


def test_native_notice_is_applied_once_before_timeout(repo, settings, monkeypatch) -> None:
    from dataclasses import replace

    kiosk = replace(settings, desktop_mode=True)
    assert not repo.report_window_violation("focus_lost")
    session_id, _ = start_exam(repo, kiosk, "Иван", None, at=1000)
    deadline = repo.get_session(session_id)["deadline"]
    monkeypatch.setattr("app.db.now", lambda: deadline - 0.01)
    assert repo.report_window_violation("window_minimized")
    monkeypatch.setattr("app.db.now", lambda: deadline + 0.01)
    assert not repo.report_window_violation("window_hidden")
    repo.sweep(at=deadline + 1, grace_seconds=35)
    repo.sweep(at=deadline + 2, grace_seconds=35)
    session = repo.get_session(session_id)
    assert session["ban_reason"] == "window_minimized"
    assert session["banned_at"] < deadline
    with sqlite3.connect(repo.path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM events WHERE session_id = ? AND kind = 'banned'", (session_id,)
        ).fetchone()
        assert count == (1,)


def test_late_notification_does_not_invalidate_finished_exam(repo, settings, monkeypatch) -> None:
    from dataclasses import replace

    kiosk = replace(settings, desktop_mode=True)
    session_id, _ = start_exam(repo, kiosk, "Иван", None, at=1000)
    deadline = repo.get_session(session_id)["deadline"]
    assert repo.claim_page(session_id, "first")
    assert repo.heartbeat(session_id, deadline - 1, 2000, True, sequence=0)
    monkeypatch.setattr("app.db.now", lambda: deadline + 0.01)
    assert repo.report_window_violation("window_hidden")
    repo.sweep(deadline + 1, 35)
    assert repo.get_session(session_id)["finish_reason"] == "timeout"


def test_elapsed_time_ignores_wall_clock_changes(monkeypatch) -> None:
    from app import db

    start = db.now()
    monkeypatch.setattr(db.time, "time", lambda: start - 86400)
    assert start <= db.now() < start + 5
    monkeypatch.setattr(db.time, "time", lambda: start + 86400)
    assert start <= db.now() < start + 5


def test_malformed_function_values_do_not_interrupt_grading() -> None:
    assert not compare_output("[]", "[" * 1500 + "]" * 1500, json_mode=True)
    assert not compare_output("4.25", "9" * 500, json_mode=True)


def test_restart_only_closes_interrupted_kiosks(repo, settings) -> None:
    from dataclasses import replace

    kiosk = replace(settings, desktop_mode=True)
    session_id, _ = start_exam(repo, kiosk, "Иван", None, at=1000)
    web_id, _ = start_exam(repo, settings, "Анна", None, at=1000)
    completed_id, _ = start_exam(repo, settings, "Ольга", None, at=1000)
    repo.finish_session(completed_id, "submitted", at=1002)
    assert repo.active_kiosk_session()["id"] == session_id
    reopened = Repository(settings.db_path)
    reopened.close_interrupted_kiosks()
    assert reopened.get_session(session_id)["ban_reason"] == "guard_lost"
    assert reopened.get_session(web_id)["status"] == "active"
    assert reopened.get_session(completed_id)["status"] == "finished"
    assert reopened.active_kiosk_session() is None


def test_only_one_parallel_heartbeat_can_advance_the_counter(repo, settings) -> None:
    from concurrent.futures import ThreadPoolExecutor

    session_id, _ = start_exam(repo, settings, "Анна", None, at=1000)
    assert repo.claim_page(session_id, "page-key")

    def confirm(i):
        return repo.heartbeat(session_id, 1001 + i, 35, True, sequence=0)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(confirm, range(16)))
    assert results.count(True) == 1
    assert repo.get_session(session_id)["last_seen"] == 1001 + results.index(True)
    assert repo.get_session(session_id)["heartbeat_seq"] == 1


def test_suspend_time_counts_towards_browser_timeout(repo, settings, monkeypatch) -> None:
    from app import db

    start = db.now()
    session_id, _ = start_exam(repo, settings, "Анна", None, at=start)
    assert repo.claim_page(session_id, "visible-page")
    assert repo.heartbeat(session_id, start, 35, True, sequence=0)
    elapsed = db._elapsed_time()
    monkeypatch.setattr(db.time, "CLOCK_BOOTTIME", 7, raising=False)
    monkeypatch.setattr(db.time, "clock_gettime", lambda _: elapsed + 40, raising=False)
    repo.sweep(at=db.now(), grace_seconds=35)
    assert repo.get_session(session_id)["ban_reason"] == "browser_closed"


def test_existing_results_survive_proctoring_migration(tmp_path) -> None:
    path = tmp_path / "existing.sqlite3"
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            "CREATE TABLE sessions (id TEXT PRIMARY KEY, status TEXT, last_seen REAL, "
            "student_name TEXT, score INTEGER, exam_id TEXT, tab_id TEXT);"
            "INSERT INTO sessions VALUES ('old', 'finished', 1000, 'Анна', 3, 'abramyan', 'old-tab');"
        )
    finally:
        connection.close()
    Repository(path)
    row = Repository(path).get_session("old")
    assert (row["status"], row["score"], row["student_name"]) == ("finished", 3, "Анна")
    assert (row["page_ready"], row["heartbeat_seq"], row["guard_level"]) == (0, 0, "unknown")

