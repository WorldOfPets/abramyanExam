"""Combine exact Kaggle Learn imports with the adapted offline packs."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "app" / "content"
OUT = CONTENT / "tasks_kaggle_learn.json"

SOURCES = [
    CONTENT / "tasks_kaggle_learn_exact.json",
    CONTENT / "tasks_kaggle_adapted_1.json",
    CONTENT / "tasks_kaggle_adapted_2.json",
    CONTENT / "tasks_kaggle_adapted_3.json",
]


def main() -> int:
    tasks: list[dict] = []
    seen: set[str] = set()
    for path in SOURCES:
        if not path.exists():
            print(f"missing {path}")
            continue
        items = json.loads(path.read_text(encoding="utf-8"))
        for item in items:
            task_id = item["id"]
            if task_id in seen:
                raise ValueError(f"duplicate task id: {task_id}")
            seen.add(task_id)
            if item.get("mode") == "notebook":
                for key in ("setup_code", "starter_code", "check_code", "question_var"):
                    if not item.get(key):
                        raise ValueError(f"{task_id}: missing {key}")
            else:
                item.setdefault("time_limit_seconds", 8)
                item.setdefault("budget_seconds", 30)
                tests = item.get("tests") or []
                if len(tests) < 5:
                    raise ValueError(f"{task_id}: expected at least 5 tests")
                if item.get("sample_input") != tests[0]["input"]:
                    raise ValueError(f"{task_id}: sample_input mismatch")
                if item.get("sample_output") != tests[0]["output"]:
                    raise ValueError(f"{task_id}: sample_output mismatch")
            tasks.append(item)

    manifest = json.loads((CONTENT / "exams.json").read_text(encoding="utf-8"))
    exam = next(item for item in manifest["exams"] if item["id"] == "kaggle")
    sections = [section["id"] for section in exam["sections"]]
    counts = {section: 0 for section in sections}
    for task in tasks:
        if task["block"] not in counts:
            raise ValueError(f"{task['id']}: unknown block {task['block']}")
        counts[task["block"]] += 1
    for section, count in counts.items():
        print(f"{section:22} {count}")

    OUT.write_text(
        json.dumps(tasks, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {OUT} ({len(tasks)} tasks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
