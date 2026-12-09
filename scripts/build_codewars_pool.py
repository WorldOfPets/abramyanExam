"""Merge the base CodeWars pack with the extra kyu packs.

The final ``tasks_codewars.json`` is the pool used by the exam. Every ticket
takes 3 tasks from 8 kyu, 3 from 7 kyu, 2 from 6 kyu and 2 from 5 kyu.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "app" / "content"
OUT = CONTENT / "tasks_codewars.json"
SOURCES = (
    "build_codewars_pack.py",
    "build_codewars_8kyu.py",
    "build_codewars_7kyu.py",
    "build_codewars_6kyu.py",
    "build_codewars_5kyu.py",
)
EXPECTED_BLOCKS = ("cw-8kyu", "cw-7kyu", "cw-6kyu", "cw-5kyu")


def _load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def build_tasks() -> tuple[list[dict[str, Any]], dict[str, Callable[[str], str]]]:
    tasks: list[dict[str, Any]] = []
    solvers: dict[str, Callable[[str], str]] = {}
    for index, source in enumerate(SOURCES):
        path = CONTENT / source
        if not path.exists():
            raise FileNotFoundError(f"missing CodeWars source: {path}")
        module = _load(path, f"codewars_pool_{index}")
        module_tasks, module_solvers = module.build_tasks()
        for task in module_tasks:
            task_id = task["id"]
            if task_id in solvers:
                raise ValueError(f"duplicate CodeWars task id: {task_id}")
            tasks.append(task)
            solvers[task_id] = module_solvers[task_id]
    return tasks, solvers


def main() -> None:
    tasks, solvers = build_tasks()
    counts = {block: 0 for block in EXPECTED_BLOCKS}
    for task in tasks:
        block = task["block"]
        if block not in counts:
            raise ValueError(f"{task['id']}: unknown block {block}")
        counts[block] += 1
        if not task.get("entry_point"):
            raise ValueError(f"{task['id']}: missing entry point")
        if len(task.get("tests", ())) != 6:
            raise ValueError(f"{task['id']}: expected 6 tests")
        for test in task["tests"]:
            if solvers[task["id"]](test["input"]) != test["output"]:
                raise ValueError(f"{task['id']}: solver mismatch")
    if any(count == 0 for count in counts.values()):
        raise ValueError(f"empty CodeWars block: {counts}")
    OUT.write_text(
        json.dumps(tasks, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {OUT}")
    print(f"tasks: {len(tasks)}")
    for block, count in counts.items():
        print(f"  {block}: {count}")
    print(f"tests: {sum(len(task['tests']) for task in tasks)}")


if __name__ == "__main__":
    main()
