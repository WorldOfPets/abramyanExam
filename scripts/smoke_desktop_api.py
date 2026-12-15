"""Smoke test all three exams against a running frozen or source server.

Usage:
    EXAM_URL=http://127.0.0.1:8098 \
    EXAM_DATA_DIR=/path/to/exam-data \
    uv run python scripts/smoke_desktop_api.py
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import httpx

BASE = os.environ.get("EXAM_URL", "http://127.0.0.1:8000")
DATA_DIR = Path(os.environ.get("EXAM_DATA_DIR", "exam-data"))


def parse_config(html: str) -> dict:
    match = re.search(r'id="exam-config">(.*?)</script>', html, re.DOTALL)
    if not match:
        raise RuntimeError("exam config not found")
    return json.loads(match.group(1))


def start_exam(client: httpx.Client, exam_id: str) -> tuple[str, dict]:
    response = client.post(
        "/start",
        data={"name": f"Smoke {exam_id}", "consent": "yes", "exam": exam_id},
        follow_redirects=True,
        timeout=30,
    )
    response.raise_for_status()
    config = parse_config(response.text)
    client.headers["X-Exam-Page"] = config["pageKey"]
    state = client.post(config["stateUrl"], headers={
        "X-Exam-Mode": "fullscreen", "X-Exam-Heartbeat": config["heartbeatKey"],
    })
    assert state.json()["status"] == "active"
    assert config["examId"] == exam_id, config
    expected = 17 if exam_id == "kaggle" else (10 if exam_id == "codewars" else 5)
    assert len(config["tasks"]) == expected, config
    return config["sessionId"], config


def main() -> int:
    landing = httpx.get(f"{BASE}/", timeout=20)
    landing.raise_for_status()
    for marker in ("Задачи Абрамяна", "CodeWars", "Kaggle"):
        assert marker in landing.text, marker

    for exam_id in ("abramyan", "codewars", "kaggle"):
        client = httpx.Client(base_url=BASE, follow_redirects=True, timeout=60)
        session_id, config = start_exam(client, exam_id)
        task_id = config["tasks"][0]["id"]
        code = "import pandas as pd\nprint(1)\n" if exam_id == "kaggle" else "print(1)\n"
        run = client.post(
            f"/api/exam/{session_id}/run",
            json={"task_id": task_id, "code": code},
            timeout=120,
        )
        data = run.json()
        assert run.status_code == 200, (exam_id, run.status_code, data)
        # CodeWars submissions are functions; a generic print() submission
        # reaches the harness with a missing entry point and reports runtime.
        assert data["error_kind"] in {None, "wrong_answer", "runtime"}, (exam_id, data)
        finish = client.post(f"/api/exam/{session_id}/finish", json={}, timeout=30)
        assert finish.status_code == 200, (exam_id, finish.text)
        result = client.get(f"/result/{session_id}", timeout=30)
        assert result.status_code == 200 and "задач решено" in result.text
        client.close()
        print(f"{exam_id}: ok ({task_id}, {data['passed']}/{data['total']})")

    token_file = DATA_DIR / ".teacher-token"
    if token_file.exists():
        token = token_file.read_text(encoding="utf-8").strip()
        teacher = httpx.get(f"{BASE}/teacher", params={"token": token}, timeout=30)
        assert teacher.status_code == 200 and "Результаты экзамена" in teacher.text
        export = httpx.get(
            f"{BASE}/teacher/export.csv", params={"token": token}, timeout=30
        )
        assert export.status_code == 200 and "student" in export.text
        print("teacher: ok")
    else:
        print(f"teacher: skipped (no {token_file})")

    print("multi-exam smoke passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
