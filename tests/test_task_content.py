from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from app.tasks import (
    BLOCK_ORDER,
    all_tasks,
    exam_catalog,
    exams,
    tasks_by_block,
    tasks_by_exam,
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
    return _load(CONTENT / "build_codewars_pack.py", "codewars_builder")


@pytest.fixture(scope="module")
def kaggle_builder():
    module = _load(CONTENT / "build_kaggle_pack.py", "kaggle_builder")
    module.build_python()
    module.build_pandas()
    module.build_cleaning()
    module.build_grouping()
    module.build_ml()
    return module


def test_catalogue_has_expected_counts() -> None:
    expected = {"abramyan": 100, "codewars": 20, "kaggle": 20}
    assert {exam.id: len(tasks_by_exam()[exam.id]) for exam in exams()} == expected
    assert len(all_tasks()) == 140
    catalog = {item["id"]: item for item in exam_catalog()}
    assert catalog["abramyan"]["task_count"] == 100
    assert catalog["codewars"]["task_count"] == 20
    assert catalog["kaggle"]["task_count"] == 20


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


def test_codewars_pack_matches_generator(codewars_builder) -> None:
    tasks, solvers = codewars_builder.build_tasks()
    stored = {task.id: task for task in tasks_by_exam()["codewars"]}
    assert set(stored) == {task["id"] for task in tasks}
    for item in tasks:
        task = stored[item["id"]]
        for case in task.tests:
            assert solvers[task.id](case["input"]).strip("\n") == case["output"]
        assert len(task.tests) == 6


def test_kaggle_pack_matches_generator(kaggle_builder) -> None:
    specs = {spec["id"]: spec for spec in kaggle_builder.SPECS}
    stored = {task.id: task for task in tasks_by_exam()["kaggle"]}
    assert set(stored) == set(specs)
    for task_id in specs:
        task = stored[task_id]
        solver = kaggle_builder.SOLVERS[task_id]
        for case in task.tests:
            assert solver(case["input"]).strip("\n") == case["output"]
        assert task.time_limit_seconds == 8
        assert task.budget_seconds == 30


@pytest.mark.parametrize("exam_id", ["abramyan", "codewars", "kaggle"])
def test_block_metadata(exam_id: str) -> None:
    exam = next(item for item in exams() if item.id == exam_id)
    for section in exam.sections:
        tasks = tasks_by_block(exam_id)[section.id]
        assert all(task.block == section.id for task in tasks)
        assert all(task.code for task in tasks)
        assert all(task.total_tests >= 5 for task in tasks)
