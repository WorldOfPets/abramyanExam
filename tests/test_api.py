from __future__ import annotations

import json
import re
import time
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.exam import start_exam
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


def _start(client: TestClient, name: str = "Анна Петрова") -> tuple[str, dict]:
    response = client.post(
        "/start",
        data={"name": name, "consent": "yes"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/exam/")
    page = client.get(location)
    assert page.status_code == 200
    match = re.search(r'id="exam-config">(.*?)</script>', page.text, re.DOTALL)
    assert match
    return location.rsplit("/", 1)[-1], json.loads(match.group(1))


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
    session_id, config = _start(client)
    assert len(config["tasks"]) == 5
    assert config["remainingSeconds"] > 1700
    page = client.get(f"/exam/{session_id}")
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
    page = client.get(f"/exam/{session_id}")
    assert page.status_code == 200
    match = re.search(
        rf'<textarea[^>]*data-code="{re.escape(task_id)}"[^>]*>', page.text
    )
    assert match is not None
    assert 'data-language="javascript"' in match.group(0)

    preserved = client.post(
        f"/api/exam/{session_id}/save",
        json={"task_id": task_id, "code": "const n = Number(input());\nprint(n);\n"},
    )
    assert preserved.status_code == 200
    page = client.get(f"/exam/{session_id}")
    match = re.search(
        rf'<textarea[^>]*data-code="{re.escape(task_id)}"[^>]*>', page.text
    )
    assert match is not None
    assert 'data-language="javascript"' in match.group(0)


def test_kaggle_save_forces_python(client: TestClient) -> None:
    session_id, config = _start_exam(client, "kaggle")
    task_id = config["tasks"][0]["id"]
    saved = client.post(
        f"/api/exam/{session_id}/save",
        json={"task_id": task_id, "code": "print(1)\n", "language": "javascript"},
    )
    assert saved.status_code == 200
    page = client.get(f"/exam/{session_id}")
    match = re.search(
        rf'<textarea[^>]*data-code="{re.escape(task_id)}"[^>]*>', page.text
    )
    assert match is not None
    assert 'data-language="python"' in match.group(0)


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
    first = client.get(f"/api/exam/{session_id}/state?tab=tab-a")
    assert first.status_code == 200
    assert first.json()["status"] == "active"
    second = client.get(f"/api/exam/{session_id}/state?tab=tab-b")
    assert second.status_code == 200
    assert second.json()["status"] == "banned"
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

def _start_exam(client: TestClient, exam_id: str, name: str = "Анна") -> tuple[str, dict]:
    response = client.post(
        "/start",
        data={"name": name, "consent": "yes", "exam": exam_id},
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text
    location = response.headers["location"]
    assert location.startswith("/exam/"), location
    page = client.get(location)
    assert page.status_code == 200
    match = re.search(r'id="exam-config">(.*?)</script>', page.text, re.DOTALL)
    assert match
    return location.rsplit("/", 1)[-1], json.loads(match.group(1))


def test_index_lists_three_exams(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert "Задачи Абрамяна" in page.text
    assert "CodeWars" in page.text
    assert "Kaggle" in page.text
    assert 'name="exam"' in page.text


def test_start_codewars_exam(client: TestClient) -> None:
    session_id, config = _start_exam(client, "codewars")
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
    page = client.get(f"/exam/{session_id}")
    assert page.status_code == 200
    assert "Не печатайте ответ" in page.text


def test_start_kaggle_exam(client: TestClient) -> None:
    session_id, config = _start_exam(client, "kaggle")
    assert config["examId"] == "kaggle"
    assert len(config["tasks"]) == 17
    assert all(task["id"].startswith("kl-") for task in config["tasks"])
    assert config["remainingSeconds"] > 5300
    page = client.get(f"/exam/{session_id}")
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
    with TestClient(app) as test_client:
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
        session_id, config = _start_exam(client, "kaggle")
        if any(
            tasks_by_id()[task["id"]].mode == "notebook"
            for task in config["tasks"]
        ):
            break
    else:
        pytest.fail("no notebook task was selected in 10 kaggle sessions")
    page = client.get(f"/exam/{session_id}")
    assert page.status_code == 200
    assert 'class="statement statement-markdown"' in page.text
    assert "notebook-note" in page.text
    assert 'role="timer"' in page.text
    assert 'aria-current="true"' in page.text

