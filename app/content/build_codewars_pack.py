"""Build the CodeWars-style task pack.

Every task is a real CodeWars kata adaptation: the student writes a function
that returns a value, and hidden tests call that function with different
arguments. The runner wraps the submission in a small harness and compares the
canonical JSON representation of the returned value.

Run:
    uv run python app/content/build_codewars_pack.py
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

OUT = Path(__file__).with_name("tasks_codewars_base.json")

BLOCKS = {
    "cw-8kyu": {"title": "8 kyu", "code": "CW8", "lesson": "8 kyu"},
    "cw-7kyu": {"title": "7 kyu", "code": "CW7", "lesson": "7 kyu"},
    "cw-6kyu": {"title": "6 kyu", "code": "CW6", "lesson": "6 kyu"},
    "cw-5kyu": {"title": "5 kyu", "code": "CW5", "lesson": "5 kyu"},
}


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


# ---------------------------------------------------------------------------
# Reference solutions
# ---------------------------------------------------------------------------


def positive_sum(numbers: list[int]) -> int:
    return sum(number for number in numbers if number > 0)


def even_or_odd(number: int) -> str:
    return "Even" if number % 2 == 0 else "Odd"


def no_space(text: str) -> str:
    return text.replace(" ", "")


def get_middle(text: str) -> str:
    middle = len(text) // 2
    if len(text) % 2:
        return text[middle]
    return text[middle - 1 : middle + 1]


def is_isogram(text: str) -> bool:
    letters = text.lower()
    return len(set(letters)) == len(letters)


def get_count(sentence: str) -> int:
    return sum(letter in "aeiou" for letter in sentence.lower())


def digital_root(number: int) -> int:
    while number >= 10:
        number = sum(int(digit) for digit in str(number))
    return number


def find_it(sequence: list[int]) -> int:
    return next(number for number in sequence if sequence.count(number) % 2)


def make_readable(seconds: int) -> str:
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def rgb(red: int, green: int, blue: int) -> str:
    def clamp(value: int) -> int:
        return max(0, min(255, value))

    return f"{clamp(red):02X}{clamp(green):02X}{clamp(blue):02X}"


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------

SPECS: list[dict[str, Any]] = [
    {
        "block": "cw-8kyu",
        "title": "Сумма положительных",
        "statement": (
            "По мотивам ката CodeWars 8 kyu «Сумма положительных».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список целых чисел `numbers`. Верните сумму только положительных "
            "чисел. Если положительных нет, верните 0.\n\n"
            "## Пример\n\n"
            "`positive_sum([1, -4, 7, 0, 3])` → `11`\n\n"
            "## Что проверяется\n\n"
            "Функция `positive_sum(numbers)` должна вернуть целое число, а не "
            "напечатать его. Проверяются пустой список, только отрицательные "
            "числа, нули и смешанные значения."
        ),
        "input_format": "`numbers` — список целых чисел; список может быть пустым.",
        "output_format": "Целое число — сумма положительных элементов.",
        "entry_point": "positive_sum",
        "starter_code": (
            "def positive_sum(numbers):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "positive_sum([1, -4, 7, 0, 3])",
        "cases": [
            ([[1, -4, 7, 0, 3]], 11),
            ([[1, 2, 3, 4, 5]], 15),
            ([[-1, -2, -3]], 0),
            ([[]], 0),
            ([[0, 0, 0]], 0),
            ([[5, -5, 5]], 10),
        ],
        "solver": positive_sum,
        "source_url": "https://www.codewars.com/kata/5715eaedb436cf5606000381",
    },
    {
        "block": "cw-8kyu",
        "title": "Чётное или нечётное",
        "statement": (
            "По мотивам ката CodeWars 8 kyu «Чётное или нечётное».\n\n"
            "## Что нужно сделать\n\n"
            "Дано целое число `number`. Верните строку `Even`, если число чётное, "
            "и `Odd`, если нечётное. Ноль считается чётным.\n\n"
            "## Пример\n\n"
            "`even_or_odd(7)` → `Odd`\n\n"
            "## Что проверяется\n\n"
            "Функция должна вернуть строку, а не напечатать её. Проверяются "
            "положительные, отрицательные числа и ноль."
        ),
        "input_format": "`number` — целое число.",
        "output_format": "Строка `Even` или `Odd`.",
        "entry_point": "even_or_odd",
        "starter_code": (
            "def even_or_odd(number):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "even_or_odd(7)",
        "cases": [
            ([7], "Odd"),
            ([2], "Even"),
            ([0], "Even"),
            ([-4], "Even"),
            ([-3], "Odd"),
            ([1], "Odd"),
        ],
        "solver": even_or_odd,
        "source_url": "https://www.codewars.com/kata/53da3dbb4a5168369a0000fe",
    },
    {
        "block": "cw-8kyu",
        "title": "Убрать пробелы",
        "statement": (
            "По мотивам ката CodeWars 8 kyu «Убрать пробелы».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text`. Верните новую строку, из которой удалены все "
            "обычные пробелы. Остальные символы сохраните в прежнем порядке.\n\n"
            "## Пример\n\n"
            "`no_space(\"8 j 8   mBliB8g\")` → `\"8j8mBliB8g\"`\n\n"
            "## Что проверяется\n\n"
            "Функция `no_space(text)` возвращает строку, а не печатает её. "
            "Проверяются несколько пробелов подряд, пустая строка и строка без "
            "пробелов."
        ),
        "input_format": "`text` — строка, возможно с пробелами.",
        "output_format": "Строка без пробелов.",
        "entry_point": "no_space",
        "starter_code": (
            "def no_space(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'no_space("8 j 8   mBliB8g  imjB8B8  jl  B")',
        "cases": [
            (["8 j 8   mBliB8g  imjB8B8  jl  B"], "8j8mBliB8gimjB8B8jlB"),
            (
                ["8 8 Bi fk8h B 8 BB8B B B  B888 c hl8 BhB fd"],
                "88Bifk8hB8BB8BBBB888chl8BhBfd",
            ),
            (["8aaaaa dddd r     "], "8aaaaaddddr"),
            (["JfBmgkl aRAVf iAAw kDj kUZuCk"], "JfBmgklaRAVfiAAwkDjkUZuCk"),
            (["wS gSMV HhJF nJg"], "wSgSMVHhJFnJg"),
            (["a b c"], "abc"),
        ],
        "solver": no_space,
        "source_url": "https://www.codewars.com/kata/57eae20f5500ad98e50002c5",
    },
    {
        "block": "cw-7kyu",
        "title": "Середина строки",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Середина строки».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text`. Если её длина нечётная, верните средний символ. "
            "Если чётная — верните два средних символа.\n\n"
            "## Пример\n\n"
            "`get_middle(\"test\")` → `\"es\"`\n\n"
            "## Что проверяется\n\n"
            "Функция `get_middle(text)` возвращает строку. Проверяются строки "
            "разной длины, включая один символ."
        ),
        "input_format": "`text` — непустая строка.",
        "output_format": "Строка из одного или двух символов.",
        "entry_point": "get_middle",
        "starter_code": (
            "def get_middle(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'get_middle("test")',
        "cases": [
            (["test"], "es"),
            (["testing"], "t"),
            (["middle"], "dd"),
            (["A"], "A"),
            (["of"], "of"),
            (["12345"], "3"),
        ],
        "solver": get_middle,
        "source_url": "https://www.codewars.com/kata/56747fd5cb988479af000028",
    },
    {
        "block": "cw-7kyu",
        "title": "Изограмма",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Изограмма».\n\n"
            "## Что нужно сделать\n\n"
            "Изограмма — слово, в котором нет повторяющихся букв, даже если они "
            "стоят не рядом. Регистр не важен. Верните `True`, если `text` — "
            "изограмма, иначе `False`.\n\n"
            "## Пример\n\n"
            "`is_isogram(\"Dermatoglyphics\")` → `True`\n\n"
            "## Что проверяется\n\n"
            "Функция возвращает логическое значение. Проверяются верхний и "
            "нижний регистр, пустая строка и повторяющиеся буквы."
        ),
        "input_format": "`text` — строка только из букв.",
        "output_format": "Логическое значение `True` или `False`.",
        "entry_point": "is_isogram",
        "starter_code": (
            "def is_isogram(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'is_isogram("Dermatoglyphics")',
        "cases": [
            (["Dermatoglyphics"], True),
            (["isogram"], True),
            (["aba"], False),
            (["moOse"], False),
            ([""], True),
            (["Password"], False),
        ],
        "solver": is_isogram,
        "source_url": "https://www.codewars.com/kata/54ba84be607a92aa900000f1",
    },
    {
        "block": "cw-7kyu",
        "title": "Гласные",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Гласные».\n\n"
            "## Что нужно сделать\n\n"
            "Верните количество гласных латинских букв `a, e, i, o, u` в строке "
            "`sentence`. Заглавные и строчные буквы считаются одинаковыми; "
            "буква `y` гласной не является.\n\n"
            "## Пример\n\n"
            "`get_count(\"abracadabra\")` → `5`\n\n"
            "## Что проверяется\n\n"
            "Функция `get_count(sentence)` возвращает целое число. Проверяются "
            "строки без гласных, только гласные и смешанный регистр."
        ),
        "input_format": "`sentence` — строка.",
        "output_format": "Целое число — количество гласных.",
        "entry_point": "get_count",
        "starter_code": (
            "def get_count(sentence):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'get_count("abracadabra")',
        "cases": [
            (["abracadabra"], 5),
            (["aeiou"], 5),
            (["bcdfghjklmnpqrstvwxyz"], 0),
            (["AEIOU"], 5),
            (["abcde"], 2),
            (["y"], 0),
        ],
        "solver": get_count,
        "source_url": "https://www.codewars.com/kata/54ff3102c1bad923760001f3",
    },
    {
        "block": "cw-6kyu",
        "title": "Цифровой корень",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Сумма цифр / Цифровой корень».\n\n"
            "## Что нужно сделать\n\n"
            "Дано неотрицательное целое число `n`. Складывайте его цифры, пока "
            "не получится одна цифра, и верните её.\n\n"
            "## Пример\n\n"
            "`digital_root(942)` → `6` (9 + 4 + 2 = 15, 1 + 5 = 6)\n\n"
            "## Что проверяется\n\n"
            "Функция `digital_root(n)` возвращает одну цифру. Проверяются "
            "однозначные числа, ноль и очень большие значения."
        ),
        "input_format": "`n` — неотрицательное целое число.",
        "output_format": "Одна цифра от 0 до 9.",
        "entry_point": "digital_root",
        "starter_code": (
            "def digital_root(n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "digital_root(942)",
        "cases": [
            ([942], 6),
            ([16], 7),
            ([132189], 6),
            ([493193], 2),
            ([0], 0),
            ([999999999999], 9),
        ],
        "solver": digital_root,
        "source_url": "https://www.codewars.com/kata/541c8630095125aba6000c00",
    },
    {
        "block": "cw-6kyu",
        "title": "Нечётное число",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Найти нечётное число».\n\n"
            "## Что нужно сделать\n\n"
            "В списке `seq` ровно одно число встречается нечётное число раз. "
            "Верните это число. Все остальные числа встречаются чётное число раз.\n\n"
            "## Пример\n\n"
            "`find_it([1, 1, 2])` → `2`\n\n"
            "## Что проверяется\n\n"
            "Функция `find_it(seq)` возвращает целое число. Проверяются "
            "отрицательные числа, ноль и список из одного элемента."
        ),
        "input_format": "`seq` — непустой список целых чисел.",
        "output_format": "Целое число, встречающееся нечётное число раз.",
        "entry_point": "find_it",
        "starter_code": (
            "def find_it(seq):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "find_it([20, 1, -1, 2, -2, 3, 3, 5, 5, 1, 2, 4, 20, 4, -1, -2, 5])",
        "cases": [
            ([[20, 1, -1, 2, -2, 3, 3, 5, 5, 1, 2, 4, 20, 4, -1, -2, 5]], 5),
            ([[7]], 7),
            ([[0]], 0),
            ([[1, 1, 2]], 2),
            ([[0, 1, 0, 1, 0]], 0),
            ([[1, 2, 2, 3, 3, 3, 4, 3, 3, 3, 2, 2, 1]], 4),
        ],
        "solver": find_it,
        "source_url": "https://www.codewars.com/kata/54da5a58ea159efa38000836",
    },
    {
        "block": "cw-5kyu",
        "title": "Человеческое время",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Человекочитаемое время».\n\n"
            "## Что нужно сделать\n\n"
            "Дано неотрицательное число секунд `seconds` (не больше 359999). "
            "Верните время в формате `HH:MM:SS`. Часы могут быть больше 23, "
            "но не больше 99.\n\n"
            "## Пример\n\n"
            "`make_readable(359999)` → `\"99:59:59\"`\n\n"
            "## Что проверяется\n\n"
            "Функция `make_readable(seconds)` возвращает строку ровно из восьми "
            "символов. Проверяются ноль, минута, час и максимальное значение."
        ),
        "input_format": "`seconds` — целое число от 0 до 359999.",
        "output_format": "Строка строго в формате `HH:MM:SS`.",
        "entry_point": "make_readable",
        "starter_code": (
            "def make_readable(seconds):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "make_readable(359999)",
        "method_note": (
            "Сначала выделите часы, минуты и секунды через целочисленное "
            "деление и остаток: `h = seconds // 3600`, `m = (seconds % 3600) // 60`, "
            "`s = seconds % 60`. Затем выведите каждое число двумя цифрами."
        ),
        "cases": [
            ([359999], "99:59:59"),
            ([0], "00:00:00"),
            ([5], "00:00:05"),
            ([60], "00:01:00"),
            ([3599], "00:59:59"),
            ([3600], "01:00:00"),
        ],
        "solver": make_readable,
        "source_url": "https://www.codewars.com/kata/52685f7382004e774f0001f7",
    },
    {
        "block": "cw-5kyu",
        "title": "RGB в HEX",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Преобразование RGB в HEX».\n\n"
            "## Что нужно сделать\n\n"
            "Даны компоненты цвета `red`, `green`, `blue`. Ограничьте каждое "
            "значение диапазоном от 0 до 255 и верните строку из шести заглавных "
            "hex-цифр в формате `RRGGBB`.\n\n"
            "## Пример\n\n"
            "`rgb(148, 0, 211)` → `\"9400D3\"`\n\n"
            "## Что проверяется\n\n"
            "Функция `rgb(red, green, blue)` возвращает строку. Проверяются "
            "значения ниже 0 и выше 255, чёрный, белый и произвольный цвет."
        ),
        "input_format": "Три целых числа `red`, `green`, `blue`.",
        "output_format": "Строка из шести заглавных hex-цифр.",
        "entry_point": "rgb",
        "starter_code": (
            "def rgb(red, green, blue):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "rgb(148, 0, 211)",
        "method_note": (
            "Сначала ограничьте каждую компоненту диапазоном 0–255. Затем "
            "переведите её в hex и дополните нулём до двух цифр: `148 → 94`, "
            "`0 → 00`, `211 → D3`. Итог — три пары без `#`."
        ),
        "cases": [
            ([148, 0, 211], "9400D3"),
            ([255, 255, 255], "FFFFFF"),
            ([255, 255, 300], "FFFFFF"),
            ([0, 0, 0], "000000"),
            ([-20, 275, 125], "00FF7D"),
            ([1, 2, 3], "010203"),
        ],
        "solver": rgb,
        "source_url": "https://www.codewars.com/kata/513e08acc600c94f01000001",
    },
]


def build_tasks() -> tuple[list[dict[str, Any]], dict[str, Callable[[str], str]]]:
    tasks: list[dict[str, Any]] = []
    solvers: dict[str, Callable[[str], str]] = {}
    counters: dict[str, int] = {block: 0 for block in BLOCKS}
    for spec in SPECS:
        block = spec["block"]
        counters[block] += 1
        number = counters[block]
        meta = BLOCKS[block]
        tests = []
        for args, expected in spec["cases"]:
            actual = spec["solver"](*args)
            if actual != expected:
                raise ValueError(
                    f"{block}-{number}: expected {expected!r}, got {actual!r}"
                )
            tests.append(
                {"input": raw_args(args), "output": canonical(expected)}
            )
        if len(tests) != 6:
            raise ValueError(f"{block}-{number}: expected 6 tests")
        if len({test["input"] for test in tests}) != 6:
            raise ValueError(f"{block}-{number}: duplicate test arguments")
        sample_output = public(spec["cases"][0][1])
        task = {
            "id": f"{block}-{number:02d}",
            "block": block,
            "block_title": meta["title"],
            "number": number,
            "code": f"{meta['code']}-{number}",
            "title": spec["title"],
            "statement": spec["statement"],
            "input_format": spec["input_format"],
            "output_format": spec["output_format"],
            "sample_input": spec["sample_call"],
            "sample_output": sample_output,
            "tests": tests,
            "mode": "function",
            "entry_point": spec["entry_point"],
            "method_note": spec.get("method_note", ""),
            "starter_code": spec["starter_code"],
            "time_limit_seconds": 8,
            "budget_seconds": 30,
            "source_url": spec["source_url"],
            "course": "CodeWars",
            "lesson": meta["lesson"],
        }
        tasks.append(task)
        solvers[task["id"]] = (
            lambda raw, solver=spec["solver"]: canonical(solver(*json.loads(raw)))
        )
    return tasks, solvers


def main() -> None:
    tasks, solvers = build_tasks()
    for task in tasks:
        for test in task["tests"]:
            if solvers[task["id"]](test["input"]) != test["output"]:
                raise ValueError(f"{task['id']}: solver mismatch")
    OUT.write_text(
        json.dumps(tasks, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    counts = {block: sum(1 for task in tasks if task["block"] == block) for block in BLOCKS}
    print(f"wrote {OUT}")
    print(f"tasks: {len(tasks)}")
    for block, count in counts.items():
        print(f"  {block}: {count}")
    print(f"tests: {sum(len(task['tests']) for task in tasks)}")


if __name__ == "__main__":
    main()
