from __future__ import annotations

import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest
from py_mini_racer import MiniRacer

from app.exam import javascript_starter, public_task
from app.main import _markdown_lite
from app.tasks import (
    BLOCK_ORDER,
    all_tasks,
    exam_catalog,
    exams,
    tasks_by_block,
    tasks_by_exam,
    tasks_by_id,
)

CONTENT = Path(__file__).resolve().parents[1] / "app" / "content"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def abramyan_builder():
    module = _load(CONTENT / "build_tests.py", "task_builder")
    for name in ("build_integer", "build_if", "build_for", "build_proc", "build_series"):
        getattr(module, name)()
    return module


@pytest.fixture(scope="module")
def codewars_builder():
    return _load(
        Path(__file__).resolve().parents[1] / "scripts" / "build_codewars_pool.py",
        "codewars_builder",
    )


def test_catalogue_has_expected_counts() -> None:
    expected = {"abramyan": 100, "codewars": 150, "kaggle": 113}
    assert {exam.id: len(tasks_by_exam()[exam.id]) for exam in exams()} == expected
    assert len(all_tasks()) == 363
    catalog = {item["id"]: item for item in exam_catalog()}
    assert catalog["abramyan"]["task_count"] == 100
    assert catalog["codewars"]["task_count"] == 150
    assert catalog["kaggle"]["task_count"] == 113


def test_abramyan_has_20_tasks_in_each_block() -> None:
    for block in BLOCK_ORDER:
        tasks = tasks_by_block("abramyan")[block]
        assert len(tasks) == 20, block
        assert [task.number for task in tasks] == list(range(1, 21)), block


@pytest.mark.parametrize("exam_id", ["abramyan", "codewars", "kaggle"])
def test_every_section_has_tasks(exam_id: str) -> None:
    exam = next(item for item in exams() if item.id == exam_id)
    assert exam.sections
    for section in exam.sections:
        assert tasks_by_block(exam_id)[section.id], (exam_id, section.id)


def test_every_task_has_statement_sample_and_hidden_tests() -> None:
    for task in all_tasks():
        assert task.title
        assert len(task.statement) > 20, task.id
        assert task.input_format and task.output_format
        if task.mode == "notebook":
            assert task.setup_code and task.starter_code
            assert task.check_code and task.question_var
            assert task.total_tests == 1
            continue
        if task.mode == "function":
            assert task.entry_point and task.starter_code
            assert task.entry_point.isidentifier()
        assert task.sample_input and task.sample_output
        assert len(task.tests) >= 5, task.id
        for case in task.tests:
            assert case["input"] is not None
            assert case["output"] != "", task.id


def test_hidden_tests_are_unique_per_task() -> None:
    for task in all_tasks():
        inputs = [case["input"] for case in task.tests]
        assert len(inputs) == len(set(inputs)), task.id


def test_abramyan_reference_solutions(abramyan_builder) -> None:
    specs = {spec["id"]: spec for spec in abramyan_builder.SPECS}
    tasks = [task for task in all_tasks() if task.exam == "abramyan"]
    assert set(specs) == {task.id for task in tasks}
    for task in tasks:
        spec = specs[task.id]
        for case in task.tests:
            produced = spec["ref"](case["input"]).strip("\n")
            assert produced == case["output"], (task.id, case["input"])
        sample = spec["ref"](task.sample_input).strip("\n")
        assert sample == task.sample_output, task.id


def test_markdown_lite_preserves_examples_and_escapes_html() -> None:
    rendered = str(_markdown_lite(tasks_by_id()["cw-6kyu-27"].statement))
    assert "<pre><code>" in rendered
    assert "tower_builder(3)" in rendered
    assert "***" in rendered
    assert "<strong>" not in rendered

    formatted = str(_markdown_lite(tasks_by_id()["cw-5kyu-35"].statement))
    assert "(p1**k1)(p2**k2)" in formatted
    assert "<strong>" not in formatted

    unsafe = str(_markdown_lite("<script>alert(1)</script>"))
    assert "<script>" not in unsafe
    assert "&lt;script&gt;" in unsafe


def test_javascript_starters_are_valid_and_keep_defaults() -> None:
    context = MiniRacer()
    for task in tasks_by_exam()["codewars"]:
        context.eval(javascript_starter(task, "codewars"))
    title = javascript_starter(tasks_by_id()["cw-6kyu-34"], "codewars")
    assert 'minor_words = ""' in title


def test_method_notes_are_exposed_for_complex_tasks() -> None:
    task = tasks_by_id()["cw-5kyu-02"]
    assert task.method_note
    assert "hex" in task.method_note.lower()
    public = public_task(task, "codewars")
    assert public["method_note"] == task.method_note


def test_codewars_pack_matches_generator(codewars_builder) -> None:
    tasks, solvers = codewars_builder.build_tasks()
    stored = {task.id: task for task in tasks_by_exam()["codewars"]}
    assert set(stored) == {task["id"] for task in tasks}
    assert len(tasks) == 150
    assert Counter(task["block"] for task in tasks) == {
        "cw-8kyu": 40,
        "cw-7kyu": 40,
        "cw-6kyu": 35,
        "cw-5kyu": 35,
    }
    for item in tasks:
        task = stored[item["id"]]
        assert task.mode == "function"
        assert task.entry_point
        assert task.starter_code
        for case in task.tests:
            assert solvers[task.id](case["input"]).strip("\n") == case["output"]
        assert len(task.tests) == 6


def test_kaggle_pack_matches_sources() -> None:
    sources = (
        "tasks_kaggle_learn_exact.json",
        "tasks_kaggle_adapted_1.json",
        "tasks_kaggle_adapted_2.json",
        "tasks_kaggle_adapted_3.json",
    )
    expected: set[str] = set()
    for name in sources:
        items = json.loads((CONTENT / name).read_text(encoding="utf-8"))
        expected.update(item["id"] for item in items)
    stored = {task.id: task for task in tasks_by_exam()["kaggle"]}
    assert set(stored) == expected
    exam = next(item for item in exams() if item.id == "kaggle")
    blocks = {task.block for task in stored.values()}
    assert blocks == {section.id for section in exam.sections}
    assert len(blocks) == 17
    for task in stored.values():
        if task.mode == "notebook":
            assert task.setup_code and task.starter_code
            assert task.check_code and task.question_var
            continue
        assert len(task.tests) == 6, task.id
        assert task.sample_input == task.tests[0]["input"]
        assert task.sample_output == task.tests[0]["output"]
        assert task.time_limit_seconds
        assert task.budget_seconds


def test_kaggle_exact_translations_are_complete() -> None:
    exact = json.loads(
        (CONTENT / "tasks_kaggle_learn_exact.json").read_text(encoding="utf-8")
    )
    translations = json.loads(
        (CONTENT / "kaggle_learn_translations.json").read_text(encoding="utf-8")
    )
    assert {task["id"] for task in exact} == set(translations)
    for task in exact:
        translation = translations[task["id"]]
        assert "Задача" in translation["title"]
        assert "## Что нужно сделать" in translation["statement"]
        assert any("А" <= char <= "я" or char in "Ёё" for char in translation["statement"])


def test_kaggle_statements_do_not_leak_markdown_escapes() -> None:
    for task in tasks_by_exam()["kaggle"]:
        assert "\\$" not in task.statement, task.id
        assert "\\$" not in task.statement_html, task.id


def test_task_statements_are_russian() -> None:
    for task in all_tasks():
        if task.exam == "codewars":
            assert "По мотивам ката CodeWars" in task.statement, task.id
        if task.block in {"kl-python", "kl-intro"}:
            assert "Задача" in task.title, task.id
            assert "## Что нужно сделать" in task.statement, task.id
            assert any("А" <= char <= "я" or char in "Ёё" for char in task.statement)


@pytest.mark.parametrize("exam_id", ["abramyan", "codewars", "kaggle"])
def test_block_metadata(exam_id: str) -> None:
    exam = next(item for item in exams() if item.id == exam_id)
    for section in exam.sections:
        tasks = tasks_by_block(exam_id)[section.id]
        assert all(task.block == section.id for task in tasks)
        assert all(task.code for task in tasks)
        for task in tasks:
            if task.mode == "notebook":
                assert task.total_tests == 1
            else:
                assert task.total_tests >= 5
