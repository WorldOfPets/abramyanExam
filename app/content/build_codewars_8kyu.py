"""Build the second batch of CodeWars 8 kyu tasks.

Every task is a real CodeWars 8 kyu kata adaptation: the student writes a
function that returns a value, and hidden tests call that function with
different arguments. Tests and reference solutions live in this module so the
pack can be validated without touching any other file.

Usage:
    from app.content.build_codewars_8kyu import build_tasks

    tasks, solvers = build_tasks()
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

BLOCK = "cw-8kyu"
BLOCK_TITLE = "8 kyu"
COURSE = "CodeWars"
LESSON = "8 kyu"
FIRST_NUMBER = 4
LAST_NUMBER = 15


def canonical(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def raw_args(args: list[Any]) -> str:
    return json.dumps(args, ensure_ascii=False, separators=(",", ":"))


def public(value: Any) -> str:
    if isinstance(value, bool):
        return "True" if value else "False"
    return str(value)


def make_statement(
    title: str,
    intro: str,
    action: str,
    example: str,
    checks: list[str],
) -> str:
    bullets = "\n".join(f"- {item}" for item in checks)
    return (
        f"По мотивам ката CodeWars 8 kyu «{title}».\n\n"
        f"{intro}\n\n"
        "## Что нужно сделать\n\n"
        f"{action}\n\n"
        "## Пример\n\n"
        f"{example}\n\n"
        "## Что проверяется\n\n"
        f"{bullets}"
    )


# ---------------------------------------------------------------------------
# Reference solutions
# ---------------------------------------------------------------------------


def opposite(number: int) -> int:
    return -number


def bool_to_word(flag: Any) -> str:
    return "Yes" if flag else "No"


def make_negative(number: int) -> int:
    return -abs(number)


def reverse_string(text: str) -> str:
    return text[::-1]


def repeat_str(repeat: int, string: str) -> str:
    return string * repeat


def remove_char(text: str) -> str:
    return text[1:-1]


def square_sum(numbers: list[int]) -> int:
    return sum(number * number for number in numbers)


def count_positives_sum_negatives(numbers: list[int]) -> list[int]:
    if not numbers:
        return []
    positives = sum(1 for number in numbers if number > 0)
    negatives = sum(number for number in numbers if number < 0)
    return [positives, negatives]


def number_to_string(number: int) -> str:
    return str(number)


def find_smallest_int(numbers: list[int]) -> int:
    return min(numbers)


def abbrev_name(name: str) -> str:
    return ".".join(word[0].upper() for word in name.split(" "))


def century(year: int) -> int:
    return (year + 99) // 100


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------

SPECS: list[dict[str, Any]] = [
    {
        "title": "Противоположное число",
        "statement": make_statement(
            "Противоположное число",
            "Дано целое число `number`. Верните число, противоположное данному: "
            "положительное становится отрицательным, отрицательное — "
            "положительным, а ноль остаётся нулём.",
            "Реализуйте функцию `opposite(number)`, которая возвращает "
            "противоположное число.",
            "`opposite(1)` → `-1`",
            [
                "функция возвращает число, а не печатает его;",
                "ноль остаётся нулём;",
                "корректно обрабатываются положительные и отрицательные числа.",
            ],
        ),
        "input_format": "`number` — целое число.",
        "output_format": "Целое число — противоположное `number`.",
        "entry_point": "opposite",
        "starter_code": (
            "def opposite(number):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "opposite(1)",
        "cases": [
            ([1], -1),
            ([-1], 1),
            ([0], 0),
            ([14], -14),
            ([-34], 34),
            ([99], -99),
        ],
        "solver": opposite,
        "source_url": "https://www.codewars.com/kata/56dec885c54a926dcd00118a",
    },
    {
        "title": "Логическое значение в строку",
        "statement": make_statement(
            "Логическое значение в строку",
            "Дано значение `flag`. Верните строку `Yes`, если значение истинно, "
            "и строку `No`, если оно ложно. В Python ложными считаются `False`, "
            "`0`, пустая строка и `None`, остальные значения истинны.",
            "Реализуйте функцию `bool_to_word(flag)`, которая возвращает `Yes` "
            "или `No`.",
            "`bool_to_word(True)` → `Yes`",
            [
                "функция возвращает строку, а не печатает её;",
                "истинные значения дают `Yes`;",
                "ложные значения дают `No`.",
            ],
        ),
        "input_format": (
            "`flag` — значение, проверяемое на истинность "
            "(логическое, число или строка)."
        ),
        "output_format": "Строка `Yes` или `No`.",
        "entry_point": "bool_to_word",
        "starter_code": (
            "def bool_to_word(flag):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "bool_to_word(True)",
        "cases": [
            ([True], "Yes"),
            ([False], "No"),
            ([1], "Yes"),
            ([0], "No"),
            (["ok"], "Yes"),
            ([""], "No"),
        ],
        "solver": bool_to_word,
        "source_url": "https://www.codewars.com/kata/53369039d7ab3ac506000467",
    },
    {
        "title": "Сделать отрицательным",
        "statement": make_statement(
            "Сделать отрицательным",
            "Дано целое число `number`. Верните отрицательное число: если "
            "`number` положительное, поменяйте знак; если отрицательное — "
            "верните его без изменений; ноль остаётся нулём.",
            "Реализуйте функцию `make_negative(number)`, которая возвращает "
            "отрицательное число или ноль.",
            "`make_negative(1)` → `-1`",
            [
                "функция возвращает значение, а не печатает его;",
                "положительные числа становятся отрицательными;",
                "отрицательные числа и ноль не меняются.",
            ],
        ),
        "input_format": "`number` — целое число.",
        "output_format": "Целое число, не больше нуля.",
        "entry_point": "make_negative",
        "starter_code": (
            "def make_negative(number):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "make_negative(1)",
        "cases": [
            ([1], -1),
            ([-1], -1),
            ([0], 0),
            ([42], -42),
            ([-42], -42),
            ([7], -7),
        ],
        "solver": make_negative,
        "source_url": "https://www.codewars.com/kata/55685cd7ad70877c23000102",
    },
    {
        "title": "Перевёрнутая строка",
        "statement": make_statement(
            "Перевёрнутая строка",
            "Дана строка `text`. Верните новую строку, в которой символы "
            "расположены в обратном порядке. Исходная строка может быть пустой.",
            "Реализуйте функцию `reverse_string(text)`, которая возвращает "
            "перевёрнутую строку.",
            '`reverse_string("world")` → `dlrow`',
            [
                "функция возвращает строку, а не печатает её;",
                "порядок символов меняется на обратный;",
                "пустая строка остаётся пустой.",
            ],
        ),
        "input_format": "`text` — строка; может быть пустой.",
        "output_format": "Строка с символами в обратном порядке.",
        "entry_point": "reverse_string",
        "starter_code": (
            "def reverse_string(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'reverse_string("world")',
        "cases": [
            (["world"], "dlrow"),
            (["hello"], "olleh"),
            ([""], ""),
            (["a"], "a"),
            (["CodeWars"], "sraWedoC"),
            (["12345"], "54321"),
        ],
        "solver": reverse_string,
        "source_url": "https://www.codewars.com/kata/5168bb5dfe9a00b126000018",
    },
    {
        "title": "Повторить строку",
        "statement": make_statement(
            "Повторить строку",
            "Даны целое число `repeat` и строка `string`. Верните строку "
            "`string`, повторённую `repeat` раз. При `repeat = 0` результатом "
            "должна быть пустая строка.",
            "Реализуйте функцию `repeat_str(repeat, string)`, которая "
            "возвращает повторённую строку.",
            '`repeat_str(3, "abc")` → `abcabcabc`',
            [
                "функция возвращает строку, а не печатает её;",
                "количество повторов равно `repeat`;",
                "при `repeat = 0` возвращается пустая строка.",
            ],
        ),
        "input_format": (
            "`repeat` — неотрицательное целое число; `string` — строка."
        ),
        "output_format": "Строка, состоящая из `repeat` копий `string`.",
        "entry_point": "repeat_str",
        "starter_code": (
            "def repeat_str(repeat, string):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'repeat_str(3, "abc")',
        "cases": [
            ([3, "abc"], "abcabcabc"),
            ([5, "#"], "#####"),
            ([2, "ha "], "ha ha "),
            ([0, "x"], ""),
            ([1, "hello"], "hello"),
            ([4, "ab"], "abababab"),
        ],
        "solver": repeat_str,
        "source_url": "https://www.codewars.com/kata/57a0e5c372292dd76d000d7e",
    },
    {
        "title": "Убрать первый и последний символ",
        "statement": make_statement(
            "Убрать первый и последний символ",
            "Дана строка `text`. Верните новую строку без первого и последнего "
            "символа. Если после удаления символов не остаётся, верните пустую "
            "строку.",
            "Реализуйте функцию `remove_char(text)`, которая удаляет первый и "
            "последний символы.",
            '`remove_char("eloquent")` → `loquen`',
            [
                "функция возвращает строку, а не печатает её;",
                "удаляются ровно первый и последний символы;",
                ("для строки из одного или двух символов возвращается пустая "
                "строка."),
            ],
        ),
        "input_format": "`text` — непустая строка.",
        "output_format": (
            "Строка без первого и последнего символа; возможно пустая."
        ),
        "entry_point": "remove_char",
        "starter_code": (
            "def remove_char(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'remove_char("eloquent")',
        "cases": [
            (["eloquent"], "loquen"),
            (["country"], "ountr"),
            (["person"], "erso"),
            (["place"], "lac"),
            (["ok"], ""),
            (["x"], ""),
        ],
        "solver": remove_char,
        "source_url": "https://www.codewars.com/kata/56bc28ad5bdaeb48760009b0",
    },
    {
        "title": "Сумма квадратов",
        "statement": make_statement(
            "Сумма квадратов",
            "Дан список целых чисел `numbers`. Верните сумму квадратов всех "
            "элементов списка. Для пустого списка верните 0.",
            "Реализуйте функцию `square_sum(numbers)`, которая возвращает сумму "
            "квадратов.",
            "`square_sum([1, 2])` → `5`",
            [
                "функция возвращает число, а не печатает его;",
                "каждый элемент возводится в квадрат;",
                "пустой список даёт 0.",
            ],
        ),
        "input_format": "`numbers` — список целых чисел; может быть пустым.",
        "output_format": "Целое число — сумма квадратов элементов.",
        "entry_point": "square_sum",
        "starter_code": (
            "def square_sum(numbers):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "square_sum([1, 2])",
        "cases": [
            ([[1, 2]], 5),
            ([[]], 0),
            ([[0]], 0),
            ([[-1, -2]], 5),
            ([[1, 2, 3, 4, 5]], 55),
            ([[-3, 4]], 25),
        ],
        "solver": square_sum,
        "source_url": "https://www.codewars.com/kata/515e271a311df0350d00000f",
    },
    {
        "title": "Положительные и отрицательные",
        "statement": make_statement(
            "Положительные и отрицательные",
            "Дан список целых чисел `numbers`. Верните список из двух чисел: "
            "количество положительных элементов (строго больше нуля) и сумму "
            "отрицательных элементов (строго меньше нуля). Нули не учитываются. "
            "Если список пуст, верните пустой список.",
            "Реализуйте функцию `count_positives_sum_negatives(numbers)`, "
            "которая возвращает `[количество, сумма]` или `[]` для пустого "
            "списка.",
            "`count_positives_sum_negatives([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, "
            "-11, -12, -13, -14, -15])` → `[10, -65]`",
            [
                "функция возвращает список, а не печатает его;",
                ("положительные считаются, отрицательные суммируются, нули "
                "игнорируются;"),
                "для пустого списка возвращается `[]`.",
            ],
        ),
        "input_format": "`numbers` — список целых чисел; может быть пустым.",
        "output_format": (
            "Список `[количество_положительных, сумма_отрицательных]` или `[]`."
        ),
        "entry_point": "count_positives_sum_negatives",
        "starter_code": (
            "def count_positives_sum_negatives(numbers):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": (
            "count_positives_sum_negatives([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, "
            "-11, -12, -13, -14, -15])"
        ),
        "cases": [
            (
                [[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, -11, -12, -13, -14, -15]],
                [10, -65],
            ),
            (
                [[0, 2, 3, 0, 5, 6, 7, 8, 9, 10, -11, -12, -13, -14]],
                [8, -50],
            ),
            ([[]], []),
            ([[0, 0, 0]], [0, 0]),
            ([[1]], [1, 0]),
            ([[-1]], [0, -1]),
        ],
        "solver": count_positives_sum_negatives,
        "source_url": "https://www.codewars.com/kata/576bb71bbbcf0951d5000044",
    },
    {
        "title": "Число в строку",
        "statement": make_statement(
            "Число в строку",
            "Дано целое число `number`. Верните его строковое представление. "
            "Для отрицательного числа сохраните знак минус.",
            "Реализуйте функцию `number_to_string(number)`, которая возвращает "
            "строку с записью числа.",
            "`number_to_string(123)` → `123`",
            [
                "функция возвращает строку, а не печатает число;",
                "положительные числа и ноль преобразуются без лишних символов;",
                "у отрицательных чисел сохраняется знак минус.",
            ],
        ),
        "input_format": "`number` — целое число.",
        "output_format": "Строка — десятичная запись числа.",
        "entry_point": "number_to_string",
        "starter_code": (
            "def number_to_string(number):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "number_to_string(123)",
        "cases": [
            ([123], "123"),
            ([0], "0"),
            ([-123], "-123"),
            ([999], "999"),
            ([-1], "-1"),
            ([42], "42"),
        ],
        "solver": number_to_string,
        "source_url": "https://www.codewars.com/kata/5265326f5fda8eb1160004c8",
    },
    {
        "title": "Наименьшее число в списке",
        "statement": make_statement(
            "Наименьшее число в списке",
            "Дан непустой список целых чисел `numbers`. Верните наименьшее "
            "число в списке.",
            "Реализуйте функцию `find_smallest_int(numbers)`, которая "
            "возвращает минимальный элемент.",
            "`find_smallest_int([34, 15, 88, 2])` → `2`",
            [
                "функция возвращает число, а не печатает его;",
                "учитываются отрицательные числа;",
                "список всегда непустой.",
            ],
        ),
        "input_format": "`numbers` — непустой список целых чисел.",
        "output_format": "Целое число — минимальный элемент списка.",
        "entry_point": "find_smallest_int",
        "starter_code": (
            "def find_smallest_int(numbers):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "find_smallest_int([34, 15, 88, 2])",
        "cases": [
            ([[34, 15, 88, 2]], 2),
            ([[34, -345, -1, 100]], -345),
            ([[-1]], -1),
            ([[0, 5]], 0),
            ([[7, 7, 7]], 7),
            ([[-5, -3, -9]], -9),
        ],
        "solver": find_smallest_int,
        "source_url": "https://www.codewars.com/kata/55a2d7ebe362935a210000b2",
    },
    {
        "title": "Аббревиатура имени",
        "statement": make_statement(
            "Аббревиатура имени",
            "Дано имя и фамилия, разделённые одним пробелом. Верните "
            "аббревиатуру: первые буквы имени и фамилии, переведённые в "
            "верхний регистр и разделённые точкой.",
            "Реализуйте функцию `abbrev_name(name)`, которая возвращает "
            "аббревиатуру вида `И.Ф`.",
            '`abbrev_name("Sam Harris")` → `S.H`',
            [
                "функция возвращает строку, а не печатает её;",
                "обе буквы переводятся в верхний регистр;",
                "между буквами ставится ровно одна точка.",
            ],
        ),
        "input_format": (
            "`name` — строка из двух слов, разделённых одним пробелом."
        ),
        "output_format": (
            "Строка из двух заглавных букв с точкой между ними."
        ),
        "entry_point": "abbrev_name",
        "starter_code": (
            "def abbrev_name(name):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'abbrev_name("Sam Harris")',
        "cases": [
            (["Sam Harris"], "S.H"),
            (["Patrick Feenan"], "P.F"),
            (["Evan Cole"], "E.C"),
            (["P Favuzzi"], "P.F"),
            (["David Mendieta"], "D.M"),
            (["John Smith"], "J.S"),
        ],
        "solver": abbrev_name,
        "source_url": "https://www.codewars.com/kata/57eadb7ecd143f4c9c0000a3",
    },
    {
        "title": "Век из года",
        "statement": make_statement(
            "Век из года",
            "Дан год `year` — целое положительное число. Верните номер века: "
            "годы с 1 по 100 относятся к первому веку, с 101 по 200 — ко "
            "второму и так далее.",
            "Реализуйте функцию `century(year)`, которая возвращает номер века.",
            "`century(1705)` → `18`",
            [
                "функция возвращает число, а не печатает его;",
                "последний год века (например, 1900) относится к этому же веку;",
                "годы 1–100 дают первый век.",
            ],
        ),
        "input_format": "`year` — целое положительное число.",
        "output_format": "Целое число — номер века.",
        "entry_point": "century",
        "starter_code": (
            "def century(year):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "century(1705)",
        "cases": [
            ([1705], 18),
            ([1900], 19),
            ([1601], 17),
            ([2000], 20),
            ([89], 1),
            ([1], 1),
        ],
        "solver": century,
        "source_url": "https://www.codewars.com/kata/5a3fe3dde1ce0e8ed6000097",
    },
]


def build_tasks() -> tuple[list[dict[str, Any]], dict[str, Callable[[str], str]]]:
    if len(SPECS) != LAST_NUMBER - FIRST_NUMBER + 1:
        raise ValueError(
            f"expected {LAST_NUMBER - FIRST_NUMBER + 1} specs, got {len(SPECS)}"
        )

    tasks: list[dict[str, Any]] = []
    solvers: dict[str, Callable[[str], str]] = {}

    for number, spec in enumerate(SPECS, start=FIRST_NUMBER):
        tests = []
        for args, expected in spec["cases"]:
            actual = spec["solver"](*args)
            if actual != expected:
                raise ValueError(
                    f"{spec['entry_point']}: expected {expected!r}, got {actual!r}"
                )
            tests.append(
                {"input": raw_args(args), "output": canonical(expected)}
            )

        if len(tests) != 6:
            raise ValueError(
                f"{spec['entry_point']}: expected 6 tests, got {len(tests)}"
            )
        if len({test["input"] for test in tests}) != 6:
            raise ValueError(f"{spec['entry_point']}: duplicate test arguments")

        task_id = f"{BLOCK}-{number:02d}"
        task = {
            "id": task_id,
            "block": BLOCK,
            "block_title": BLOCK_TITLE,
            "number": number,
            "code": f"CW8-{number}",
            "title": spec["title"],
            "statement": spec["statement"],
            "input_format": spec["input_format"],
            "output_format": spec["output_format"],
            "sample_input": spec["sample_call"],
            "sample_output": public(spec["cases"][0][1]),
            "tests": tests,
            "mode": "function",
            "entry_point": spec["entry_point"],
            "starter_code": spec["starter_code"],
            "time_limit_seconds": 8,
            "budget_seconds": 30,
            "source_url": spec["source_url"],
            "course": COURSE,
            "lesson": LESSON,
        }
        tasks.append(task)
        solvers[task_id] = (
            lambda raw, solver=spec["solver"]: canonical(solver(*json.loads(raw)))
        )

    return tasks, solvers
