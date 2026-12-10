"""Exam and task catalogues loaded from generated JSON files."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cache, lru_cache
from typing import Any

from app.paths import resource_path

MANIFEST_FILE = "exams.json"
DEFAULT_EXAM_ID = "abramyan"
ABRAMYAN_BLOCK_ORDER = ("integer", "if", "for", "proc", "series")
# Kept for code and tests written before multi-exam support.
BLOCK_ORDER = ABRAMYAN_BLOCK_ORDER
BLOCK_TITLES = {
    "integer": "Целые числа",
    "if": "Условный оператор",
    "for": "Цикл с параметром",
    "proc": "Процедуры и функции",
    "series": "Последовательности",
}


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    description: str


@dataclass(frozen=True)
class Exam:
    id: str
    title: str
    short: str
    brand_mark: str
    tagline: str
    description: str
    duration_minutes: float
    attempts_per_task: int
    tasks_file: str
    sections: tuple[Section, ...]
    pick_count: int = 5
    selection: str = "sections"
    picks: dict[str, int] = field(default_factory=dict)

    def section(self, section_id: str) -> Section | None:
        return next((item for item in self.sections if item.id == section_id), None)


@dataclass(frozen=True)
class Task:
    id: str
    exam: str
    block: str
    block_title: str
    number: int
    code: str
    title: str
    statement: str
    input_format: str
    output_format: str
    sample_input: str
    sample_output: str
    tests: tuple[dict[str, str], ...]
    time_limit_seconds: float | None = None
    budget_seconds: float | None = None
    mode: str = "stdin"
    setup_code: str = ""
    starter_code: str = ""
    statement_html: str = ""
    check_code: str = ""
    question_var: str = "q1"
    entry_point: str = ""
    method_note: str = ""
    source_url: str = ""
    course: str = ""
    lesson: str = ""

    @property
    def total_tests(self) -> int:
        return 1 if self.mode == "notebook" else len(self.tests)


@lru_cache(maxsize=1)
def exams() -> tuple[Exam, ...]:
    path = resource_path("app", "content", MANIFEST_FILE)
    raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    result = []
    for item in raw["exams"]:
        result.append(
            Exam(
                id=item["id"],
                title=item["title"],
                short=item.get("short", item["title"]),
                brand_mark=item.get("brand_mark", "•"),
                tagline=item.get("tagline", ""),
                description=item.get("description", ""),
                duration_minutes=float(item.get("duration_minutes", 30)),
                attempts_per_task=int(item.get("attempts_per_task", 10)),
                tasks_file=item["tasks_file"],
                pick_count=int(item.get("pick", 5)),
                selection=item.get("selection", "sections"),
                picks={
                    str(section): int(count)
                    for section, count in item.get("picks", {}).items()
                },
                sections=tuple(
                    Section(
                        id=section["id"],
                        title=section["title"],
                        description=section.get("description", ""),
                    )
                    for section in item["sections"]
                ),
            )
        )
    return tuple(result)


@lru_cache(maxsize=1)
def exams_by_id() -> dict[str, Exam]:
    return {exam.id: exam for exam in exams()}


def get_exam(exam_id: str | None) -> Exam:
    return exams_by_id().get(exam_id or DEFAULT_EXAM_ID, exams_by_id()[DEFAULT_EXAM_ID])


@lru_cache(maxsize=1)
def all_tasks() -> tuple[Task, ...]:
    tasks: list[Task] = []
    seen: set[str] = set()
    for exam in exams():
        path = resource_path("app", "content", exam.tasks_file)
        try:
            raw: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            # A pack can be omitted from a cut-down build; other exams still work.
            continue
        for item in raw:
            task_id = item["id"]
            if task_id in seen:
                raise ValueError(f"duplicate task id: {task_id}")
            seen.add(task_id)
            tasks.append(
                Task(
                    id=task_id,
                    exam=exam.id,
                    block=item["block"],
                    block_title=item["block_title"],
                    number=item["number"],
                    code=item["code"],
                    title=item["title"],
                    statement=item["statement"],
                    input_format=item["input_format"],
                    output_format=item["output_format"],
                    sample_input=item["sample_input"],
                    sample_output=item["sample_output"],
                    tests=tuple(item.get("tests", ())),
                    time_limit_seconds=item.get("time_limit_seconds"),
                    budget_seconds=item.get("budget_seconds"),
                    mode=item.get("mode", "stdin"),
                    setup_code=item.get("setup_code", ""),
                    starter_code=item.get("starter_code", ""),
                    statement_html=item.get("statement_html", ""),
                    check_code=item.get("check_code", ""),
                    question_var=item.get("question_var", "q1"),
                    entry_point=item.get("entry_point", ""),
                    method_note=item.get("method_note", ""),
                    source_url=item.get("source_url", ""),
                    course=item.get("course", ""),
                    lesson=item.get("lesson", ""),
                )
            )
    return tuple(tasks)


@lru_cache(maxsize=1)
def tasks_by_id() -> dict[str, Task]:
    return {task.id: task for task in all_tasks()}


@lru_cache(maxsize=1)
def tasks_by_exam() -> dict[str, tuple[Task, ...]]:
    grouped: dict[str, list[Task]] = {exam.id: [] for exam in exams()}
    for task in all_tasks():
        grouped.setdefault(task.exam, []).append(task)
    return {exam_id: tuple(items) for exam_id, items in grouped.items()}


@cache
def tasks_by_block(exam_id: str = DEFAULT_EXAM_ID) -> dict[str, tuple[Task, ...]]:
    exam = get_exam(exam_id)
    return {
        section.id: tuple(
            task for task in tasks_by_exam().get(exam.id, ()) if task.block == section.id
        )
        for section in exam.sections
    }


def tasks_for_exam(exam_id: str) -> tuple[Task, ...]:
    return tasks_by_exam().get(get_exam(exam_id).id, ())


@lru_cache(maxsize=1)
def exam_catalog() -> tuple[dict[str, Any], ...]:
    """Template-friendly exam descriptions with task counts."""
    catalog = []
    for exam in exams():
        section_counts = {
            section.id: len(tasks_by_block(exam.id).get(section.id, ()))
            for section in exam.sections
        }
        catalog.append(
            {
                "id": exam.id,
                "title": exam.title,
                "short": exam.short,
                "brand_mark": exam.brand_mark,
                "tagline": exam.tagline,
                "description": exam.description,
                "duration_minutes": int(exam.duration_minutes),
                "attempts_per_task": exam.attempts_per_task,
                "pick_count": exam.pick_count,
                "task_count": sum(section_counts.values()),
                "sections": [
                    {
                        "id": section.id,
                        "title": section.title,
                        "description": section.description,
                        "task_count": section_counts[section.id],
                    }
                    for section in exam.sections
                ],
            }
        )
    return tuple(catalog)
