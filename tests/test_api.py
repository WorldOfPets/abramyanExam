from __future__ import annotations

import json
import re
import sqlite3
import time
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from app.config import Settings
from app.exam import build_exam_view, start_exam
from app.main import COOKIE_NAME, create_app
from app.tasks import tasks_by_id


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        teacher_token="teacher-token",
        exam_minutes=30,
        attempts_per_task=2,
        run_timeout_seconds=1,
        run_budget_seconds=3,
        open_browser=False,
    )


@pytest.fixture
def client(settings: Settings):
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def _activate_page(client: TestClient, location: str) -> tuple[Response, dict]:
    page = client.get(location)
    assert page.status_code == 200
    match = re.search(r'id="exam-config">(.*?)</script>', page.text, re.DOTALL)
    assert match
    config = json.loads(match.group(1))
    client.headers["X-Exam-Page"] = config["pageKey"]
    mode = "kiosk" if config["desktopMode"] else "fullscreen"
    state = client.post(config["stateUrl"], headers={
        "X-Exam-Mode": mode, "X-Exam-Heartbeat": config["heartbeatKey"],
    })
    assert state.json()["status"] == "active"
    client.headers["X-Exam-Heartbeat"] = state.json()["heartbeatKey"]
    return page, config


def _start(client: TestClient, name: str = "Анна Петрова") -> tuple[str, dict]:
    return _start_exam(client, "abramyan", name)


def test_index_and_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert page.status_code == 200
    assert "Начать экзамен" in page.text


def test_start_requires_consent(client: TestClient) -> None:
    response = client.post("/start", data={"name": "Анна"}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].startswith("/?error=consent")


def test_exam_page_has_five_tasks_without_hidden_tests(client: TestClient) -> None:
    page, config = _open_exam(client, "abramyan")
    assert len(config["tasks"]) == 5
    assert config["remainingSeconds"] > 1700
    assert page.status_code == 200
    assert "Скрытые тесты" not in page.text
    assert '"tests"' not in page.text
    assert 'id="fullscreen-gate"' in page.text
    assert 'id="enter-fullscreen"' in page.text
    assert "/static/vendor/codemirror/codemirror.js" in page.text
    assert "/static/vendor/codemirror/mode/python/python.js" in page.text
    first_code = tasks_by_id()[config["tasks"][0]["id"]].code
    assert f"# {first_code}" in page.text


def test_state_and_save(client: TestClient) -> None:
    session_id, config = _start(client)
    task_id = config["tasks"][0]["id"]
    response = client.post(
        f"/api/exam/{session_id}/save",
        json={"task_id": task_id, "code": "n = int(input())\nprint(n)\n"},
    )
    assert response.status_code == 200
    state = client.get(f"/api/exam/{session_id}/state").json()
    assert state["status"] == "active"
    assert state["remaining_seconds"] > 0
    assert len(state["tasks"]) == 5


def _saved_language(client: TestClient, session_id: str, task_id: str) -> str:
    # Inspect the saved view without opening a second copy of the active exam.
    repo = client.app.state.repo
    view = build_exam_view(
        repo.get_session(session_id), repo.get_session_tasks(session_id),
        client.app.state.settings, time.time(),
    )
    return next(t["saved_language"] for t in view["tasks"] if t["id"] == task_id)


def test_saved_language_is_restored(client: TestClient) -> None:
    session_id, config = _start_exam(client, "abramyan")
    task_id = config["tasks"][0]["id"]
    saved = client.post(
        f"/api/exam/{session_id}/save",
        json={
            "task_id": task_id,
            "code": "const n = Number(input());\nprint(n);\n",
            "language": "javascript",
        },
    )
    assert saved.status_code == 200
    assert _saved_language(client, session_id, task_id) == "javascript"

    preserved = client.post(
        f"/api/exam/{session_id}/save",
        json={"task_id": task_id, "code": "const n = Number(input());\nprint(n);\n"},
    )
    assert preserved.status_code == 200
    assert _saved_language(client, session_id, task_id) == "javascript"


def test_kaggle_save_forces_python(client: TestClient) -> None:
    session_id, config = _start_exam(client, "kaggle")
    task_id = config["tasks"][0]["id"]
    saved = client.post(
        f"/api/exam/{session_id}/save",
        json={"task_id": task_id, "code": "print(1)\n", "language": "javascript"},
    )
    assert saved.status_code == 200
    assert _saved_language(client, session_id, task_id) == "python"


def test_run_api_accepts_javascript(settings: Settings) -> None:
    js_settings = replace(
        settings, run_timeout_seconds=8, run_budget_seconds=30
    )
    with TestClient(create_app(js_settings)) as client:
        session_id, config = _start_exam(client, "codewars")
        task = config["tasks"][0]
        entry = tasks_by_id()[task["id"]].entry_point
        response = client.post(
            f"/api/exam/{session_id}/run",
            json={
                "task_id": task["id"],
                "code": f"function {entry}() {{ return null; }}",
                "language": "javascript",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["passed"] < data["total"]
        assert data["error_kind"] == "wrong_answer"


def test_run_counts_attempts_and_rejects_after_limit(client: TestClient) -> None:
    session_id, config = _start(client)
    task_id = config["tasks"][0]["id"]
    first = client.post(
        f"/api/exam/{session_id}/run",
        json={"task_id": task_id, "code": "print(1)"},
    )
    assert first.status_code == 200
    payload = first.json()
    assert payload["attempts_left"] == 1
    assert payload["total"] >= 6
    assert payload["failed_tests"]
    assert payload["first_failure"]["number"] == payload["failed_tests"][0]
    assert payload["first_failure"]["expected"] != payload["first_failure"]["actual"]
    second = client.post(
        f"/api/exam/{session_id}/run",
        json={"task_id": task_id, "code": "print(1)"},
    )
    assert second.status_code == 200
    third = client.post(
        f"/api/exam/{session_id}/run",
        json={"task_id": task_id, "code": "print(1)"},
    )
    assert third.status_code == 429
    assert third.json()["error"] == "attempts_exhausted"


def test_correct_run_solves_task(client: TestClient, settings: Settings) -> None:
    app = client.app
    catalogue = tasks_by_id()
    chosen = [catalogue[key] for key in ("integer-01", "if-01", "for-01", "proc-01", "series-01")]
    session_id, token = app.state.repo.create_session(
        "Анна",
        chosen,
        started_at=time.time(),
        deadline=time.time() + 1800,
        client_ip=None,
    )
    client.cookies.set(COOKIE_NAME, f"{session_id}.{token}")
    _activate_page(client, f"/exam/{session_id}")
    code = "l = int(input())\nprint(l // 100)\n"
    response = client.post(
        f"/api/exam/{session_id}/run",
        json={"task_id": "integer-01", "code": code},
    )
    assert response.status_code == 200
    assert response.json()["solved"] is True
    assert response.json()["passed"] == 8
    state = client.get(f"/api/exam/{session_id}/state").json()
    assert state["score"] == 1
    again = client.post(
        f"/api/exam/{session_id}/run",
        json={"task_id": "integer-01", "code": code},
    )
    assert again.status_code == 409
    assert again.json()["error"] == "solved"

    client.post(f"/api/exam/{session_id}/finish", json={})
    result_page = client.get(f"/result/{session_id}")
    assert result_page.status_code == 200
    assert "final-code-body" in result_page.text
    assert "print(l // 100)" in result_page.text


def test_violation_bans_session(client: TestClient) -> None:
    session_id, _ = _start(client)
    response = client.post(f"/api/exam/{session_id}/violation", json={"reason": "tab_switch"})
    assert response.status_code == 204
    page = client.get(f"/banned/{session_id}")
    assert page.status_code == 200
    assert "дисквалифицирована" in page.text
    state = client.get(f"/api/exam/{session_id}/state").json()
    assert state["status"] == "banned"


def test_fullscreen_exit_bans_session(client: TestClient) -> None:
    session_id, _ = _start(client)
    response = client.post(
        f"/api/exam/{session_id}/violation", json={"reason": "fullscreen_exit"}
    )
    assert response.status_code == 204
    page = client.get(f"/banned/{session_id}")
    assert page.status_code == 200
    assert "полноэкранного режима" in page.text


def test_focus_loss_bans_session(client: TestClient) -> None:
    session_id, _ = _start(client)
    response = client.post(
        f"/api/exam/{session_id}/violation", json={"reason": "focus_lost"}
    )
    assert response.status_code == 204
    page = client.get(f"/banned/{session_id}")
    assert page.status_code == 200
    assert "Alt+Tab" in page.text


def test_second_tab_bans_session(client: TestClient) -> None:
    session_id, _ = _start(client)
    first = client.get(f"/api/exam/{session_id}/state")
    assert first.status_code == 200
    assert first.json()["status"] == "active"
    del client.headers["X-Exam-Page"]
    second = client.get(f"/exam/{session_id}", follow_redirects=False)
    assert second.status_code == 303
    assert second.headers["location"] == f"/banned/{session_id}"
    assert client.get(f"/api/exam/{session_id}/state").json() == {"status": "banned"}
    page = client.get(f"/banned/{session_id}")
    assert page.status_code == 200
    assert "вторая вкладка" in page.text


def test_finish_and_result(client: TestClient) -> None:
    session_id, _ = _start(client)
    response = client.post(f"/api/exam/{session_id}/finish", json={})
    assert response.status_code == 200
    assert response.json()["status"] == "finished"
    page = client.get(f"/result/{session_id}")
    assert page.status_code == 200
    assert "задач решено" in page.text
    assert "Код решения не сохранился." in page.text


def test_cookie_is_required(client: TestClient) -> None:
    session_id, _ = _start(client)
    client.cookies.delete(COOKIE_NAME)
    response = client.get(f"/exam/{session_id}")
    assert response.status_code == 403


def test_teacher_page_and_csv(client: TestClient) -> None:
    _start(client)
    response = client.get("/teacher?token=teacher-token")
    assert response.status_code == 200
    assert "Анна Петрова" in response.text
    csv_response = client.get("/teacher/export.csv?token=teacher-token")
    assert csv_response.status_code == 200
    assert "student" in csv_response.text
    assert "Анна Петрова" in csv_response.text
    assert client.get("/teacher?token=wrong").status_code == 404


def test_csv_export_has_columns_for_every_task(client: TestClient) -> None:
    _start_exam(client, "kaggle")
    response = client.get("/teacher/export.csv?token=teacher-token")
    assert response.status_code == 200
    lines = response.text.lstrip("\ufeff").splitlines()
    header = lines[0].split(";")
    assert "task_17" in header
    assert "passed_17" in header
    assert "task_18" not in header
    assert len(lines[1].split(";")) == len(header)


def test_kaggle_cookie_lasts_until_exam_deadline(client: TestClient) -> None:
    response = client.post(
        "/start",
        data={"name": "Анна", "consent": "yes", "exam": "kaggle"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    match = re.search(r"Max-Age=(\d+)", response.headers["set-cookie"])
    assert match is not None
    assert int(match.group(1)) > 7000


def test_timeout_finishes_session(settings: Settings) -> None:
    short = Settings(
        data_dir=settings.data_dir,
        teacher_token=settings.teacher_token,
        exam_minutes=0.001,
        open_browser=False,
    )
    app = create_app(short)
    with TestClient(app) as client:
        session_id, token = start_exam(
            app.state.repo, short, "Анна", None, at=time.time() - 1.0
        )
        client.cookies.set(COOKIE_NAME, f"{session_id}.{token}")
        state = client.get(f"/api/exam/{session_id}/state").json()
        assert state["status"] == "finished"
        page = client.get(f"/result/{session_id}")
        assert page.status_code == 200
        assert "Время вышло" in page.text


def _open_exam(client: TestClient, exam_id: str, name: str = "Анна") -> tuple[Response, dict]:
    response = client.post(
        "/start",
        data={"name": name, "consent": "yes", "exam": exam_id},
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text
    location = response.headers["location"]
    assert location.startswith("/exam/"), location
    return _activate_page(client, location)


def _start_exam(client: TestClient, exam_id: str, name: str = "Анна") -> tuple[str, dict]:
    page, config = _open_exam(client, exam_id, name)
    assert page.url.path == f"/exam/{config['sessionId']}"
    return config["sessionId"], config


def test_index_lists_three_exams(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert "Задачи Абрамяна" in page.text
    assert "CodeWars" in page.text
    assert "Kaggle" in page.text
    assert 'name="exam"' in page.text


def test_start_codewars_exam(client: TestClient) -> None:
    page, config = _open_exam(client, "codewars")
    assert config["examId"] == "codewars"
    assert len(config["tasks"]) == 10
    assert config["remainingSeconds"] > 3500
    assert all(task["id"].startswith("cw-") for task in config["tasks"])
    blocks = [tasks_by_id()[task["id"]].block for task in config["tasks"]]
    assert {block for block in blocks} == {
        "cw-8kyu",
        "cw-7kyu",
        "cw-6kyu",
        "cw-5kyu",
    }
    assert {block: blocks.count(block) for block in set(blocks)} == {
        "cw-8kyu": 3,
        "cw-7kyu": 3,
        "cw-6kyu": 2,
        "cw-5kyu": 2,
    }
    assert all(
        tasks_by_id()[task["id"]].mode == "function"
        for task in config["tasks"]
    )
    assert page.status_code == 200
    assert "Не печатайте ответ" in page.text


def test_start_kaggle_exam(client: TestClient) -> None:
    page, config = _open_exam(client, "kaggle")
    assert config["examId"] == "kaggle"
    assert len(config["tasks"]) == 17
    assert all(task["id"].startswith("kl-") for task in config["tasks"])
    assert config["remainingSeconds"] > 5300
    assert "Kaggle" in page.text


def test_unknown_exam_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/start",
        data={"name": "Тест", "consent": "yes", "exam": "nope"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/?error=exam"
    assert client.get("/").status_code == 200


@pytest.fixture
def desktop_client(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        teacher_token="teacher-token",
        desktop_mode=True,
        desktop_token="desktop-token",
        guard_level="hard",
        attempts_per_task=2,
        run_timeout_seconds=1,
        run_budget_seconds=3,
    )
    app = create_app(settings)
    with TestClient(app, base_url="http://127.0.0.1") as test_client:
        key = app.state.kiosk_launch
        app.state.confirm_window = lambda: None
        app.state.guard_ready.set()
        assert test_client.get(f"/kiosk/{key}").status_code == 200
        assert test_client.get(f"/kiosk/{key}").status_code == 404
        yield test_client


def test_desktop_status_requires_token(desktop_client: TestClient) -> None:
    assert desktop_client.get("/api/desktop/status").status_code == 403
    response = desktop_client.get(
        "/api/desktop/status", headers={"X-Desktop-Token": "desktop-token"}
    )
    assert response.status_code == 200
    assert response.json()["session"] is None


def test_desktop_violation_bans_active_session(desktop_client: TestClient) -> None:
    session_id, _ = _start(desktop_client)
    response = desktop_client.post(
        "/api/desktop/violation",
        json={"reason": "focus_lost"},
        headers={"X-Desktop-Token": "desktop-token"},
    )
    assert response.status_code == 204
    assert desktop_client.get(f"/banned/{session_id}").status_code == 200


def test_desktop_request_exit_waits_for_exam(desktop_client: TestClient) -> None:
    session_id, _ = _start(desktop_client)
    blocked = desktop_client.post("/api/desktop/request-exit")
    assert blocked.status_code == 409
    desktop_client.post(f"/api/exam/{session_id}/finish", json={})
    allowed = desktop_client.post("/api/desktop/request-exit")
    assert allowed.status_code == 200
    assert desktop_client.app.state.desktop_exit.is_set()


def test_desktop_force_exit_bans_active_session(desktop_client: TestClient) -> None:
    session_id, _ = _start(desktop_client)
    denied = desktop_client.post("/api/desktop/force-exit")
    assert denied.status_code == 404
    allowed = desktop_client.post(
        "/api/desktop/force-exit", headers={"X-Teacher-Token": "teacher-token"}
    )
    assert allowed.status_code == 200
    page = desktop_client.get(f"/banned/{session_id}")
    assert "преподавателем" in page.text


def test_desktop_endpoints_are_absent_in_web_mode(client: TestClient) -> None:
    assert client.get("/api/desktop/status").status_code == 404
    assert client.post("/api/desktop/request-exit").status_code == 404


def test_desktop_request_exit_rejects_foreign_origin(
    desktop_client: TestClient,
) -> None:
    response = desktop_client.post(
        "/api/desktop/request-exit",
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403

def test_landing_has_steps_and_ticket_meta(client: TestClient) -> None:
    page = client.get("/")
    assert "5 задач в билете" in page.text
    assert "Шаг 1" in page.text
    assert "Шаг 2" in page.text
    assert 'aria-labelledby="exam-title-abramyan"' in page.text


def test_kaggle_page_renders_inline_code(client: TestClient) -> None:
    for _ in range(10):
        page, config = _open_exam(client, "kaggle")
        if any(
            tasks_by_id()[task["id"]].mode == "notebook"
            for task in config["tasks"]
        ):
            break
    else:
        pytest.fail("no notebook task was selected in 10 kaggle sessions")
    assert page.status_code == 200
    assert 'class="statement statement-markdown"' in page.text
    assert "notebook-note" in page.text
    assert 'role="timer"' in page.text
    assert 'aria-current="true"' in page.text


@pytest.mark.parametrize("endpoint", ["state", "save", "run", "finish", "violation"])
def test_session_cookie_alone_cannot_control_attempt(client: TestClient, endpoint: str) -> None:
    session_id, cfg = _start(client)
    repo = client.app.state.repo
    row = repo.get_session(session_id)
    assert row["tab_id"] and row["tab_id"] != cfg["pageKey"]
    body = {"task_id": cfg["tasks"][0]["id"], "code": "print(1)"}
    del client.headers["X-Exam-Page"]
    url = f"/api/exam/{session_id}/{endpoint}"
    assert client.post(url, json=body).status_code == 403
    assert client.post(url, json=body, headers={"X-Exam-Page": "other"}).status_code == 403
    assert repo.get_session(session_id)["last_seen"] == row["last_seen"]
    assert repo.get_session(session_id)["status"] == "active"
    assert repo.get_session_tasks(session_id)[0]["attempts_used"] == 0


def test_duplicate_document_cannot_reuse_page_key(client: TestClient) -> None:
    session_id, _ = _start(client)
    second = client.get(f"/exam/{session_id}", follow_redirects=False)
    assert second.headers["location"] == f"/banned/{session_id}"
    assert client.app.state.repo.get_session(session_id)["ban_reason"] == "duplicate_tab"


def test_fullscreen_required_before_save_run_and_finish(client: TestClient) -> None:
    response = client.post("/start", data={"name": "Анна", "consent": "yes"})
    match = re.search(r'id="exam-config">(.*?)</script>', response.text, re.DOTALL)
    assert match
    config = json.loads(match.group(1))
    client.headers["X-Exam-Page"] = config["pageKey"]
    state_url = config["stateUrl"]
    for mode in ("kiosk", "unknown", ""):
        assert client.post(state_url, headers={"X-Exam-Mode": mode}).status_code == 409
    gate = client.post(state_url, headers={
        "X-Exam-Mode": "gate", "X-Exam-Heartbeat": config["heartbeatKey"],
    })
    assert gate.status_code == 200
    client.headers["X-Exam-Heartbeat"] = gate.json()["heartbeatKey"]
    body = {"task_id": config["tasks"][0]["id"], "code": "print(1)"}
    for url in ("runUrl", "saveUrl", "finishUrl"):
        assert client.post(config[url], json=body).status_code == 409
    assert client.post(state_url, headers={"X-Exam-Mode": "fullscreen"}).status_code == 200
    assert client.post(state_url, headers={"X-Exam-Mode": "gate"}).status_code == 409
    assert client.post(config["saveUrl"], json=body).status_code == 200


def test_save_and_read_are_not_heartbeats(client: TestClient) -> None:
    session_id, cfg = _start(client)
    repo = client.app.state.repo
    previous = repo.get_session(session_id)["last_seen"]
    body = {"task_id": cfg["tasks"][0]["id"], "code": "print(1)"}
    assert client.post(cfg["saveUrl"], json=body).is_success
    assert client.get(cfg["stateUrl"]).is_success
    assert repo.get_session(session_id)["last_seen"] == previous
    assert client.post(cfg["stateUrl"], headers={"X-Exam-Mode": "fullscreen"}).is_success
    assert repo.get_session(session_id)["last_seen"] > previous


def test_late_heartbeat_cannot_reopen_session(client: TestClient, monkeypatch) -> None:
    session_id, cfg = _start(client)
    repo = client.app.state.repo
    last_seen = repo.get_session(session_id)["last_seen"]
    at = last_seen + client.app.state.settings.heartbeat_grace_seconds + 1
    monkeypatch.setattr("app.main.now", lambda: at)
    response = client.post(cfg["stateUrl"], headers={"X-Exam-Mode": "fullscreen"})
    assert response.json() == {"status": "banned"}
    assert repo.get_session(session_id)["ban_reason"] == "browser_closed"
    assert repo.get_session(session_id)["last_seen"] == last_seen


def test_heartbeat_cannot_come_from_another_origin(client: TestClient) -> None:
    session_id, cfg = _start(client)
    repo = client.app.state.repo
    last_seen = repo.get_session(session_id)["last_seen"]
    for headers in (
        {"Origin": "https://example.invalid"}, {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"},
    ):
        response = client.post(cfg["stateUrl"], headers={**headers, "X-Exam-Mode": "fullscreen"})
        assert response.status_code == 403
    assert repo.get_session(session_id)["last_seen"] == last_seen


def test_browser_beacon_is_authenticated_and_idempotent(client: TestClient) -> None:
    session_id, cfg = _start(client)
    del client.headers["X-Exam-Page"]
    for reason in ("window_minimized", "page_closed"):
        response = client.post(
            cfg["violationUrl"], json={"reason": reason, "page_key": cfg["pageKey"]}
        )
        assert response.status_code == 204
    assert client.app.state.repo.get_session(session_id)["ban_reason"] == "window_minimized"
    assert client.get(cfg["stateUrl"]).json() == {"status": "banned"}


def test_only_launched_kiosk_can_start_or_submit(desktop_client: TestClient) -> None:
    client = desktop_client
    data = {"name": "Тест", "consent": "yes"}
    assert client.post("/start", data=data, headers={"Host": "example.invalid"}).status_code == 403
    session_id, cfg = _start(client)
    assert client.post(cfg["stateUrl"], headers={"X-Exam-Mode": "fullscreen"}).status_code == 409
    client.cookies.delete(COOKIE_NAME)
    assert client.post("/start", data=data, follow_redirects=False).status_code == 409
    client.cookies.clear()
    assert client.post("/start", data=data).status_code == 403
    assert client.post("/api/desktop/request-exit").status_code == 403
    assert client.app.state.repo.get_session(session_id)["status"] == "active"


@pytest.mark.parametrize("reason", ["window_minimized", "window_hidden", "guard_lost", "kiosk_exit"])
def test_native_notice_wins_over_submission(desktop_client: TestClient, reason: str) -> None:
    session_id, cfg = _start(desktop_client)
    state = desktop_client.app.state
    state.report_window_violation(reason)
    state.report_window_violation("focus_lost")
    response = desktop_client.post(cfg["finishUrl"], json={})
    assert response.json() == {"status": "banned", "redirect": cfg["bannedUrl"]}
    assert state.repo.get_session(session_id)["ban_reason"] == reason
    assert desktop_client.get(cfg["stateUrl"]).json() == {"status": "banned"}
    assert desktop_client.get(cfg["resultUrl"], follow_redirects=False).headers["location"] == cfg["bannedUrl"]
    next_id, _ = _start(desktop_client)
    assert state.repo.get_session(next_id)["status"] == "active"


def test_attempt_interrupted_during_grading_cannot_receive_score(
    desktop_client: TestClient, monkeypatch,
) -> None:
    from app.executor import TestOutcome

    session_id, cfg = _start(desktop_client)
    state = desktop_client.app.state
    task_id = cfg["tasks"][0]["id"]
    task = tasks_by_id()[task_id]

    def interrupted(*args, **kwargs):
        state.report_window_violation("window_minimized")
        return TestOutcome(task.total_tests, task.total_tests, None, 25)

    monkeypatch.setattr("app.main.run_tests", interrupted)
    response = desktop_client.post(cfg["runUrl"], json={"task_id": task_id, "code": "print(1)"})
    assert response.status_code == 409
    assert response.json() == {"error": "not_active", "status": "banned"}
    assert state.repo.count_runs(session_id) == 0
    assert state.repo.get_session(session_id)["score"] == 0
    assert state.repo.get_session_task(session_id, task_id)["checking"] == 0


@pytest.mark.parametrize(
    ("level", "label"),
    [
        ("off", "Контроль окна ОС отключён"),
        ("focus", "Контроль фокуса браузером"),
        ("hard", "Контроль окна средствами ОС"),
        ("web", "Веб-режим, контроль браузером"),
    ],
)
def test_guard_level_in_results_comes_from_launcher(settings, level, label) -> None:
    configured = replace(settings, desktop_mode=level != "web", guard_level=level)
    app = create_app(configured)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        if level != "web":
            app.state.confirm_window = lambda: None
            app.state.guard_ready.set()
            client.get(f"/kiosk/{app.state.kiosk_launch}").raise_for_status()
        session_id, cfg = _start(client)
        assert app.state.repo.get_session(session_id)["guard_level"] == level
        client.post(cfg["finishUrl"], json={"guard_level": "hard"}).raise_for_status()
        assert label in client.get(cfg["resultUrl"]).text
        assert label in client.get("/teacher?token=teacher-token").text


def test_heartbeat_replay_never_extends_liveness(client: TestClient) -> None:
    session_id, cfg = _start(client)
    repo = client.app.state.repo
    initial = repo.get_session(session_id)
    url = cfg["stateUrl"]
    mode = {"X-Exam-Mode": "fullscreen"}
    assert "heartbeatKey" not in client.get(url).json()
    assert client.post(url, headers={**mode, "X-Exam-Heartbeat": ""}).status_code == 403
    previous = {**mode, "X-Exam-Heartbeat": cfg["heartbeatKey"]}
    for _ in range(3):
        retry = client.post(url, headers=previous)
        assert retry.status_code == 409
        assert retry.json() == {"heartbeatKey": client.headers["X-Exam-Heartbeat"]}
    assert repo.get_session(session_id)["last_seen"] == initial["last_seen"]
    # Reach the server, lose the response, then recover with the prior challenge.
    next_state = client.post(url, headers=mode)
    assert next_state.is_success
    assert next_state.json()["heartbeatKey"] != client.headers["X-Exam-Heartbeat"]
    committed = repo.get_session(session_id)
    retry = client.post(url, headers=mode)
    assert retry.status_code == 409
    assert retry.json()["heartbeatKey"] == next_state.json()["heartbeatKey"]
    assert repo.get_session(session_id)["last_seen"] == committed["last_seen"]
    assert client.post(url, headers=previous).status_code == 403
    new_header = {**mode, "X-Exam-Heartbeat": retry.json()["heartbeatKey"]}
    assert client.post(url, headers=new_header).json()["status"] == "active"
    assert repo.get_session(session_id)["heartbeat_seq"] == initial["heartbeat_seq"] + 2


def test_closing_kiosk_cannot_start_an_unwatched_attempt(desktop_client) -> None:
    client = desktop_client
    assert client.post("/api/desktop/request-exit").is_success
    resp = client.post("/start", data={"name": "Анна", "consent": "yes"})
    assert resp.status_code == 409
    assert not client.app.state.repo.list_sessions()


@pytest.mark.parametrize("reason", ["window_minimized", "window_hidden", "guard_lost", "focus_lost"])
def test_hard_mode_checks_the_native_window_before_starting(desktop_client, reason) -> None:
    state = desktop_client.app.state
    state.confirm_window = lambda: reason
    response = desktop_client.post("/start", data={"name": "Анна", "consent": "yes"})
    assert response.status_code == 503
    assert not state.repo.list_sessions()


def test_finish_does_not_race_a_pending_native_event(desktop_client) -> None:
    state = desktop_client.app.state
    session_id, cfg = _start(desktop_client)

    def restored():
        # A hide and immediate restore was waiting on the native event thread.
        state.report_window_violation("window_hidden")
        return None

    state.confirm_window = restored
    response = desktop_client.post(cfg["finishUrl"], json={})
    assert response.json()["status"] == "banned"
    assert state.repo.get_session(session_id)["ban_reason"] == "window_hidden"


def test_finished_guard_thread_cannot_confirm_submission(desktop_client) -> None:
    state = desktop_client.app.state
    session_id, cfg = _start(desktop_client)
    state.guard_ready.clear()
    response = desktop_client.post(cfg["finishUrl"], json={})
    assert response.json()["status"] == "banned"
    assert state.repo.get_session(session_id)["ban_reason"] == "guard_lost"


@pytest.mark.parametrize("reply", ["window_minimized", "window_hidden", False, "", {}, "ok"])
def test_browser_cannot_confirm_visibility_for_the_guard(desktop_client, reply) -> None:
    state = desktop_client.app.state
    session_id, cfg = _start(desktop_client)
    before = state.repo.get_session(session_id)
    state.confirm_window = lambda: reply
    response = desktop_client.post(
        cfg["stateUrl"], headers={"X-Exam-Mode": "kiosk"},
        json={"status": "active", "visible": True, "guard_level": "hard"},
    )
    assert response.json() == {"status": "banned"}
    after = state.repo.get_session(session_id)
    assert after["heartbeat_seq"] == before["heartbeat_seq"]
    assert after["last_seen"] == before["last_seen"]
    assert after["ban_reason"] == (reply if reply in ("window_minimized", "window_hidden") else "guard_lost")
    assert desktop_client.post(cfg["finishUrl"], json={"status": "finished"}).json()["status"] == "banned"


@pytest.mark.parametrize("route", ["student", "desktop"])
def test_reading_status_checks_the_guard_without_renewing_the_lease(desktop_client, route) -> None:
    state = desktop_client.app.state
    session_id, cfg = _start(desktop_client)
    before = state.repo.get_session(session_id)
    state.confirm_window = lambda: "window_hidden"
    if route == "student":
        assert desktop_client.get(cfg["stateUrl"]).json() == {"status": "banned"}
    else:
        response = desktop_client.get("/api/desktop/status", headers={"X-Desktop-Token": "desktop-token"})
        assert response.json()["session"] is None
    row = state.repo.get_session(session_id)
    assert row["ban_reason"] == "window_hidden"
    assert row["last_seen"] == before["last_seen"]
    assert row["heartbeat_seq"] == before["heartbeat_seq"]


def test_guard_cannot_be_downgraded_while_confirming_a_heartbeat(desktop_client) -> None:
    state = desktop_client.app.state
    session_id, cfg = _start(desktop_client)

    def disconnected():
        state.guard_ready.clear()
        return None

    state.confirm_window = disconnected
    response = desktop_client.post(cfg["stateUrl"], headers={"X-Exam-Mode": "kiosk"})
    assert response.json() == {"status": "banned"}
    assert state.repo.get_session(session_id)["ban_reason"] == "guard_lost"


def test_missing_guard_cannot_start_a_hard_kiosk_in_a_weaker_mode(desktop_client) -> None:
    state = desktop_client.app.state
    state.guard_level = "off"
    response = desktop_client.post("/start", data={"name": "Анна", "consent": "yes"})
    assert response.status_code == 503
    assert not state.repo.list_sessions()


@pytest.mark.parametrize("reason", ["extra_window", "window_overlay", "automated_input", "session_inactive"])
def test_native_observation_blocks_finish_and_keeps_reason(desktop_client, reason) -> None:
    state = desktop_client.app.state
    sid, cfg = _start(desktop_client)
    state.confirm_window = lambda: reason
    assert desktop_client.post(cfg["finishUrl"], json={}).json()["status"] == "banned"
    row = state.repo.get_session(sid)
    assert (row["status"], row["ban_reason"], row["score"]) == ("banned", reason, 0)
    assert reason not in desktop_client.get(cfg["bannedUrl"]).text


def test_privacy_signal_is_bound_to_the_page_and_cannot_refresh_an_exam(desktop_client) -> None:
    state = desktop_client.app.state
    sid, cfg = _start(desktop_client)
    before = state.repo.get_session(sid)
    state.conceal_exam()
    url = f"{cfg['maskUrl']}?seq={cfg['maskSeq']}"
    assert desktop_client.post(url, headers={"X-Exam-Page": "wrong"}).status_code == 403
    reply = desktop_client.post(url)
    assert reply.json() == {"seq": cfg["maskSeq"] + 1}
    repeat = desktop_client.post(url)
    assert repeat.json() == reply.json()
    after = state.repo.get_session(sid)
    assert after["status"] == "active"
    assert before["heartbeat_seq"] == after["heartbeat_seq"]
    assert before["last_seen"] == after["last_seen"]
    state.report_window_violation("window_overlay")
    assert desktop_client.post(url).json() == {"status": "banned"}


def test_web_mode_has_no_desktop_privacy_feed(client):
    sid, cfg = _start(client)
    assert "maskUrl" not in cfg
    assert client.post(f"/api/exam/{sid}/mask?seq=0").status_code == 404


def test_session_check_in_focus_mode_is_required_before_submission(settings):
    app = create_app(replace(settings, desktop_mode=True, guard_level="focus"))
    with TestClient(app, base_url="http://127.0.0.1") as client:
        app.state.confirm_window = lambda: None
        app.state.guard_ready.set()
        client.get(f"/kiosk/{app.state.kiosk_launch}").raise_for_status()
        sid, cfg = _start(client)
        app.state.confirm_window = lambda: "session_inactive"
        assert client.post(cfg["finishUrl"], json={}).json()["status"] == "banned"
        assert app.state.repo.get_session(sid)["ban_reason"] == "session_inactive"


def test_hidden_window_cannot_start_grading_or_consume_an_attempt(desktop_client, monkeypatch) -> None:
    state = desktop_client.app.state
    session_id, cfg = _start(desktop_client)
    state.confirm_window = lambda: "window_minimized"
    task_id = cfg["tasks"][0]["id"]
    monkeypatch.setattr("app.main.run_tests", lambda *a, **kw: pytest.fail("grading started"))
    response = desktop_client.post(cfg["runUrl"], json={"task_id": task_id, "code": "print(1)"})
    assert response.status_code == 409
    assert response.json() == {"error": "not_active", "status": "banned"}
    assert state.repo.get_session_task(session_id, task_id)["attempts_used"] == 0
    assert state.repo.get_session(session_id)["ban_reason"] == "window_minimized"


def test_invalid_status_never_becomes_a_teacher_result(desktop_client) -> None:
    state = desktop_client.app.state
    session_id, cfg = _start(desktop_client)
    with closing(sqlite3.connect(state.repo.path)) as db, db:
        db.execute("UPDATE sessions SET status='finished', score=5, guard_level='off'")
    reply = desktop_client.post(cfg["finishUrl"], json={"status": "finished", "score": 5})
    assert reply.json() == {"status": "banned", "redirect": cfg["bannedUrl"]}
    assert state.repo.get_session(session_id)["ban_reason"] == "integrity_lost"
    assert desktop_client.get(cfg["stateUrl"]).json() == {"status": "banned"}
    assert "Сервер не смог подтвердить" in desktop_client.get(cfg["resultUrl"]).text
    for route in ("/teacher", "/teacher/export.csv"):
        page = desktop_client.get(route, params={"token": "teacher-token"})
        assert page.status_code == 200
        assert "нарушена целостность данных попытки" in page.text
        assert "Данные сверены локально" not in page.text


def test_teacher_view_checks_each_saved_result_without_exposing_the_mac(desktop_client) -> None:
    state = desktop_client.app.state
    session_id, cfg = _start(desktop_client)
    desktop_client.post(cfg["finishUrl"]).raise_for_status()
    reply = desktop_client.get(cfg["resultUrl"])
    assert "Данные сверены локально" in reply.text
    saved = state.repo.get_session(session_id)
    assert saved["result_mac"].hex() not in reply.text
    _start(desktop_client, "Борис")
    with closing(sqlite3.connect(state.repo.path)) as db, db:
        db.execute("UPDATE session_tasks SET solved=1 WHERE session_id=?", (session_id,))
    for route in ("/teacher", "/teacher/export.csv"):
        page = desktop_client.get(route, params={"token": "teacher-token"})
        assert page.status_code == 200
        assert "Борис" in page.text
        assert "нарушена целостность данных попытки" in page.text
        assert saved["result_mac"].hex() not in page.text


def test_fake_status_and_score_do_not_change_real_grades(desktop_client) -> None:
    session_id, cfg = _start(desktop_client)
    fake = {"score": 5, "solved": True, "status": "finished", "guard_level": "off"}
    response = desktop_client.post(cfg["stateUrl"], json=fake, headers={"X-Exam-Mode": "kiosk"})
    assert (response.json()["status"], response.json()["score"]) == ("active", 0)
    reply = desktop_client.post(cfg["finishUrl"], json=fake)
    assert reply.json() == {"status": "finished", "score": 0, "redirect": cfg["resultUrl"]}
    assert desktop_client.app.state.repo.get_session(session_id)["guard_level"] == "hard"


def test_grading_requires_fresh_native_visibility(desktop_client, monkeypatch) -> None:
    from app.executor import TestOutcome

    state = desktop_client.app.state
    session_id, cfg = _start(desktop_client)
    task_id = cfg["tasks"][0]["id"]
    task = tasks_by_id()[task_id]

    def finished_checks(*args, **kwargs):
        state.confirm_window = lambda: "window_minimized"
        return TestOutcome(task.total_tests, task.total_tests, None, 25)

    monkeypatch.setattr("app.main.run_tests", finished_checks)
    response = desktop_client.post(cfg["runUrl"], json={"task_id": task_id, "code": "print(1)"})
    assert response.status_code == 409
    assert response.json()["status"] == "banned"
    assert state.repo.get_session(session_id)["ban_reason"] == "window_minimized"
    assert state.repo.count_runs(session_id) == 0
    assert state.repo.get_session(session_id)["score"] == 0

