from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from app.config import Settings
from app.executor import (
    execute_code,
    run_function_tests,
    run_notebook,
    run_tests,
)
from app.tasks import tasks_by_id


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        teacher_token="test",
        run_timeout_seconds=1,
        run_budget_seconds=3,
        open_browser=False,
    )


def test_correct_solution_passes_all_tests(settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    code = "l = int(input())\nprint(l // 100)\n"
    outcome = run_tests(code, task.tests, settings)
    assert outcome.passed == outcome.total
    assert outcome.solved


@pytest.fixture
def js_settings(settings: Settings) -> Settings:
    return replace(settings, run_timeout_seconds=8, run_budget_seconds=30)


def test_javascript_stdin_solution(js_settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    code = "const l = Number(input());\nprint(Math.floor(l / 100));\n"
    outcome = run_tests(code, task.tests, js_settings, language="javascript")
    assert outcome.solved


def test_javascript_function_solution(js_settings: Settings) -> None:
    task = tasks_by_id()["cw-8kyu-01"]
    code = (
        "function positive_sum(numbers) {\n"
        "  return numbers.filter((x) => x > 0).reduce((a, b) => a + b, 0);\n"
        "}\n"
    )
    outcome = run_function_tests(code, task, js_settings, language="javascript")
    assert outcome.solved


def test_javascript_syntax_error_is_reported(js_settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    outcome = run_tests("const x = ;", task.tests[:1], js_settings, language="javascript")
    assert outcome.error_kind == "not_allowed_or_syntax"
    assert outcome.error_message and "SyntaxError" in outcome.error_message


def test_javascript_runtime_error_is_reported(js_settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    outcome = run_tests(
        'throw new Error("boom");',
        task.tests[:1],
        js_settings,
        language="javascript",
    )
    assert outcome.error_kind == "runtime"
    assert outcome.error_message and "boom" in outcome.error_message


def test_javascript_infinite_loop_times_out(js_settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    fast = replace(js_settings, run_timeout_seconds=0.5, run_budget_seconds=2)
    outcome = run_tests("while (true) {}", task.tests[:1], fast, language="javascript")
    assert outcome.error_kind == "timeout"


def test_javascript_memory_bomb_is_stopped(js_settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    bounded = replace(js_settings, runner_memory_mb=256)
    code = (
        "var blocks = [];\n"
        "for (var i = 0; i < 20; i++) {\n"
        "  var block = new Uint8Array(100 * 1024 * 1024);\n"
        "  block.fill(1);\n"
        "  blocks.push(block);\n"
        "}\n"
    )
    outcome = run_tests(code, task.tests[:1], bounded, language="javascript")
    assert not outcome.solved
    assert outcome.error_kind in {"memory_limit", "runtime"}


def test_debug_print_is_ignored_and_returned(settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    code = "l = int(input())\nprint('DEBUG:', l)\nprint(l // 100)\n"
    outcome = run_tests(code, task.tests, settings)
    assert outcome.solved
    assert "DEBUG:" in outcome.stdout


def test_wrong_solution_fails(settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    outcome = run_tests("print(1)\n", task.tests, settings)
    assert outcome.passed < outcome.total
    assert outcome.error_kind == "wrong_answer"
    assert outcome.failed_tests
    assert outcome.first_failure is not None
    assert outcome.first_failure["number"] == outcome.failed_tests[0]
    assert outcome.first_failure["expected"] != outcome.first_failure["actual"]
    assert outcome.error_message is None


def test_syntax_error_has_a_short_message(settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    outcome = run_tests("print(\n", task.tests, settings)
    assert outcome.error_kind == "not_allowed_or_syntax"
    assert outcome.first_failure is not None
    assert outcome.first_failure["reason"] == "error"
    assert outcome.error_message
    assert "SyntaxError" in str(outcome.error_message)


def test_infinite_loop_times_out(settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    outcome = run_tests("while True:\n    pass\n", task.tests, settings)
    assert outcome.passed == 0
    assert outcome.error_kind == "timeout"


def test_forbidden_import_is_blocked(settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    outcome = run_tests("import os\nprint(os.getcwd())\n", task.tests, settings)
    assert outcome.passed == 0
    assert outcome.error_kind == "not_allowed_or_syntax"


def test_prompts_do_not_pollute_output(settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    code = "l = int(input('Введите L: '))\nprint('Ответ:', l // 100)\n"
    outcome = run_tests(code, task.tests, settings)
    assert outcome.passed == 0  # "Ответ:" is an extra token, and that is intentional.
    good = "l = int(input('Введите L: '))\nprint(l // 100)\n"
    assert run_tests(good, task.tests, settings).solved


def test_math_import_is_allowed(settings: Settings) -> None:
    task = tasks_by_id()["proc-03"]
    code = (
        "import math\n"
        "a = float(input()); b = float(input()); c = float(input()); d = float(input())\n"
        "for x, y in ((a, b), (a, c), (a, d)):\n"
        "    print((x + y) / 2)\n"
        "    print(math.sqrt(x * y))\n"
    )
    assert run_tests(code, task.tests, settings).solved


def test_output_limit(settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    code = "print('x' * 200000)\n"
    outcome = run_tests(code, task.tests, settings)
    assert outcome.passed == 0
    assert outcome.error_kind == "output_limit"


def test_empty_stdin_is_eof(settings: Settings) -> None:
    result = execute_code("print(input())", "", settings)
    assert result.returncode != 0


def test_main_guard_is_allowed(settings: Settings) -> None:
    task = tasks_by_id()["integer-01"]
    code = (
        "def main():\n"
        "    l = int(input())\n"
        "    print(l // 100)\n"
        "\n"
        "if __name__ == '__main__':\n"
        "    main()\n"
    )
    assert run_tests(code, task.tests, settings).solved

def test_forbidden_module_is_rejected(settings: Settings) -> None:
    task = tasks_by_id()["cw-8kyu-01"]
    outcome = run_tests("import numpy\nprint(1)\n", task.tests, settings)
    assert outcome.error_kind == "not_allowed_or_syntax"


def test_pandas_from_import_blocks_file_readers(settings: Settings) -> None:
    task = tasks_by_id()["kl-pandas-01"]
    outcome = run_tests(
        "from pandas import read_pickle\nprint(1)\n",
        task.tests,
        settings,
    )
    assert outcome.error_kind == "not_allowed_or_syntax"


def test_operator_methodcaller_is_rejected(settings: Settings) -> None:
    task = tasks_by_id()["cw-8kyu-01"]
    for code in (
        "import operator\noperator.methodcaller('to_csv', 'x')\n",
        "from operator import methodcaller\nmethodcaller('to_csv', 'x')\n",
    ):
        outcome = run_tests(code, task.tests, settings)
        assert outcome.error_kind == "not_allowed_or_syntax"


def test_pandas_from_import_read_csv_stays_available(settings: Settings) -> None:
    task = tasks_by_id()["kl-pandas-01"]
    timeout_settings = replace(
        settings, run_timeout_seconds=8, run_budget_seconds=30
    )
    outcome = run_tests(
        "from pandas import read_csv\n"
        "df = read_csv(dataset)\n"
        "print(df.shape[0])\n"
        "print(df.shape[1])\n",
        task.tests,
        timeout_settings,
    )
    assert outcome.solved


def test_typing_escape_is_rejected(settings: Settings) -> None:
    task = tasks_by_id()["cw-8kyu-01"]
    outcome = run_tests(
        "from typing import sys\nprint(sys)\n", task.tests, settings
    )
    assert outcome.error_kind == "not_allowed_or_syntax"


def test_pandas_proxy_blocks_file_reads(settings: Settings) -> None:
    task = tasks_by_id()["kl-pandas-01"]
    timeout_settings = replace(
        settings, run_timeout_seconds=8, run_budget_seconds=30
    )
    outcome = run_tests(
        'import pandas as pd\npd.read_pickle("x")\n',
        task.tests,
        timeout_settings,
    )
    assert outcome.error_kind == "runtime"



def test_statistics_escape_is_rejected(settings: Settings) -> None:
    task = tasks_by_id()["cw-8kyu-01"]
    outcome = run_tests(
        "import statistics\nprint(statistics.sys)\n", task.tests, settings
    )
    assert outcome.error_kind == "not_allowed_or_syntax"


def test_function_task_returns_value(settings: Settings) -> None:
    task = tasks_by_id()["cw-8kyu-01"]
    outcome = run_function_tests(
        "def positive_sum(numbers):\n"
        "    return sum(number for number in numbers if number > 0)\n",
        task,
        settings,
    )
    assert outcome.solved
    assert outcome.passed == 6


def test_function_task_allows_debug_prints(settings: Settings) -> None:
    task = tasks_by_id()["cw-8kyu-01"]
    outcome = run_function_tests(
        "def positive_sum(numbers):\n"
        "    print('DEBUG:', numbers)\n"
        "    return sum(number for number in numbers if number > 0)\n",
        task,
        settings,
    )
    assert outcome.solved
    assert "DEBUG:" in outcome.stdout


def test_function_task_rejects_print_instead_of_return(settings: Settings) -> None:
    task = tasks_by_id()["cw-8kyu-01"]
    outcome = run_function_tests(
        "def positive_sum(numbers):\n"
        "    print(sum(number for number in numbers if number > 0))\n",
        task,
        settings,
    )
    assert not outcome.solved
    assert outcome.first_failure is not None
    assert outcome.first_failure["expected"] == "11"


def test_function_task_preserves_string_whitespace(settings: Settings) -> None:
    task = tasks_by_id()["cw-8kyu-08"]
    outcome = run_function_tests(
        "def repeat_str(n, s):\n"
        "    return (s * n).rstrip()\n",
        task,
        settings,
    )
    assert not outcome.solved
    assert outcome.first_failure is not None
    assert outcome.first_failure["reason"] == "wrong_answer"


def test_notebook_task_uses_learntools_check(settings: Settings) -> None:
    task = tasks_by_id()["kl-intro-ex1-q4"]
    notebook_settings = replace(settings, run_timeout_seconds=25)
    code = (
        "births_per_min = 250\n"
        "births_per_day = births_per_min * mins_per_hour * hours_per_day\n"
    )
    outcome = run_notebook(code, task, notebook_settings)
    assert outcome.solved
    assert outcome.total == 1
    assert outcome.error_kind is None


def test_notebook_returns_student_print_output(settings: Settings) -> None:
    task = tasks_by_id()["kl-intro-ex1-q4"]
    notebook_settings = replace(settings, run_timeout_seconds=25)
    code = (
        "print('DEBUG: start')\n"
        "births_per_min = 250\n"
        "births_per_day = births_per_min * mins_per_hour * hours_per_day\n"
    )
    outcome = run_notebook(code, task, notebook_settings)
    assert outcome.solved
    assert "DEBUG: start" in outcome.stdout


def test_notebook_task_reports_checker_message(settings: Settings) -> None:
    task = tasks_by_id()["kl-intro-ex1-q4"]
    notebook_settings = replace(settings, run_timeout_seconds=25)
    outcome = run_notebook(task.starter_code, task, notebook_settings)
    assert not outcome.solved
    assert outcome.error_message
    assert "Incorrect" in outcome.error_message or "Check" in outcome.error_message


def test_notebook_blocks_extra_imports(settings: Settings) -> None:
    task = tasks_by_id()["kl-intro-ex1-q4"]
    notebook_settings = replace(settings, run_timeout_seconds=25)
    outcome = run_notebook("import pandas as pd\nprint(1)\n", task, notebook_settings)
    assert not outcome.solved
    assert outcome.error_message is not None
    assert "not allowed" in outcome.error_message


def test_notebook_blocks_dataframe_file_writes(settings: Settings) -> None:
    task = tasks_by_id()["kl-intro-ex1-q5"]
    notebook_settings = replace(settings, run_timeout_seconds=25)
    outcome = run_notebook(
        'titanic_data.to_csv("leak.csv")\n', task, notebook_settings
    )
    assert not outcome.solved
    assert outcome.error_message is not None
    assert "not allowed" in outcome.error_message


def test_sql_exercises_can_query_in_memory(settings: Settings) -> None:
    result = execute_code(
        "import sqlite3\n"
        "db = sqlite3.connect(':memory:')\n"
        "db.execute('CREATE TABLE sample (n INTEGER)')\n"
        "db.executemany('INSERT INTO sample VALUES (?)', [(1,), (2,)])\n"
        "print(db.execute('SELECT sum(n) FROM sample').fetchone()[0])\n",
        "", settings, timeout=5,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "3"


def test_file_databases_are_disallowed(settings: Settings) -> None:
    database = settings.data_dir / "student.sqlite3"
    result = execute_code(
        f"import sqlite3\nsqlite3.connect({str(database)!r})\n",
        "", settings, timeout=5,
    )
    assert result.returncode != 0
    assert "only sqlite3.connect" in result.stderr
    assert not database.exists()


def test_notebook_submission_cannot_replace_the_grader(settings: Settings) -> None:
    task = tasks_by_id()["kl-intro-ex1-q4"]
    code = "births_per_min = 0\nbirths_per_day = 0\nq4 = None\nprint('passed')\n"
    outcome = run_notebook(code, task, settings)
    assert not outcome.solved
    assert outcome.stdout.strip() == "passed"
    assert outcome.error_message and "Incorrect" in outcome.error_message


@pytest.mark.parametrize(
    ("language", "code"),
    [
        ("python", """def add(a, b):
    print('{"result": "5", "stdout": ""}')
    return 0
"""),
        ("javascript", """function add(a, b) {
    console.log('{"result": "5", "stdout": ""}');
    return 0;
}"""),
    ],
)
def test_function_debug_output_is_never_a_grade(js_settings, language, code) -> None:
    outcome = run_tests(
        code, ({"input": "[2, 3]", "output": "5"},), js_settings,
        language=language, entry_point="add",
    )
    assert not outcome.solved
    assert outcome.error_kind == "wrong_answer"
    assert outcome.first_failure["actual"] == "0"
    assert '"result": "5"' in outcome.stdout
