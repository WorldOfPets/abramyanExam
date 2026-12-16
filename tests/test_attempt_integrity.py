"""Use only synthetic exams in disposable SQLite databases."""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest

from app.config import Settings
from app.db import Repository, now
from app.exam import start_exam


@pytest.fixture
def kiosk(tmp_path):
    settings = Settings(data_dir=tmp_path, desktop_mode=True, teacher_token="teacher")
    repo = Repository(settings.db_path)
    session_id, _ = start_exam(repo, settings, "Анна", None, at=now())
    assert repo.claim_page(session_id, "page")
    assert repo.heartbeat(session_id, now(), 35, True, 0)
    task = repo.get_session_tasks(session_id)[0]
    assert repo.save_code(session_id, task["task_id"], "print(42)")
    return settings, repo, session_id, task["task_id"]


def change(repo, sql, *args):
    with closing(sqlite3.connect(repo.path)) as db, db:
        db.execute(sql, args)


@pytest.mark.parametrize("sql", [
    "UPDATE sessions SET status='finished', score=5",
    "UPDATE sessions SET guard_level='off', deadline=deadline+3600",
    "UPDATE sessions SET page_ready=0, heartbeat_seq=0, last_seen=last_seen+600",
    "UPDATE sessions SET student_name='Другое имя', token_hash='changed', tab_id=NULL",
    "UPDATE sessions SET result_mac=NULL",
    "UPDATE session_tasks SET solved=1, best_passed=total_tests",
    "UPDATE session_tasks SET code='changed', attempts_used=1",
    "DELETE FROM session_tasks",
    "DELETE FROM sessions",
])
def test_changed_live_data_cannot_be_submitted_or_graded(kiosk, sql) -> None:
    settings, repo, session_id, task_id = kiosk
    before = repo.get_session(session_id)
    change(repo, sql)
    repo.finish_session(session_id, "submitted")
    assert not repo.heartbeat(session_id, now(), 35, True, 1)
    assert repo.consume_attempt(session_id, task_id, now(), 2) == (None, "not_active")
    for source in (repo, Repository(settings.db_path)):
        after = source.get_session(session_id)
        assert after["status"] == "banned"
        assert after["ban_reason"] == "integrity_lost"
        for field in ("guard_level", "student_name", "deadline", "heartbeat_seq", "token_hash", "score"):
            assert after[field] == before[field]
        assert source.get_session_task(session_id, task_id)["code"] == "print(42)"
        assert len(source.get_session_tasks(session_id)) == before["total_tasks"]


def test_replaying_a_valid_earlier_checkpoint_is_detected(kiosk) -> None:
    _, repo, session_id, _ = kiosk
    old = repo.get_session(session_id)
    assert repo.heartbeat(session_id, now(), 35, True, 1)
    change(repo, "UPDATE sessions SET last_seen=?, heartbeat_seq=?, result_mac=?",
           old["last_seen"], old["heartbeat_seq"], old["result_mac"])
    repo.sweep(now(), 35)
    current = repo.get_session(session_id)
    assert current["heartbeat_seq"] == 2
    assert current["ban_reason"] == "integrity_lost"


def test_first_native_notice_survives_tampering_and_restart(kiosk) -> None:
    settings, repo, session_id, _ = kiosk
    assert repo.report_window_violation("window_minimized")
    change(repo, "UPDATE sessions SET status='finished', score=5")
    repo.sweep(now(), 35)
    change(repo, "UPDATE sessions SET status='active', ban_reason=NULL")
    assert not repo.heartbeat(session_id, now(), 35, True, 1)
    row = Repository(settings.db_path).get_session(session_id)
    assert (row["status"], row["ban_reason"], row["score"]) == ("banned", "window_minimized", 0)
    with closing(sqlite3.connect(repo.path)) as db:
        assert db.execute("SELECT COUNT(*) FROM events WHERE kind='banned'").fetchone()[0] == 1


def test_incomplete_write_does_not_replace_the_last_checkpoint(kiosk, monkeypatch) -> None:
    _, repo, session_id, task_id = kiosk

    def failed(*args):
        raise sqlite3.OperationalError("simulated write failure")

    with monkeypatch.context() as patch:
        patch.setattr(repo, "_seal", failed)
        with pytest.raises(sqlite3.OperationalError):
            repo.save_code(session_id, task_id, "print(43)")
    assert repo.get_session_task(session_id, task_id)["code"] == "print(42)"
    assert repo.heartbeat(session_id, now(), 35, True, 1)


@pytest.mark.parametrize("sql", [
    "UPDATE sessions SET status='finished', score=5, ban_reason=NULL",
    "UPDATE sessions SET guard_level='web', result_mac=NULL",
    "UPDATE sessions SET result_mac=zeroblob(32)",
    "UPDATE session_tasks SET best_passed=total_tests, solved=1",
    "UPDATE session_tasks SET code=zeroblob(4)",
    "DELETE FROM session_tasks",
])
def test_saved_result_is_checked_before_display_or_export(kiosk, sql) -> None:
    settings, repo, session_id, _ = kiosk
    repo.ban_session(session_id, "focus_lost")
    change(repo, sql)
    reopened = Repository(settings.db_path)
    attempts, mapping = reopened.results()
    assert attempts[0]["status"] == "banned"
    assert attempts[0]["ban_reason"] == "integrity_lost"
    assert attempts[0]["score"] == 0
    assert not mapping[session_id]
    assert reopened.get_session(session_id)["ban_reason"] == "integrity_lost"
    assert not reopened.get_session_tasks(session_id)


def test_valid_results_survive_grading_new_exam_and_restart(kiosk) -> None:
    settings, repo, session_id, task_id = kiosk
    task = repo.get_session_task(session_id, task_id)
    total = task["total_tests"]
    assert repo.consume_attempt(session_id, task_id, now(), 2) == (1, None)
    assert repo.record_result(session_id, task_id, 1, total, total, None, 12, "print(42)")
    repo.finish_session(session_id, "submitted")
    next_id, _ = start_exam(repo, settings, "Борис", None, at=now())
    assert repo.get_session(session_id)["score"] == 1
    repo.finish_session(next_id, "submitted")
    reopened = Repository(settings.db_path)
    for sid, score in ((session_id, 1), (next_id, 0)):
        row = reopened.get_session(sid)
        assert (row["status"], row["score"], row["guard_level"]) == ("finished", score, "hard")
        assert len(row["result_mac"]) == 32
    assert reopened.get_session_task(session_id, task_id)["solved"] == 1


def test_closed_exam_keeps_its_mac_when_old_grading_worker_returns(kiosk) -> None:
    settings, repo, session_id, task_id = kiosk
    assert repo.consume_attempt(session_id, task_id, now(), 2) == (1, None)
    repo.ban_session(session_id, "window_hidden")
    next_id, _ = start_exam(repo, settings, "Борис", None, at=now())
    repo.abort_check(session_id, task_id, 1)
    assert repo.get_session(next_id)["status"] == "active"
    saved = Repository(settings.db_path)
    assert saved.get_session(session_id)["ban_reason"] == "window_hidden"
    assert saved.get_session_task(session_id, task_id)["checking"] == 0


def test_database_schema_cannot_run_extra_actions_during_a_checkpoint(kiosk) -> None:
    _, repo, session_id, _ = kiosk
    change(repo, "CREATE TRIGGER unexpected AFTER UPDATE OF heartbeat_seq ON sessions "
                 "BEGIN UPDATE sessions SET score=5; END")
    assert repo.heartbeat(session_id, now(), 35, True, 1)
    assert repo.get_session(session_id)["score"] == 0


def test_removed_key_does_not_make_saved_scores_trusted_or_replace_them(kiosk) -> None:
    settings, repo, session_id, _ = kiosk
    repo.finish_session(session_id, "submitted")
    key_path = settings.data_dir / ".result-key"
    original = key_path.read_bytes()
    key_path.write_bytes(b"x" * 32)
    unverified = Repository(settings.db_path)
    assert unverified.get_session(session_id)["ban_reason"] == "integrity_lost"
    assert not unverified.get_session_tasks(session_id)
    key_path.write_bytes(original)
    assert Repository(settings.db_path).get_session(session_id)["status"] == "finished"


def test_timeout_seals_only_the_current_kiosk(kiosk) -> None:
    settings, repo, session_id, _ = kiosk
    deadline = repo.get_session(session_id)["deadline"]
    assert repo.heartbeat(session_id, deadline - 1, 2000, True, 1)
    repo.sweep(deadline + 1, 35)
    result = Repository(settings.db_path).get_session(session_id)
    assert result["status"] == "finished"
    assert result["finish_reason"] == "timeout"


def test_interrupted_kiosk_cannot_become_a_successful_timeout_on_restart(kiosk) -> None:
    settings, repo, session_id, _ = kiosk
    last_seen = repo.get_session(session_id)["last_seen"]
    reopened = Repository(settings.db_path)
    reopened.sweep(last_seen + 60, 35)
    reopened.close_interrupted_kiosks()
    assert reopened.get_session(session_id)["ban_reason"] == "guard_lost"
    assert Repository(settings.db_path).get_session(session_id)["ban_reason"] == "guard_lost"


def test_running_kiosk_does_not_accept_another_writers_results(kiosk) -> None:
    settings, repo, session_id, _ = kiosk
    repo.finish_session(session_id, "submitted")
    desktop = Repository(settings.db_path)
    desktop.close_interrupted_kiosks()
    assert desktop.get_session(session_id)["status"] == "finished"
    other = Repository(settings.db_path)
    foreign_id, _ = start_exam(other, settings, "Other", None, at=now())
    other.finish_session(foreign_id, "submitted")
    assert desktop.get_session(foreign_id)["ban_reason"] == "integrity_lost"
    assert desktop.get_session(session_id)["status"] == "finished"
    local_id, _ = start_exam(desktop, settings, "Local", None, at=now())
    desktop.finish_session(local_id, "submitted")
    assert desktop.get_session(local_id)["status"] == "finished"


def test_failed_new_exam_keeps_the_old_checkpoint(kiosk, monkeypatch) -> None:
    settings, repo, session_id, _ = kiosk
    repo.finish_session(session_id, "submitted")
    with monkeypatch.context() as patch:
        def failed(*args):
            raise sqlite3.OperationalError("simulated write failure")

        patch.setattr(repo, "_seal", failed)
        with pytest.raises(sqlite3.OperationalError):
            start_exam(repo, settings, "Other", None, at=now())
    assert repo.watches(session_id)
    assert repo.get_session(session_id)["status"] == "finished"
    assert len(repo.list_sessions()) == 1


def test_failed_new_exam_does_not_clear_a_pending_violation(kiosk, monkeypatch) -> None:
    settings, repo, session_id, _ = kiosk
    assert repo.report_window_violation("window_minimized")
    with monkeypatch.context() as patch:
        def failed(*args):
            raise sqlite3.OperationalError("simulated write failure")

        patch.setattr(repo, "_seal", failed)
        with pytest.raises(sqlite3.OperationalError):
            start_exam(repo, settings, "Other", None, at=now())
    assert repo.get_session(session_id)["ban_reason"] == "window_minimized"
