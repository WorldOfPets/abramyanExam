"""Import real Kaggle Learn exercise questions into the exam format.

The source is a checkout of https://github.com/Kaggle/learntools (Apache-2.0).
Only the exercise notebooks are read; the vendored learntools checkers run the
hidden `q.check()` logic in the notebook runner.

Usage:
    git clone --depth 1 https://github.com/Kaggle/learntools.git /tmp/learntools
    uv run python scripts/import_kaggle_learn.py --learntools /tmp/learntools
"""

from __future__ import annotations

import argparse
import importlib
import json
import re
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "app" / "content" / "kaggle_learn"
OUT = ROOT / "app" / "content" / "tasks_kaggle_learn_exact.json"
TRANSLATIONS = ROOT / "app" / "content" / "kaggle_learn_translations.json"

COURSES = [
    {
        "track": "python",
        "block": "kl-python",
        "title": "Python",
        "short": "PY",
        "url": "https://www.kaggle.com/learn/python",
    },
    {
        "track": "intro_to_programming",
        "block": "kl-intro",
        "title": "Intro to Programming",
        "short": "INTRO",
        "url": "https://www.kaggle.com/learn/intro-to-programming",
    },
]

HEADING = re.compile(
    r"^\s*#\s*(?:[^\w\s]+\s*)*(?:Question\s*)?(\d+[a-z]?)[.:]?\s*(?:<[^>]+>.*)?$",
    re.IGNORECASE | re.MULTILINE,
)
CHECK = re.compile(r"\b(q\d+)\.check\(\)")
SKIP_QS = {
    # Setup/free-completion tasks: the checker passes without any work.
    ("intro_to_programming", "ex1", "q0"),
    ("intro_to_programming", "ex1", "q1"),
    ("intro_to_programming", "ex1", "q2"),
    ("intro_to_programming", "ex1", "q3"),
    ("intro_to_programming", "ex3", "q1"),
    ("intro_to_programming", "ex3", "q2"),
    ("intro_to_programming", "ex3", "q4"),
    ("intro_to_programming", "ex4", "q5"),
    ("python", "ex_1", "q0"),
    ("python", "ex_1", "q3a"),
    ("python", "ex_1", "q3b"),
    # The plotting lesson pulls matplotlib/Tk into the runner for one task.
    ("python", "ex_7", "q3"),
}


def cell_source(cell: dict) -> str:
    return "".join(cell.get("source", []))


def render_statement(markdown_text: str) -> str:
    """Render trusted exercise markdown for the offline kiosk."""
    html = markdown.markdown(
        markdown_text,
        extensions=["fenced_code", "tables", "sane_lists"],
    )
    html = re.sub(
        r"<(script|iframe)\b.*?</\1>",
        "",
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    return re.sub(
        r"<a\b[^>]*>(.*?)</a>",
        r"\1",
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )


def find_heading(cells: list[dict], index: int) -> int | None:
    for position in range(index - 1, -1, -1):
        if cells[position].get("cell_type") != "markdown":
            continue
        for line in cell_source(cells[position]).splitlines():
            if HEADING.match(line):
                return position
    return None


def setup_code(cells: list[dict], index: int) -> str:
    blocks: list[str] = []
    for cell in cells[:index]:
        if cell.get("cell_type") != "code":
            continue
        source = cell_source(cell)
        if "#%%RM_IF(PROD)%%" in source or "#_COMMENT_IF(PROD)_" in source:
            continue
        if re.search(r"\bq\d+.*\.(?:check|hint|solution|assert_check)", source):
            continue
        if "____" in source and re.search(r"\bq\d+\.check\(", source):
            continue
        blocks.append(source.strip())
    return "\n\n".join(block for block in blocks if block)


def module_name(cells: list[dict]) -> str | None:
    for cell in cells:
        if cell.get("cell_type") != "code":
            continue
        match = re.search(
            r"from\s+(learntools\.[\w.]+)\s+import\s+\*",
            cell_source(cell),
        )
        if match:
            return match.group(1)
    return None


def import_notebook(path: Path, course: dict) -> list[dict]:
    notebook = json.loads(path.read_text(encoding="utf-8"))
    cells = notebook.get("cells", [])
    module = module_name(cells)
    if not module:
        return []
    try:
        checker_module = importlib.import_module(module)
    except Exception as exc:  # noqa: BLE001
        print(f"  skip {path.name}: cannot import {module}: {exc}", file=sys.stderr)
        return []
    results: list[dict] = []
    for index, cell in enumerate(cells):
        if cell.get("cell_type") != "code":
            continue
        match = CHECK.search(cell_source(cell))
        if not match:
            continue
        qname = match.group(1)
        if "." in qname:
            continue
        if (path.stem, qname) in {(item[1], item[2]) for item in SKIP_QS}:
            continue
        heading_index = find_heading(cells, index)
        if heading_index is None:
            continue
        heading_text = cell_source(cells[heading_index])
        heading_match = HEADING.search(heading_text)
        number = heading_match.group(1) if heading_match else qname.lstrip("q")
        question_md = "\n\n".join(
            cell_source(item)
            for item in cells[heading_index:index]
            if item.get("cell_type") == "markdown"
        ).strip()
        if len(question_md) < 30:
            continue
        # The offline kiosk has no network access: external images would render
        # as broken placeholders, so drop them from the statement.
        question_md = re.sub(r"<img\b[^>]*>", "", question_md)
        question = getattr(checker_module, qname, None)
        if question is None:
            continue
        problem = getattr(question, "problem", None)
        problem_type = type(problem).__name__ if problem is not None else ""
        if problem_type in {"ThoughtExperiment", "MultipartProblem"}:
            continue
        starter = cell_source(cell).strip()
        if not starter:
            continue
        statement_html = render_statement(question_md)
        lesson_number = re.search(r"(\d+)", path.stem)
        lesson = int(lesson_number.group(1)) if lesson_number else 0
        code = f"KL-{course['short']}-{lesson}.{number}"
        results.append(
            {
                "id": f"{course['block']}-{path.stem}-{qname}",
                "block": course["block"],
                "block_title": course["title"],
                "number": int(re.match(r"\d+", number).group(0)),
                "code": code,
                "title": f"{course['title']} · Q{number}",
                "statement": question_md,
                "statement_html": statement_html,
                "input_format": "Заполните код в редакторе; проверка автоматическая.",
                "output_format": "Скрытая проверка q.check().",
                "sample_input": "",
                "sample_output": "",
                "tests": [],
                "mode": "notebook",
                "setup_code": setup_code(cells, index),
                "starter_code": starter,
                "check_code": f"{qname}.check()",
                "question_var": qname,
                "time_limit_seconds": 25,
                "budget_seconds": 30,
                "source_url": course["url"],
                "course": course["title"],
                "lesson": path.stem,
            }
        )
    return results


def apply_translations(tasks: list[dict]) -> None:
    """Replace visible text with the checked-in Russian translations."""
    if not TRANSLATIONS.exists():
        return
    translations: dict[str, dict[str, str]] = json.loads(
        TRANSLATIONS.read_text(encoding="utf-8")
    )
    known = {task["id"] for task in tasks}
    unknown = sorted(set(translations) - known)
    if unknown:
        print(f"warning: translations for unknown tasks: {unknown}", file=sys.stderr)
    for task in tasks:
        translation = translations.get(task["id"])
        if not translation:
            continue
        task["title"] = translation["title"]
        task["statement"] = translation["statement"]
        task["statement_html"] = render_statement(translation["statement"])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--learntools",
        type=Path,
        default=Path.home() / "learntools",
        help="path to a Kaggle/learntools checkout",
    )
    args = parser.parse_args()
    source = args.learntools.resolve()
    if not (source / "notebooks").is_dir():
        print(f"not a learntools checkout: {source}", file=sys.stderr)
        return 1

    # Import the checker modules from the vendored package, not the checkout.
    sys.path.insert(0, str(VENDOR))
    all_tasks: list[dict] = []
    for course in COURSES:
        raw = source / "notebooks" / course["track"] / "raw"
        tasks = []
        for path in sorted(raw.glob("ex*.ipynb")):
            tasks.extend(import_notebook(path, course))
        print(f"{course['block']}: {len(tasks)} tasks")
        all_tasks.extend(tasks)

    apply_translations(all_tasks)
    OUT.write_text(
        json.dumps(all_tasks, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {OUT} ({len(all_tasks)} tasks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
