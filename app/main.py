"""FastAPI routes and application factory."""

from __future__ import annotations

import asyncio
import csv
import hmac
import html as html_module
import io
import logging
import re
import secrets
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup
from pydantic import BaseModel, Field

from app.config import Settings
from app.db import KioskOccupied, Repository, hash_token, now
from app.desktop_shell.browser import open_web_browser
from app.exam import (
    attempts_limit,
    build_exam_view,
    build_result_view,
    start_exam,
)
from app.executor import (
    find_runner,
    run_function_tests,
    run_notebook,
    run_tests,
)
from app.paths import resource_path
from app.tasks import (
    DEFAULT_EXAM_ID,
    exam_catalog,
    exams_by_id,
    get_exam,
    tasks_by_id,
    tasks_for_exam,
)

COOKIE_NAME = "abramyan_exam"
LOGGER = logging.getLogger(__name__)
KIOSK_COOKIE = "abramyan_kiosk"
TEMPLATE_DIR = resource_path("app", "templates")
STATIC_DIR = resource_path("app", "static")
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))


class CodePayload(BaseModel):
    task_id: str = Field(min_length=1, max_length=40)
    code: str = Field(default="", max_length=100_000)
    language: str | None = Field(default=None, pattern="^(python|javascript)$")


class ViolationPayload(BaseModel):
    reason: str = Field(default="tab_switch", max_length=40)
    page_key: str = Field(default="", max_length=64)


class DesktopViolationPayload(BaseModel):
    reason: str = Field(default="focus_lost", max_length=40)


STATUS_LABELS = {
    "active": "Идёт экзамен",
    "finished": "Завершён",
    "banned": "Забанен",
}
GUARD_LABELS = {
    "hard": "Контроль окна средствами ОС",
    "focus": "Контроль фокуса браузером",
    "off": "Контроль окна ОС отключён",
    "web": "Веб-режим, контроль браузером",
    "unknown": "Режим контроля неизвестен. Целостность записи не подтверждена.",
}
WINDOW_FAILURES = {
    "focus_lost", "kiosk_exit", "window_closed", "window_minimized", "window_hidden", "guard_lost",
    "extra_window", "window_overlay", "automated_input", "session_inactive",
}
REASON_LABELS = {
    "tab_switch": "переключение вкладки",
    "page_closed": "закрытие или уход со страницы",
    "browser_closed": "потеря связи с браузером",
    "heartbeat_lost": "потеря связи с браузером",
    "fullscreen_exit": "выход из полноэкранного режима",
    "focus_lost": "потеря фокуса окна (Alt+Tab)",
    "duplicate_tab": "открыта вторая вкладка экзамена",
    "kiosk_exit": "выход из защищённого режима",
    "window_closed": "окно экзамена закрыто",
    "window_minimized": "окно экзамена свёрнуто",
    "window_hidden": "окно экзамена скрыто",
    "extra_window": "открыто дополнительное окно Chromium",
    "window_overlay": "другое окно перекрывает задания",
    "automated_input": "обнаружен программный ввод в окне экзамена",
    "session_inactive": "смена виртуальной консоли или деактивация сеанса",
    "guard_lost": "прерван контроль окна экзамена",
    "integrity_lost": "нарушена целостность данных попытки",
    "teacher_aborted": "экзамен прерван преподавателем",
}


def _public_host(host: str) -> str:
    return "127.0.0.1" if host in {"0.0.0.0", "::"} else host


def _format_ts(value: float | None) -> str:
    if not value:
        return "—"
    return datetime.fromtimestamp(value).strftime("%d.%m.%Y %H:%M:%S")


def _csv_safe(value: object) -> object:
    text = str(value)
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    return value


def _inline_code(value: object) -> Markup:
    escaped = html_module.escape(str(value))
    rendered = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    return Markup(rendered)


def _markdown_lite(value: object) -> Markup:
    """Render the small Markdown subset used by task statements."""

    def inline(chunk: str) -> str:
        parts: list[tuple[bool, str]] = []
        position = 0
        for match in re.finditer(r"`([^`]+)`", chunk):
            parts.append((False, chunk[position : match.start()]))
            parts.append((True, match.group(1)))
            position = match.end()
        parts.append((False, chunk[position:]))
        rendered: list[str] = []
        for is_code, text in parts:
            if is_code:
                rendered.append(f"<code>{html_module.escape(text)}</code>")
                continue
            escaped = html_module.escape(text)
            rendered.append(re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped))
        return "".join(rendered)

    blocks: list[str] = []
    paragraph: list[str] = []
    items: list[str] = []
    fence: list[str] = []
    in_fence = False

    def flush_paragraph() -> None:
        if paragraph:
            blocks.append(
                "<p>" + "<br>".join(inline(line) for line in paragraph) + "</p>"
            )
            paragraph.clear()

    def flush_items() -> None:
        if items:
            body = "".join(f"<li>{inline(item)}</li>" for item in items)
            blocks.append(f"<ul>{body}</ul>")
            items.clear()

    def flush_fence() -> None:
        blocks.append(
            "<pre><code>"
            + html_module.escape("\n".join(fence))
            + "</code></pre>"
        )
        fence.clear()

    for raw_line in str(value).replace("\r\n", "\n").split("\n"):
        if in_fence:
            if raw_line.strip().startswith("```"):
                in_fence = False
                flush_fence()
            else:
                fence.append(raw_line)
            continue
        line = raw_line.strip()
        if line.startswith("```"):
            flush_paragraph()
            flush_items()
            in_fence = True
            continue
        if not line:
            flush_paragraph()
            flush_items()
            continue
        if line.startswith("## "):
            flush_paragraph()
            flush_items()
            blocks.append(f"<h4>{inline(line[3:].strip())}</h4>")
        elif line.startswith("# "):
            flush_paragraph()
            flush_items()
            blocks.append(f"<h4>{inline(line[2:].strip())}</h4>")
        elif line.startswith("- "):
            flush_paragraph()
            items.append(line[2:].strip())
        else:
            flush_items()
            paragraph.append(line)
    if in_fence:
        flush_fence()
    flush_paragraph()
    flush_items()
    return Markup("\n".join(blocks))


templates.env.filters["ts"] = _format_ts
templates.env.filters["markdown_lite"] = _markdown_lite
templates.env.filters["inline_code"] = _inline_code
templates.env.globals["status_labels"] = STATUS_LABELS
templates.env.globals["reason_labels"] = REASON_LABELS
templates.env.globals["guard_labels"] = GUARD_LABELS


def _set_session_cookie(
    request: Request,
    response: Response,
    session_id: str,
    token: str,
    settings: Settings,
    max_age: int | None = None,
) -> None:
    ttl = max_age if max_age is not None else int(settings.exam_seconds) + 3600
    response.set_cookie(
        COOKIE_NAME,
        f"{session_id}.{token}",
        max_age=ttl,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
        path="/",
    )


def _session_from_cookie(request: Request, session_id: str) -> dict[str, Any] | None:
    raw = request.cookies.get(COOKIE_NAME, "")
    if "." not in raw:
        return None
    cookie_id, token = raw.split(".", 1)
    if cookie_id != session_id:
        return None
    repo: Repository = request.app.state.repo
    row = repo.authenticate(session_id, token)
    if (
        row and row["status"] == "active" and request.app.state.settings.desktop_mode
        and not repo.watches(session_id)
    ):
        return None
    grace = request.app.state.settings.heartbeat_grace_seconds
    at = now()
    if row and row["status"] == "active" and (
        row["deadline"] <= at or row["last_seen"] < at - grace
        or repo.window_violation_pending(session_id)
    ):
        repo.sweep(at, grace)
        row = repo.get_session(session_id)
    return dict(row) if row is not None else None


def _require_session(request: Request, session_id: str) -> dict[str, Any]:
    session = _session_from_cookie(request, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Нет доступа к этой попытке")
    return session


def _require_page(
    request: Request,
    session_id: str,
    *,
    ready: bool = True,
    beacon_key: str = "",
) -> dict[str, Any]:
    session = _require_session(request, session_id)
    key = request.headers.get("x-exam-page") or beacon_key
    if not key or not isinstance(session["tab_id"], str) or not secrets.compare_digest(
        session["tab_id"].encode(), hash_token(key).encode()
    ):
        raise HTTPException(status_code=403, detail="Страница экзамена не подтверждена")
    if ready and session["status"] == "active" and not session["page_ready"]:
        raise HTTPException(status_code=409, detail="Войдите в полноэкранный режим")
    return session


def _require_teacher(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    token = request.query_params.get("token") or request.headers.get("x-teacher-token", "")
    if not secrets.compare_digest(token, settings.teacher_token):
        raise HTTPException(status_code=404, detail="Not found")
    return settings


def _require_desktop(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    if not settings.desktop_mode:
        raise HTTPException(status_code=404, detail="Not found")
    token = request.headers.get("x-desktop-token", "")
    if not secrets.compare_digest(token, settings.desktop_token):
        raise HTTPException(status_code=403, detail="Forbidden")
    return settings


def _desktop_request_allowed(request: Request) -> bool:
    """Restrict the local kiosk to its loopback origin."""
    return request.url.hostname in {"127.0.0.1", "localhost", "::1"}


def _json_state(repo: Repository, session: dict[str, Any], settings: Settings) -> dict[str, Any]:
    if session["status"] == "banned":
        return {"status": "banned"}
    session_tasks = repo.get_session_tasks(session["id"])
    remaining = max(0, int(session["deadline"] - now()))
    limit = attempts_limit(session["exam_id"], settings)
    return {
        "status": session["status"],
        "remaining_seconds": remaining,
        "score": session["score"],
        "total": session["total_tasks"],
        "tasks": [
            {
                "id": row["task_id"],
                "attempts_used": row["attempts_used"],
                "attempts_left": max(0, limit - row["attempts_used"]),
                "best_passed": row["best_passed"],
                "solved": bool(row["solved"]),
            }
            for row in session_tasks
        ],
    }


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    repo = Repository(settings.db_path)
    heartbeat_secret = secrets.token_bytes(32)
    # Only the launcher's immutable configuration can require a native check.
    # Neither a browser header nor a persisted level can downgrade it.
    native_required = settings.desktop_mode and settings.guard_level in {"hard", "focus"}

    def heartbeat_key(session_id: str, sequence: int) -> str:
        message = f"{session_id}:{sequence}".encode()
        return hmac.digest(heartbeat_secret, message, "sha256").hex()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        wake = asyncio.Event()
        loop = asyncio.get_running_loop()
        stopped = False

        def conceal() -> None:
            # Swap events on the ASGI loop. A press between two requests is
            # still visible to the next request through the sequence number.
            application.state.mask_seq += 1
            application.state.mask_wake.set()
            application.state.mask_wake = asyncio.Event()

        def conceal_exam() -> None:
            if not stopped:
                loop.call_soon_threadsafe(conceal)

        def report_window_violation(reason: str) -> None:
            if repo.report_window_violation(reason) and not stopped:
                conceal_exam()
                loop.call_soon_threadsafe(wake.set)

        async def sweeper() -> None:
            while True:
                wake.clear()
                try:
                    await asyncio.to_thread(
                        repo.sweep, now(), settings.heartbeat_grace_seconds
                    )
                except Exception:  # noqa: BLE001, S110 - keep the sweep loop alive
                    pass
                if stopped:
                    return
                try:
                    await asyncio.wait_for(wake.wait(), timeout=2.0)
                except TimeoutError:
                    pass

        application.state.report_window_violation = report_window_violation
        application.state.conceal_exam = conceal_exam
        application.state.mask_seq = 0
        application.state.mask_wake = asyncio.Event()
        task = asyncio.create_task(sweeper())
        public_host = _public_host(settings.host)
        print(f"Экзамен:          http://{public_host}:{settings.port}/")
        print(f"Преподаватель:    http://{public_host}:{settings.port}/teacher?token={settings.teacher_token}")
        print(f"Данные:           {settings.data_dir}")
        try:
            yield
        finally:
            stopped = True
            wake.set()
            await task

    application = FastAPI(
        title="Экзамен: Абрамян, CodeWars, Kaggle",
        version="1.7.2",
        lifespan=lifespan,
    )
    application.state.settings = settings
    application.state.repo = repo
    application.state.desktop_exit = threading.Event()
    application.state.kiosk_launch = secrets.token_urlsafe(32) if settings.desktop_mode else None
    kiosk_token = secrets.token_urlsafe(32)
    application.state.guard_level = settings.guard_level
    application.state.guard_ready = threading.Event()
    application.state.confirm_window = None
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    def confirm_window() -> str | None:
        state = application.state
        if (state.guard_level != settings.guard_level or not state.guard_ready.is_set()
                or state.confirm_window is None):
            return "guard_lost"
        try:
            reason = state.confirm_window()
        except Exception:
            LOGGER.exception("native window confirmation failed")
            return "guard_lost"
        if reason is None and state.guard_ready.is_set() and state.guard_level == settings.guard_level:
            return None
        return reason if isinstance(reason, str) and reason in WINDOW_FAILURES else "guard_lost"

    def confirm_attempt(session: dict[str, Any]) -> None:
        # A late grading worker must never invalidate the next student's exam.
        if not native_required or now() >= session["deadline"]:
            return
        reason = confirm_window() if session["guard_level"] == settings.guard_level else "integrity_lost"
        observed = now()
        if reason and observed < session["deadline"]:
            repo.ban_session(session["id"], reason, observed)

    async def confirmed_session(request: Request, session: dict[str, Any]) -> dict[str, Any]:
        if native_required and session["status"] == "active":
            await asyncio.to_thread(confirm_attempt, session)
            return _require_session(request, session["id"])
        return session

    @application.middleware("http")
    async def security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        path = request.url.path
        if settings.desktop_mode and not _desktop_request_allowed(request):
            return Response(status_code=403)
        if settings.desktop_mode and (
            path in {"/start", "/api/desktop/request-exit"}
            or path.startswith(("/exam/", "/api/exam/", "/result/", "/banned/"))
        ):
            token = request.cookies.get(KIOSK_COOKIE, "")
            if not secrets.compare_digest(token.encode(), kiosk_token.encode()):
                return Response(status_code=403)
        if request.method == "POST" or path.startswith("/exam/"):
            origin = request.headers.get("origin")
            site = request.headers.get("sec-fetch-site", "none")
            if site not in {"same-origin", "none"} or (origin and origin != str(request.base_url).rstrip("/")):
                return Response(status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/static"):
            # Revalidate editor/JS assets after an in-place binary update.
            response.headers["Cache-Control"] = "no-cache, max-age=0"
        else:
            response.headers["Cache-Control"] = "no-store, max-age=0"
        response.headers["X-Frame-Options"] = "DENY"
        # A form with no-referrer sends Origin: null even on our own server.
        response.headers["Referrer-Policy"] = "same-origin" if path == "/" else "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; "
            "base-uri 'self'; form-action 'self'"
        )
        if path.startswith("/exam/"):
            response.headers["Permissions-Policy"] = (
                "display-capture=(), clipboard-read=(), clipboard-write=()"
            )
        return response

    @application.get("/kiosk/{key}")
    async def open_kiosk(key: str) -> Response:
        # The launcher hands off to its own fresh browser profile exactly once.
        launch = application.state.kiosk_launch
        if not launch or not secrets.compare_digest(key.encode(), launch.encode()):
            raise HTTPException(status_code=404)
        application.state.kiosk_launch = None
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(KIOSK_COOKIE, kiosk_token, httponly=True, samesite="strict")
        return response

    @application.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> Response:
        raw = request.cookies.get(COOKIE_NAME, "")
        if "." in raw:
            cookie_id, _ = raw.split(".", 1)
            session = _session_from_cookie(request, cookie_id)
            if session and session["status"] == "active" and session["deadline"] > now():
                return RedirectResponse(f"/exam/{cookie_id}", status_code=303)
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "title": "Экзамен по программированию",
                "error": request.query_params.get("error"),
                "exams": [
                    item for item in exam_catalog() if item["task_count"] > 0
                ],
                "selected_exam": request.query_params.get("exam", DEFAULT_EXAM_ID),
                "desktop_mode": settings.desktop_mode,
                "guard_level": getattr(
                    request.app.state, "guard_level", settings.guard_level
                ),
            },
        )

    @application.post("/start")
    async def start(request: Request) -> Response:
        raw_cookie = request.cookies.get(COOKIE_NAME, "")
        if "." in raw_cookie:
            cookie_id, _ = raw_cookie.split(".", 1)
            existing = _session_from_cookie(request, cookie_id)
            if (
                existing is not None
                and existing["status"] == "active"
                and existing["deadline"] > now()
            ):
                return RedirectResponse(f"/exam/{cookie_id}", status_code=303)
        form = await request.form()
        student_name = str(form.get("name", "")).strip()
        consent = form.get("consent")
        exam_id = str(form.get("exam", DEFAULT_EXAM_ID)).strip() or DEFAULT_EXAM_ID
        if exam_id not in exams_by_id() or not tasks_for_exam(exam_id):
            return RedirectResponse("/?error=exam", status_code=303)
        prefix = "/?error=" if exam_id == DEFAULT_EXAM_ID else f"/?exam={exam_id}&error="
        if not (1 <= len(student_name) <= 100):
            return RedirectResponse(f"{prefix}name", status_code=303)
        if not consent:
            return RedirectResponse(f"{prefix}consent", status_code=303)
        if settings.desktop_mode and not application.state.guard_ready.is_set():
            if not await asyncio.to_thread(application.state.guard_ready.wait, 20):
                raise HTTPException(status_code=503, detail="Контроль окна ещё не готов")
        if native_required:
            if await asyncio.to_thread(confirm_window):
                raise HTTPException(status_code=503, detail="Не удалось подтвердить видимость окна экзамена")
        if settings.desktop_mode and application.state.desktop_exit.is_set():
            raise HTTPException(status_code=409, detail="Киоск завершает работу")
        client_ip = request.client.host if request.client else None
        try:
            session_id, token = start_exam(
                repo, settings, student_name, client_ip, at=now(), exam_id=exam_id
            )
        except KioskOccupied:
            raise HTTPException(status_code=409, detail="На этом компьютере уже идёт экзамен") from None
        created = repo.get_session(session_id)
        max_age = int(settings.exam_seconds) + 3600
        if created is not None:
            max_age = max(60, int(created["deadline"] - now()) + 3600)
        response = RedirectResponse(f"/exam/{session_id}", status_code=303)
        _set_session_cookie(request, response, session_id, token, settings, max_age=max_age)
        return response

    @application.get("/exam/{session_id}", response_class=HTMLResponse)
    async def exam_page(request: Request, session_id: str) -> Response:
        session = _require_session(request, session_id)
        if session["status"] == "banned":
            return RedirectResponse(f"/banned/{session_id}", status_code=303)
        if session["status"] != "active":
            return RedirectResponse(f"/result/{session_id}", status_code=303)
        page_key = secrets.token_urlsafe(32)
        if not repo.claim_page(session_id, page_key):
            return RedirectResponse(f"/banned/{session_id}", status_code=303)
        session_tasks = repo.get_session_tasks(session_id)
        view = build_exam_view(session, session_tasks, settings, at=now())
        exam = get_exam(session["exam_id"])
        config = {
            "sessionId": session_id,
            "pageKey": page_key,
            "heartbeatKey": heartbeat_key(session_id, session["heartbeat_seq"]),
            "remainingSeconds": view["remaining_seconds"],
            "attemptsPerTask": view["attempts_per_task"],
            "maxCodeChars": settings.max_code_chars,
            "desktopMode": settings.desktop_mode,
            "examId": exam.id,
            "examTitle": exam.title,
            "stateUrl": f"/api/exam/{session_id}/state",
            "saveUrl": f"/api/exam/{session_id}/save",
            "runUrl": f"/api/exam/{session_id}/run",
            "finishUrl": f"/api/exam/{session_id}/finish",
            "violationUrl": f"/api/exam/{session_id}/violation",
            "resultUrl": f"/result/{session_id}",
            "bannedUrl": f"/banned/{session_id}",
            "studentName": session["student_name"],
            "totalTasks": session["total_tasks"],
            "tasks": [
                {
                    "id": task["id"],
                    "solved": task["solved"],
                    "attemptsLeft": task["attempts_left"],
                    "totalTests": task["total_tests"],
                }
                for task in view["tasks"]
            ],
        }
        if native_required:
            config["maskUrl"] = f"/api/exam/{session_id}/mask"
            config["maskSeq"] = application.state.mask_seq
        return templates.TemplateResponse(
            request,
            "exam.html",
            {
                "title": f"Экзамен · {exam.short}",
                "view": view,
                "config": config,
                "student_name": session["student_name"],
                "desktop_mode": settings.desktop_mode,
            },
        )

    @application.post("/api/exam/{session_id}/mask")
    async def mask_signal(request: Request, session_id: str, seq: int) -> Response:
        """One-way, page-bound signal. Never refresh the heartbeat or confirm focus."""
        if not native_required:
            raise HTTPException(status_code=404)
        session = _require_page(request, session_id, ready=False)
        if session["status"] != "active":
            return JSONResponse({"status": session["status"]})
        if seq == application.state.mask_seq:
            try:
                await asyncio.wait_for(application.state.mask_wake.wait(), timeout=3.0)
            except TimeoutError:
                return Response(status_code=204)
        return JSONResponse({"seq": application.state.mask_seq})

    @application.get("/api/exam/{session_id}/state")
    async def exam_state(request: Request, session_id: str) -> JSONResponse:
        session = await confirmed_session(request, _require_session(request, session_id))
        return JSONResponse(_json_state(repo, session, settings))

    @application.post("/api/exam/{session_id}/state")
    async def heartbeat(request: Request, session_id: str) -> JSONResponse:
        session = _require_page(request, session_id, ready=False)
        if session["status"] != "active":
            return JSONResponse(_json_state(repo, session, settings))
        mode = request.headers.get("x-exam-mode")
        ready = mode == ("kiosk" if settings.desktop_mode else "fullscreen")
        if not ready and (settings.desktop_mode or mode != "gate" or session["page_ready"]):
            raise HTTPException(status_code=409, detail="Неверный режим окна экзамена")
        sequence = session["heartbeat_seq"]
        supplied = request.headers.get("x-exam-heartbeat", "").encode()
        current = heartbeat_key(session_id, sequence)
        if not secrets.compare_digest(supplied, current.encode()):
            # A lost response may be retried once the next frame is visible.
            # Return the missing challenge without extending the exam lease.
            if sequence > 0 and secrets.compare_digest(
                supplied, heartbeat_key(session_id, sequence - 1).encode()
            ):
                return JSONResponse({"heartbeatKey": current}, status_code=409)
            raise HTTPException(status_code=403, detail="Неверное подтверждение связи")
        # A valid page challenge proves continuity, not visibility. Sample the
        # pinned OS window before advancing either the lease or its counter.
        if native_required:
            await asyncio.to_thread(confirm_attempt, session)
        accepted = repo.heartbeat(
            session_id, now(), settings.heartbeat_grace_seconds, ready, sequence
        )
        session = _require_session(request, session_id)
        data = _json_state(repo, session, settings)
        if session["status"] == "active":
            data["heartbeatKey"] = heartbeat_key(session_id, session["heartbeat_seq"])
            if not accepted:
                return JSONResponse({"heartbeatKey": data["heartbeatKey"]}, status_code=409)
        return JSONResponse(data)

    @application.post("/api/exam/{session_id}/save")
    async def save_code(request: Request, session_id: str, payload: CodePayload) -> JSONResponse:
        session = _require_page(request, session_id)
        if session["status"] != "active":
            return JSONResponse({"error": "not_active", "status": session["status"]}, status_code=409)
        task_row = repo.get_session_task(session_id, payload.task_id)
        if task_row is None:
            raise HTTPException(status_code=404, detail="Задача не найдена")
        code = payload.code
        if len(code) > settings.max_code_chars:
            return JSONResponse(
                {"error": "code_too_long", "limit": settings.max_code_chars}, status_code=413
            )
        language = "python" if session["exam_id"] == "kaggle" else payload.language
        if not repo.save_code(session_id, payload.task_id, code, language=language):
            return JSONResponse({"error": "not_active"}, status_code=409)
        return JSONResponse({"ok": True, "saved_at": now()})

    @application.post("/api/exam/{session_id}/run")
    def run_code(request: Request, session_id: str, payload: CodePayload) -> JSONResponse:
        session = _require_page(request, session_id)
        if session["status"] != "active":
            return JSONResponse({"error": "not_active", "status": session["status"]}, status_code=409)
        task_row = repo.get_session_task(session_id, payload.task_id)
        if task_row is None:
            raise HTTPException(status_code=404, detail="Задача не найдена")
        code = payload.code
        if not code.strip():
            return JSONResponse({"error": "empty_code"}, status_code=400)
        if len(code) > settings.max_code_chars:
            return JSONResponse(
                {"error": "code_too_long", "limit": settings.max_code_chars}, status_code=413
            )
        task = tasks_by_id()[payload.task_id]
        try:
            find_runner()
        except RuntimeError:
            return JSONResponse(
                {"error": "infrastructure", "error_message": "Sandbox helper is missing."},
                status_code=503,
            )
        limit = attempts_limit(session["exam_id"], settings)
        if native_required:
            confirm_attempt(session)
            session = _require_session(request, session_id)
            if session["status"] != "active":
                return JSONResponse({"error": "not_active", "status": session["status"]}, status_code=409)
        attempt, error = repo.consume_attempt(
            session_id, payload.task_id, now(), limit
        )
        if error is not None:
            if error == "timeout":
                repo.finish_session(session_id, "timeout")
            return JSONResponse(
                {"error": error, "attempts_left": 0 if error == "attempts_exhausted" else None},
                status_code=429 if error == "attempts_exhausted" else 409,
            )
        assert attempt is not None
        language = payload.language or dict(task_row).get("language") or "python"
        if task.mode == "notebook" or session["exam_id"] == "kaggle":
            language = "python"
        recorded = False
        try:
            if not repo.save_code(session_id, payload.task_id, code, language=language):
                session = _require_session(request, session_id)
                return JSONResponse({"error": "not_active", "status": session["status"]}, status_code=409)
            if task.mode == "notebook":
                outcome = run_notebook(code, task, settings)
            elif task.mode == "function":
                outcome = run_function_tests(code, task, settings, language=language)
            else:
                outcome = run_tests(
                    code,
                    task.tests,
                    settings,
                    timeout_seconds=task.time_limit_seconds,
                    budget_seconds=task.budget_seconds,
                    language=language,
                )
            confirm_attempt(session)
            repo.sweep(now(), settings.heartbeat_grace_seconds)
            recorded = repo.record_result(
                session_id,
                payload.task_id,
                attempt=attempt,
                passed=outcome.passed,
                total=outcome.total,
                error_kind=outcome.error_kind,
                duration_ms=outcome.duration_ms,
                code=code,
            )
        finally:
            if not recorded:
                repo.abort_check(session_id, payload.task_id, attempt)
        session = _require_session(request, session_id)
        if not recorded or session["status"] != "active":
            return JSONResponse({"error": "not_active", "status": session["status"]}, status_code=409)
        task_row = repo.get_session_task(session_id, payload.task_id)
        return JSONResponse(
            {
                "passed": outcome.passed,
                "total": outcome.total,
                "solved": outcome.solved,
                "attempts_left": max(0, limit - int(task_row["attempts_used"])),
                "attempts_used": int(task_row["attempts_used"]),
                "error_kind": outcome.error_kind,
                "failed_tests": list(outcome.failed_tests),
                "first_failure": outcome.first_failure,
                "error_message": outcome.error_message,
                "stdout": outcome.stdout,
                "duration_ms": outcome.duration_ms,
                "mode": task.mode,
                "score": int(session["score"]) if session else 0,
                "status": session["status"] if session else "active",
            }
        )

    @application.post("/api/exam/{session_id}/finish")
    async def finish(request: Request, session_id: str) -> JSONResponse:
        session = await confirmed_session(request, _require_page(request, session_id))
        if session["status"] == "active":
            reason = "timeout" if session["deadline"] <= now() else "submitted"
            repo.finish_session(session_id, reason)
            session = dict(repo.get_session(session_id))  # type: ignore[arg-type]
        if session["status"] == "banned":
            return JSONResponse({"status": "banned", "redirect": f"/banned/{session_id}"})
        return JSONResponse(
            {
                "status": session["status"],
                "score": session["score"],
                "redirect": f"/result/{session_id}",
            }
        )

    @application.post("/api/exam/{session_id}/violation")
    async def violation(request: Request, session_id: str, payload: ViolationPayload) -> Response:
        session = _require_page(request, session_id, ready=False, beacon_key=payload.page_key)
        if session["status"] != "active":
            return Response(status_code=204)
        reason = payload.reason
        if reason not in {
            "tab_switch",
            "page_closed",
            "browser_closed",
            "heartbeat_lost",
            "fullscreen_exit",
            "focus_lost",
            "window_minimized",
            "kiosk_exit",
        }:
            reason = "tab_switch"
        repo.ban_session(session_id, reason)
        return Response(status_code=204)

    # ------------------------------------------------------------------ desktop
    @application.post("/api/desktop/violation")
    async def desktop_violation(
        request: Request, payload: DesktopViolationPayload
    ) -> Response:
        _require_desktop(request)
        reason = payload.reason
        if reason not in WINDOW_FAILURES and reason not in {"browser_closed", "duplicate_tab"}:
            reason = "focus_lost"
        session = repo.active_kiosk_session()
        if session is not None:
            repo.ban_session(session["id"], reason)
        return Response(status_code=204)

    @application.get("/api/desktop/status")
    async def desktop_status(request: Request) -> JSONResponse:
        _require_desktop(request)
        session = repo.active_kiosk_session()
        if session is not None and native_required:
            await asyncio.to_thread(confirm_attempt, dict(session))
            session = repo.active_kiosk_session()
        payload: dict[str, Any] = {
            "exit_requested": application.state.desktop_exit.is_set(),
            "session": None,
        }
        if session is not None:
            payload["session"] = {
                "id": session["id"],
                "exam_id": session["exam_id"],
                "student_name": session["student_name"],
                "remaining_seconds": max(0, int(session["deadline"] - now())),
            }
        return JSONResponse(payload)

    @application.post("/api/desktop/request-exit")
    async def desktop_request_exit(request: Request) -> JSONResponse:
        if not settings.desktop_mode:
            raise HTTPException(status_code=404, detail="Not found")
        if repo.active_kiosk_session() is not None:
            raise HTTPException(
                status_code=409, detail="Экзамен ещё идёт — завершите его"
            )
        application.state.desktop_exit.set()
        return JSONResponse({"ok": True})

    @application.post("/api/desktop/force-exit")
    async def desktop_force_exit(request: Request) -> JSONResponse:
        _require_teacher(request)
        if not settings.desktop_mode:
            raise HTTPException(status_code=404, detail="Not found")
        session = repo.active_kiosk_session()
        if session is not None:
            repo.ban_session(session["id"], "teacher_aborted")
        application.state.desktop_exit.set()
        return JSONResponse({"ok": True})

    @application.get("/result/{session_id}", response_class=HTMLResponse)
    async def result_page(request: Request, session_id: str) -> Response:
        session = _require_session(request, session_id)
        if session["status"] == "banned":
            return RedirectResponse(f"/banned/{session_id}", status_code=303)
        if session["status"] == "active":
            return RedirectResponse(f"/exam/{session_id}", status_code=303)
        view = build_result_view(session, repo.get_session_tasks(session_id))
        return templates.TemplateResponse(
            request,
            "result.html",
            {
                "title": "Результат",
                "view": view,
                "student_name": session["student_name"],
                "finish_reason": session["finish_reason"],
                "guard_level": session["guard_level"],
                "checked_locally": bool(session["result_mac"]),
                "attempts_per_task": attempts_limit(
                    session["exam_id"], settings
                ),
                "desktop_mode": settings.desktop_mode,
            },
        )

    @application.get("/banned/{session_id}", response_class=HTMLResponse)
    async def banned_page(request: Request, session_id: str) -> Response:
        session = _require_session(request, session_id)
        if session["status"] != "banned":
            return RedirectResponse(
                f"/result/{session_id}" if session["status"] == "finished" else f"/exam/{session_id}",
                status_code=303,
            )
        return templates.TemplateResponse(
            request,
            "banned.html",
            {
                "title": "Экзамен аннулирован",
                "session": session,
                "student_name": session["student_name"],
                "reason": REASON_LABELS.get(session["ban_reason"], session["ban_reason"]),
                "exam": get_exam(session["exam_id"]),
                "desktop_mode": settings.desktop_mode,
            },
        )

    @application.get("/teacher", response_class=HTMLResponse)
    async def teacher(request: Request) -> Response:
        _require_teacher(request)
        sessions, mapping = repo.results()
        exam_filter = request.query_params.get("exam", "")
        if exam_filter:
            sessions = [row for row in sessions if row["exam_id"] == exam_filter]
        catalogue = tasks_by_id()
        rows = []
        for session in sessions:
            task_rows = []
            for item in mapping[session["id"]]:
                task = catalogue[item["task_id"]]
                task_rows.append(
                    {
                        "code": task.code,
                        "title": task.title,
                        "attempts_used": item["attempts_used"],
                        "best_passed": item["best_passed"],
                        "total_tests": item["total_tests"],
                        "solved": bool(item["solved"]),
                    }
                )
            rows.append(
                {
                    "session": dict(session),
                    "tasks": task_rows,
                    "exam_title": get_exam(session["exam_id"]).short,
                    "status_label": STATUS_LABELS.get(session["status"], session["status"]),
                    "reason": REASON_LABELS.get(session["ban_reason"], session["ban_reason"] or "—"),
                }
            )
        return templates.TemplateResponse(
            request,
            "teacher.html",
            {
                "title": "Результаты экзамена",
                "rows": rows,
                "total": len(rows),
                "token": request.query_params.get("token", ""),
                "exam_filter": exam_filter,
                "exams": exam_catalog(),
                "desktop_mode": settings.desktop_mode,
            },
        )

    @application.get("/teacher/export.csv")
    async def export_csv(request: Request) -> StreamingResponse:
        _require_teacher(request)
        sessions, mapping = repo.results()
        exam_filter = request.query_params.get("exam", "")
        if exam_filter:
            sessions = [row for row in sessions if row["exam_id"] == exam_filter]
        catalogue = tasks_by_id()
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";")
        task_columns = max(
            (len(mapping[session["id"]]) for session in sessions),
            default=0,
        )
        header = [
            "id",
            "student",
            "exam",
            "started_at",
            "finished_at",
            "status",
            "score",
            "reason",
        ]
        for index in range(1, task_columns + 1):
            header.extend([f"task_{index}", f"passed_{index}"])
        writer.writerow(header)
        for session in sessions:
            row = [
                session["id"],
                _csv_safe(session["student_name"]),
                get_exam(session["exam_id"]).short,
                _format_ts(session["started_at"]),
                _format_ts(session["finished_at"]),
                STATUS_LABELS.get(session["status"], session["status"]),
                session["score"],
                REASON_LABELS.get(session["ban_reason"], session["ban_reason"] or (
                    "Целостность записи не подтверждена" if session["guard_level"] == "unknown" else ""
                )),
            ]
            items = mapping[session["id"]]
            for position in range(task_columns):
                if position < len(items):
                    item = items[position]
                    row.extend(
                        [
                            catalogue[item["task_id"]].code,
                            f"{item['best_passed']}/{item['total_tests']}",
                        ]
                    )
                else:
                    row.extend(["", ""])
            writer.writerow(row)
        data = "\ufeff" + buffer.getvalue()
        headers = {"Content-Disposition": "attachment; filename=exam-results.csv"}
        return StreamingResponse(iter([data]), media_type="text/csv; charset=utf-8", headers=headers)

    return application


def run() -> None:
    """Run the plain web version (no native kiosk shell)."""
    settings = Settings.from_env()
    application = create_app(settings)
    url = f"http://{_public_host(settings.host)}:{settings.port}/"
    if settings.open_browser:
        threading.Timer(1.2, open_web_browser, args=(url, settings.browser)).start()
    uvicorn.run(
        application,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level,
        loop="asyncio",
        http="h11",
        ws="none",
    )


if __name__ == "__main__":
    run()
