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
    "build_codewars_8kyu_more.py",
    "build_codewars_7kyu_more.py",
    "build_codewars_6kyu_more.py",
    "build_codewars_5kyu_more.py",
)
EXPECTED_BLOCKS = ("cw-8kyu", "cw-7kyu", "cw-6kyu", "cw-5kyu")

# Short method hints shown in the exam for the trickier katas.
METHOD_NOTES = {
    "cw-6kyu-19": (
        "Разложите число по убывающим номиналам: 1000, 900, 500, 400, 100, "
        "90, 50, 40, 10, 9, 5, 4, 1. Пока число не меньше номинала, "
        "дописывайте его символ и вычитайте номинал."
    ),
    "cw-6kyu-20": (
        "Идите по строке слева направо. Если значение текущего символа меньше "
        "следующего, вычтите его, иначе прибавьте."
    ),
    "cw-6kyu-23": (
        "Слова разделены тремя пробелами, буквы — одним. Разбейте строку на "
        "слова, каждое слово — на коды и найдите буквы в обратном словаре."
    ),
    "cw-6kyu-24": (
        "Просуммируйте цифры числа в степенях 1, 2, 3, ... и проверьте, "
        "делится ли исходное число на эту сумму без остатка."
    ),
    "cw-7kyu-29": (
        "Извлеките корень и проверьте, что он целый. Если да, верните "
        "`(root + 1) ** 2`, иначе `-1`."
    ),
    "cw-7kyu-31": (
        "Сложите биты по формуле `bit * 2 ** позиция`, начиная с нулевой "
        "позиции справа."
    ),
    "cw-5kyu-13": (
        "Считайте не сами нули, а множители 5: "
        "`n // 5 + n // 25 + n // 125 + ...`. Двоек в факториале всегда "
        "больше, поэтому ответ определяется пятёрками."
    ),
    "cw-5kyu-18": (
        "Используйте алгоритм Кадане: поддерживайте текущую сумму и максимум. "
        "Если текущая сумма стала отрицательной, начните заново с 0. "
        "Пустой массив даёт 0."
    ),
    "cw-5kyu-19": (
        "Переведите каждый октет в число и соберите адрес как "
        "`a * 256**3 + b * 256**2 + c * 256 + d`. Ответ — разность двух чисел."
    ),
    "cw-5kyu-20": (
        "Последовательно делите число на 256 с остатком: остатки дадут октеты "
        "справа налево. Соберите их через точку."
    ),
    "cw-5kyu-24": (
        "Нумеруйте людей с 1. На каждом шаге удаляйте "
        "`(k - 1) % len(people)`-го и продолжайте со следующего. Для больших "
        "`n` подойдёт рекурсия `J(n, k) = (J(n - 1, k) + k) % n`."
    ),
    "cw-5kyu-35": (
        "Делите число на 2, затем перебирайте нечётные делители до корня. "
        "Каждый найденный простой множитель добавляйте в ответ со степенью."
    ),
}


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
            if not task.get("method_note") and task_id in METHOD_NOTES:
                task["method_note"] = METHOD_NOTES[task_id]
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
