"""Exam session orchestration and template view models."""

from __future__ import annotations

import ast
import json
import random
import secrets
from typing import Any

from app.config import Settings
from app.db import Repository
from app.tasks import DEFAULT_EXAM_ID, Exam, Task, get_exam, tasks_by_block, tasks_by_id


def section_icons(exam: Exam) -> dict[str, str]:
    return {
        section.id: f"{index:02d}"
        for index, section in enumerate(exam.sections, start=1)
    }


def attempts_limit(exam_id: str, settings: Settings) -> int:
    """Per-exam attempt limit, unless Settings explicitly overrides it."""
    if settings.attempts_per_task is not None:
        return settings.attempts_per_task
    return get_exam(exam_id).attempts_per_task


def choose_tasks(
    exam_id: str = DEFAULT_EXAM_ID,
    rng: random.Random | None = None,
) -> list[Task]:
    """Pick exactly one random task from every section of an exam."""
    randomizer = rng or secrets.SystemRandom()
    exam = get_exam(exam_id)
    pools = tasks_by_block(exam.id)
    if exam.selection == "random":
        pool = [
            task
            for section in exam.sections
            for task in pools.get(section.id, ())
        ]
        if len(pool) < exam.pick_count:
            raise ValueError(
                f"exam {exam.id!r} has {len(pool)} tasks, needs {exam.pick_count}"
            )
        return randomizer.sample(pool, exam.pick_count)
    selected: list[Task] = []
    for section in exam.sections:
        pool = pools.get(section.id, ())
        count = exam.picks.get(section.id, 1)
        if len(pool) < count:
            raise ValueError(
                f"section {section.id!r} has {len(pool)} tasks, needs {count} "
                f"in exam {exam.id!r}"
            )
        selected.extend(randomizer.sample(pool, count))
    return selected


def start_exam(
    repository: Repository,
    settings: Settings,
    student_name: str,
    client_ip: str | None,
    at: float,
    exam_id: str = DEFAULT_EXAM_ID,
) -> tuple[str, str]:
    exam = get_exam(exam_id)
    tasks = choose_tasks(exam.id)
    if settings.duration_override_minutes is not None:
        minutes = settings.duration_override_minutes
    elif settings.exam_minutes != 30.0:
        # Preserve the historical Settings(exam_minutes=...) behaviour used by
        # tests and by callers that construct Settings directly.
        minutes = settings.exam_minutes
    else:
        minutes = exam.duration_minutes
    return repository.create_session(
        student_name=student_name.strip(),
        tasks=tasks,
        started_at=at,
        deadline=at + minutes * 60,
        client_ip=client_ip,
        exam_id=exam.id,
        guard_level=settings.guard_level if settings.desktop_mode else "web",
    )


def python_starter(task: Task, exam_id: str) -> str:
    if task.starter_code:
        return task.starter_code
    if exam_id == "kaggle":
        return (
            "# dataset: входной CSV уже открыт как файловый объект\n"
            "# import pandas as pd\n"
            "# df = pd.read_csv(dataset)\n"
            "# Выведите ответ через print()\n"
        )
    return (
        f"# {task.code}\n"
        "# Читайте данные через input(), выводите ответ через print()\n"
    )


def _js_default(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant):
        value = node.value
        if value is None:
            return "null"
        if value is True:
            return "true"
        if value is False:
            return "false"
        if isinstance(value, str):
            return json.dumps(value, ensure_ascii=False)
        if isinstance(value, (int, float)):
            return repr(value)
    if (
        isinstance(node, ast.UnaryOp)
        and isinstance(node.op, ast.USub)
        and isinstance(node.operand, ast.Constant)
        and isinstance(node.operand.value, (int, float))
    ):
        return "-" + repr(node.operand.value)
    return None


def _js_params(python_code: str) -> str | None:
    try:
        tree = ast.parse(python_code)
    except SyntaxError:
        return None
    function = next(
        (node for node in tree.body if isinstance(node, ast.FunctionDef)),
        None,
    )
    if function is None:
        return None
    positional = [*function.args.posonlyargs, *function.args.args]
    defaults: list[ast.AST | None] = [None] * (
        len(positional) - len(function.args.defaults)
    ) + list(function.args.defaults)
    parts: list[str] = []
    for argument, default in zip(positional, defaults):
        piece = argument.arg
        if default is not None:
            rendered = _js_default(default)
            if rendered is not None:
                piece += f" = {rendered}"
        parts.append(piece)
    if function.args.vararg is not None:
        parts.append("..." + function.args.vararg.arg)
    if function.args.kwarg is not None:
        return None
    return ", ".join(parts)


def javascript_starter(task: Task, exam_id: str) -> str:
    if exam_id not in {"abramyan", "codewars"}:
        return ""
    if task.mode == "function":
        params = _js_params(task.starter_code) or ""
        return (
            f"function {task.entry_point}({params}) {{\n"
            "  // ваш код\n"
            "  return null;\n"
            "}\n"
        )
    return (
        f"// {task.code}\n"
        "// Читайте строки через input(), выводите ответ через print()\n"
    )


def public_task(task: Task, exam_id: str = "") -> dict[str, Any]:
    return {
        "id": task.id,
        "exam": task.exam,
        "code": task.code,
        "block": task.block,
        "block_title": task.block_title,
        "number": task.number,
        "title": task.title,
        "statement": task.statement,
        "input_format": task.input_format,
        "output_format": task.output_format,
        "sample_input": task.sample_input,
        "sample_output": task.sample_output,
        "total_tests": task.total_tests,
        "mode": task.mode,
        "starter_code": python_starter(task, exam_id),
        "starter_code_js": javascript_starter(task, exam_id),
        "statement_html": task.statement_html,
        "entry_point": task.entry_point,
        "method_note": task.method_note,
        "source_url": task.source_url,
        "course": task.course,
        "lesson": task.lesson,
    }


def _exam_info(session: dict[str, Any] | Any) -> Exam:
    try:
        exam_id = session["exam_id"]
    except (KeyError, IndexError):
        exam_id = DEFAULT_EXAM_ID
    return get_exam(exam_id)


def build_exam_view(
    session: dict[str, Any] | Any,
    session_tasks: list[Any],
    settings: Settings,
    at: float,
) -> dict[str, Any]:
    exam = _exam_info(session)
    catalogue = tasks_by_id()
    icons = section_icons(exam)
    limit = attempts_limit(exam.id, settings)
    tasks = []
    for row in session_tasks:
        task = catalogue[row["task_id"]]
        tasks.append(
            {
                **public_task(task, exam.id),
                "position": row["position"],
                "attempts_used": row["attempts_used"],
                "attempts_left": max(0, limit - row["attempts_used"]),
                "best_passed": row["best_passed"],
                "solved": bool(row["solved"]),
                "saved_code": row["code"],
                "saved_language": dict(row).get("language", "python"),
                "icon": icons.get(task.block, "•"),
            }
        )
    remaining = max(0, int(session["deadline"] - at))
    return {
        "session": dict(session),
        "exam": {
            "id": exam.id,
            "title": exam.title,
            "short": exam.short,
            "brand_mark": exam.brand_mark,
            "tagline": exam.tagline,
            "duration_minutes": int(exam.duration_minutes),
        },
        "tasks": tasks,
        "remaining_seconds": remaining,
        "attempts_per_task": limit,
        "exam_seconds": int(settings.exam_seconds),
        "solved_count": sum(1 for task in tasks if task["solved"]),
    }


def build_result_view(
    session: dict[str, Any] | Any,
    session_tasks: list[Any],
) -> dict[str, Any]:
    exam = _exam_info(session)
    catalogue = tasks_by_id()
    rows = []
    for row in session_tasks:
        task = catalogue[row["task_id"]]
        rows.append(
            {
                "task": public_task(task, exam.id),
                "attempts_used": row["attempts_used"],
                "best_passed": row["best_passed"],
                "total_tests": row["total_tests"],
                "solved": bool(row["solved"]),
                "code": row["code"],
            }
        )
    return {
        "session": dict(session),
        "exam": {
            "id": exam.id,
            "title": exam.title,
            "short": exam.short,
            "brand_mark": exam.brand_mark,
            "tagline": exam.tagline,
        },
        "rows": rows,
        "solved_count": sum(1 for row in rows if row["solved"]),
        "total": len(rows),
    }
