"""Build and validate twelve CodeWars 7 kyu function tasks.

Each task is a faithful adaptation of a real CodeWars kata: the student writes
a function that returns a value, and hidden tests call it with different
arguments. The runner compares the canonical JSON representation of the return
value with the expected one.

Run from the repository root::

    uv run python app/content/build_codewars_7kyu.py
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

BLOCK = "cw-7kyu"
BLOCK_TITLE = "7 kyu"
COURSE = "CodeWars"
LESSON = "7 kyu"
FIRST_NUMBER = 4
TASK_COUNT = 12
TESTS_PER_TASK = 6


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


def find_short(s: str) -> int:
    return min(len(word) for word in s.split(" "))


def accum(s: str) -> str:
    return "-".join(
        letter.upper() + letter.lower() * index
        for index, letter in enumerate(s)
    )


def descending_order(num: int) -> int:
    return int("".join(sorted(str(num), reverse=True)))


def square_digits(num: int) -> int:
    return int("".join(str(int(digit) ** 2) for digit in str(num)))


def high_and_low(numbers: str) -> str:
    values = [int(value) for value in numbers.split()]
    return f"{max(values)} {min(values)}"


def friend(names: list[str]) -> list[str]:
    return [name for name in names if len(name) == 4]


def xo(text: str) -> bool:
    lowered = text.lower()
    return lowered.count("x") == lowered.count("o")


def nb_year(p0: int, percent: float, aug: int, p: int) -> int:
    years = 0
    population = p0
    while population < p:
        population += int(population * percent / 100) + aug
        years += 1
    return years


def longest(a: str, b: str) -> str:
    return "".join(sorted(set(a) | set(b)))


def sum_two_smallest_numbers(numbers: list[int]) -> int:
    return sum(sorted(numbers)[:2])


def add_binary(a: int, b: int) -> str:
    return bin(a + b)[2:]


def filter_list(sequence: list[Any]) -> list[int]:
    return [item for item in sequence if not isinstance(item, str)]


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------

SPECS: list[dict[str, Any]] = [
    {
        "title": "Самое короткое слово",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Самое короткое слово».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `s`, состоящая из слов, разделённых одним пробелом. "
            "Верните длину самого короткого слова. Строка не пустая, слова "
            "состоят только из букв.\n\n"
            "## Пример\n\n"
            '`find_short("bitcoin take over the world maybe who knows perhaps")` '
            "→ `3`\n\n"
            "## Что проверяется\n\n"
            "Функция должна вернуть целое число — длину самого короткого слова. "
            "Выводить результат на экран не нужно."
        ),
        "input_format": (
            "`s` — непустая строка из слов, разделённых одним пробелом."
        ),
        "output_format": "Целое число — длина самого короткого слова.",
        "entry_point": "find_short",
        "starter_code": (
            "def find_short(s):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": (
            'find_short("bitcoin take over the world maybe who knows perhaps")'
        ),
        "cases": [
            (["bitcoin take over the world maybe who knows perhaps"], 3),
            (
                [
                    ("turns out random test cases are easier than writing out "
                    "basic ones")
                ],
                3,
            ),
            (["Let's travel abroad shall we"], 2),
            (["I"], 1),
            (["one two three four five six"], 3),
            (["Waves"], 5),
        ],
        "solver": find_short,
        "source_url": "https://www.codewars.com/kata/57cec4137b614c87cb0000a3",
    },
    {
        "title": "Бормотание",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Бормотание».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `s` из латинских букв. Преобразуйте её так: символ с "
            "индексом `i` (счёт с нуля) повторите `i + 1` раз, первый символ "
            "каждого блока сделайте заглавным, остальные — строчными. Блоки "
            "соедините дефисами.\n\n"
            "## Пример\n\n"
            '`accum("abcd")` → `"A-Bb-Ccc-Dddd"`\n\n'
            "## Что проверяется\n\n"
            "Функция должна вернуть строку в описанном формате, а не вывести её."
        ),
        "input_format": "`s` — непустая строка из латинских букв.",
        "output_format": "Строка из блоков, разделённых дефисами.",
        "entry_point": "accum",
        "starter_code": (
            "def accum(s):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'accum("abcd")',
        "cases": [
            (["abcd"], "A-Bb-Ccc-Dddd"),
            (["RqaEzty"], "R-Qq-Aaa-Eeee-Zzzzz-Tttttt-Yyyyyyy"),
            (["cwAt"], "C-Ww-Aaa-Tttt"),
            (["a"], "A"),
            (["Zz"], "Z-Zz"),
            (["abC"], "A-Bb-Ccc"),
        ],
        "solver": accum,
        "source_url": "https://www.codewars.com/kata/5667e8f4e3f572a8f2000039",
    },
    {
        "title": "Убывающий порядок",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Убывающий порядок».\n\n"
            "## Что нужно сделать\n\n"
            "Дано неотрицательное целое число `num`. Расположите его цифры по "
            "убыванию и верните получившееся целое число. Ведущие нули, если "
            "они возникают, отбрасываются.\n\n"
            "## Пример\n\n"
            "`descending_order(42145)` → `54421`\n\n"
            "## Что проверяется\n\n"
            "Функция должна вернуть целое число, а не его строковое "
            "представление."
        ),
        "input_format": "`num` — неотрицательное целое число.",
        "output_format": (
            "Целое число из тех же цифр, упорядоченных по убыванию."
        ),
        "entry_point": "descending_order",
        "starter_code": (
            "def descending_order(num):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "descending_order(42145)",
        "cases": [
            ([42145], 54421),
            ([145263], 654321),
            ([123456789], 987654321),
            ([10], 10),
            ([111], 111),
            ([1021], 2110),
        ],
        "solver": descending_order,
        "source_url": "https://www.codewars.com/kata/5467e4d82edf8bbf40000155",
    },
    {
        "title": "Квадрат каждой цифры",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Квадрат каждой цифры».\n\n"
            "## Что нужно сделать\n\n"
            "Дано неотрицательное целое число `num`. Возведите каждую его цифру "
            "в квадрат и склейте результаты в исходном порядке. Верните "
            "получившееся целое число; ведущие нули отбрасываются.\n\n"
            "## Пример\n\n"
            "`square_digits(9119)` → `811181`\n\n"
            "## Что проверяется\n\n"
            "Функция должна вернуть целое число, а не строку и не список "
            "квадратов."
        ),
        "input_format": "`num` — неотрицательное целое число.",
        "output_format": "Целое число из квадратов цифр исходного числа.",
        "entry_point": "square_digits",
        "starter_code": (
            "def square_digits(num):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "square_digits(9119)",
        "cases": [
            ([9119], 811181),
            ([0], 0),
            ([765], 493625),
            ([3212], 9414),
            ([9999], 81818181),
            ([1234], 14916),
        ],
        "solver": square_digits,
        "source_url": "https://www.codewars.com/kata/546e2562b03326a88e000020",
    },
    {
        "title": "Наибольшее и наименьшее",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Наибольшее и наименьшее».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `numbers` с целыми числами, разделёнными пробелами. "
            "Верните строку из наибольшего и наименьшего чисел через пробел: "
            "сначала максимум, затем минимум.\n\n"
            "## Пример\n\n"
            '`high_and_low("1 2 3 4 5")` → `"5 1"`\n\n'
            "## Что проверяется\n\n"
            "Функция должна вернуть строку ровно с двумя числами через один "
            "пробел."
        ),
        "input_format": (
            "`numbers` — непустая строка с целыми числами через пробел."
        ),
        "output_format": "Строка `максимум минимум`.",
        "entry_point": "high_and_low",
        "starter_code": (
            "def high_and_low(numbers):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'high_and_low("1 2 3 4 5")',
        "cases": [
            (["1 2 3 4 5"], "5 1"),
            (["1 2 -3 4 5"], "5 -3"),
            (["8 3 -5 42 -1 0 0 -9 4 7 4 -4"], "42 -9"),
            (["42"], "42 42"),
            (["-1 -2 -3 -4"], "-1 -4"),
            (["0 0 0"], "0 0"),
        ],
        "solver": high_and_low,
        "source_url": "https://www.codewars.com/kata/554b4ac871d6813a03000035",
    },
    {
        "title": "Друг или враг?",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Друг или враг?».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список имён `names`. Верните новый список с именами, "
            "состоящими ровно из четырёх букв, сохранив исходный порядок. "
            "Остальные имена отбросьте. Список может быть пустым.\n\n"
            "## Пример\n\n"
            '`friend(["Ryan", "Kieran", "Mark", "Miguel"])` → '
            "`['Ryan', 'Mark']`\n\n"
            "## Что проверяется\n\n"
            "Функция должна вернуть новый список, не изменяя исходный."
        ),
        "input_format": "`names` — список строк, возможно пустой.",
        "output_format": "Список имён длиной ровно 4 буквы.",
        "entry_point": "friend",
        "starter_code": (
            "def friend(names):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'friend(["Ryan", "Kieran", "Mark", "Miguel"])',
        "cases": [
            ([["Ryan", "Kieran", "Mark", "Miguel"]], ["Ryan", "Mark"]),
            ([["Ryan", "Jimmy", "123", "4", "Damien"]], ["Ryan"]),
            ([["Mark", "John", "James", "Anna"]], ["Mark", "John", "Anna"]),
            ([[""]], []),
            ([["Alex"]], ["Alex"]),
            ([["Tom", "Sam", "Sara"]], ["Sara"]),
        ],
        "solver": friend,
        "source_url": "https://www.codewars.com/kata/55b42574ff091733d900002f",
    },
    {
        "title": "X и O",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «X и O».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text`. Проверьте, одинаковое ли количество букв `x` "
            "и `o`. Регистр не важен, другие символы не учитываются. Если "
            "количество совпадает, верните `True`, иначе `False`. Пустая строка "
            "считается сбалансированной.\n\n"
            "## Пример\n\n"
            '`xo("ooxx")` → `True`\n\n'
            "## Что проверяется\n\n"
            "Функция должна вернуть логическое значение `True` или `False`."
        ),
        "input_format": "`text` — строка, возможно пустая.",
        "output_format": "Логическое значение `True` или `False`.",
        "entry_point": "xo",
        "starter_code": (
            "def xo(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'xo("ooxx")',
        "cases": [
            (["ooxx"], True),
            (["xooxx"], False),
            (["ooxXm"], True),
            (["zpzpzpp"], True),
            (["zzoo"], False),
            ([""], True),
        ],
        "solver": xo,
        "source_url": "https://www.codewars.com/kata/55908aad6620c066bc00002a",
    },
    {
        "title": "Рост населения",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Рост населения».\n\n"
            "## Что нужно сделать\n\n"
            "Даны начальное население `p0`, годовой процент прироста "
            "`percent`, число приезжающих за год `aug` и целевое население "
            "`p`. Каждый год население увеличивается на целую часть процента "
            "от текущего населения плюс `aug`. Верните, через сколько полных "
            "лет население станет не меньше `p`. Если цель уже достигнута, "
            "верните 0.\n\n"
            "## Пример\n\n"
            "`nb_year(1500, 5, 100, 5000)` → `15`\n\n"
            "## Что проверяется\n\n"
            "Функция должна вернуть целое число лет. Дробная часть прироста "
            "отбрасывается на каждом шаге."
        ),
        "input_format": (
            "`p0` и `aug` — целые числа, `percent` — число, `p` — целое число."
        ),
        "output_format": "Целое число полных лет до достижения цели.",
        "entry_point": "nb_year",
        "starter_code": (
            "def nb_year(p0, percent, aug, p):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "nb_year(1500, 5, 100, 5000)",
        "cases": [
            ([1500, 5, 100, 5000], 15),
            ([1500000, 2.5, 10000, 2000000], 10),
            ([1500000, 0.25, 1000, 2000000], 94),
            ([1500000, 0, 10000, 2000000], 50),
            ([1000, 2, 50, 1214], 4),
            ([1500, 0, 0, 1500], 0),
        ],
        "solver": nb_year,
        "source_url": "https://www.codewars.com/kata/563b662a59afc2b1d5000f03",
    },
    {
        "title": "Два в одном",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Два в одном».\n\n"
            "## Что нужно сделать\n\n"
            "Даны две строки `a` и `b`. Верните строку из всех различных букв, "
            "которые встречаются хотя бы в одной из них, отсортированных по "
            "алфавиту. Каждая буква должна встречаться в ответе ровно один "
            "раз. Строки могут быть пустыми.\n\n"
            "## Пример\n\n"
            '`longest("aretheyhere", "yestheyarehere")` → `"aehrsty"`\n\n'
            "## Что проверяется\n\n"
            "Функция должна вернуть отсортированную строку без повторяющихся "
            "букв."
        ),
        "input_format": "`a`, `b` — строки из строчных латинских букв.",
        "output_format": "Строка из уникальных букв в алфавитном порядке.",
        "entry_point": "longest",
        "starter_code": (
            "def longest(a, b):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'longest("aretheyhere", "yestheyarehere")',
        "cases": [
            (["aretheyhere", "yestheyarehere"], "aehrsty"),
            (
                ["loopingisfunbutdangerous", "lessdangerousthancoding"],
                "abcdefghilnoprstu",
            ),
            (["inmanylanguages", "theresaprogrammer"], "aeghilmnoprstuy"),
            (["xyaabbbccccdefww", "xxxxyyyyabklmopq"], "abcdefklmopqwxy"),
            (
                [
                    "abcdefghijklmnopqrstuvwxyz",
                    "abcdefghijklmnopqrstuvwxyz",
                ],
                "abcdefghijklmnopqrstuvwxyz",
            ),
            (["", "abc"], "abc"),
        ],
        "solver": longest,
        "source_url": "https://www.codewars.com/kata/5656b6906de340bd1b0000ac",
    },
    {
        "title": "Сумма двух наименьших",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Сумма двух наименьших "
            "положительных чисел».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список положительных целых чисел `numbers`. Верните сумму "
            "двух наименьших чисел. В списке не меньше двух элементов, "
            "одинаковые числа допустимы.\n\n"
            "## Пример\n\n"
            "`sum_two_smallest_numbers([5, 8, 12, 19, 22])` → `13`\n\n"
            "## Что проверяется\n\n"
            "Функция должна вернуть целое число — сумму двух минимумов."
        ),
        "input_format": (
            "`numbers` — список из минимум двух положительных целых чисел."
        ),
        "output_format": "Целое число — сумма двух наименьших элементов.",
        "entry_point": "sum_two_smallest_numbers",
        "starter_code": (
            "def sum_two_smallest_numbers(numbers):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "sum_two_smallest_numbers([5, 8, 12, 19, 22])",
        "cases": [
            ([[5, 8, 12, 19, 22]], 13),
            ([[15, 28, 4, 2, 43]], 6),
            ([[7, 7]], 14),
            ([[1, 2, 3, 4]], 3),
            (
                [[10, 343445353, 3453445, 3453545353453]],
                3453455,
            ),
            ([[19, 5, 42, 2, 77]], 7),
        ],
        "solver": sum_two_smallest_numbers,
        "source_url": "https://www.codewars.com/kata/558fc85d8fd1938afb000014",
    },
    {
        "title": "Двоичное сложение",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Двоичное сложение».\n\n"
            "## Что нужно сделать\n\n"
            "Даны два неотрицательных целых числа `a` и `b`. Верните строку с "
            "двоичной записью их суммы без префикса `0b`.\n\n"
            "## Пример\n\n"
            "`add_binary(1, 1)` → `\"10\"`\n\n"
            "## Что проверяется\n\n"
            "Функция должна вернуть строку из нулей и единиц, а не число."
        ),
        "input_format": "`a`, `b` — неотрицательные целые числа.",
        "output_format": "Строка с двоичной записью суммы.",
        "entry_point": "add_binary",
        "starter_code": (
            "def add_binary(a, b):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "add_binary(1, 1)",
        "cases": [
            ([1, 1], "10"),
            ([0, 0], "0"),
            ([51, 12], "111111"),
            ([0, 1], "1"),
            ([5, 9], "1110"),
            ([1000, 24], "10000000000"),
        ],
        "solver": add_binary,
        "source_url": "https://www.codewars.com/kata/551f37452ff852b7bd000139",
    },
    {
        "title": "Фильтрация списка",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Фильтрация списка».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список `sequence`, содержащий целые числа и строки. Верните "
            "новый список только с целыми числами, сохранив исходный порядок. "
            "Строки нужно отбросить; пустой результат допустим.\n\n"
            "## Пример\n\n"
            '`filter_list([1, 2, "a", "b"])` → `[1, 2]`\n\n'
            "## Что проверяется\n\n"
            "Функция должна вернуть новый список, не изменяя исходный."
        ),
        "input_format": "`sequence` — список целых чисел и строк.",
        "output_format": "Список только целых чисел в исходном порядке.",
        "entry_point": "filter_list",
        "starter_code": (
            "def filter_list(sequence):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'filter_list([1, 2, "a", "b"])',
        "cases": [
            ([[1, 2, "a", "b"]], [1, 2]),
            ([[1, "a", "b", 0, 15]], [1, 0, 15]),
            ([[1, 2, "aasf", "1", "123", 123]], [1, 2, 123]),
            ([[]], []),
            ([["a", "b", "c"]], []),
            ([[3, "7", 8, "9", 10]], [3, 8, 10]),
        ],
        "solver": filter_list,
        "source_url": "https://www.codewars.com/kata/53dbd5315a3c69eed20002dd",
    },
]


# ---------------------------------------------------------------------------
# Build and validate
# ---------------------------------------------------------------------------


def build_tasks() -> tuple[
    list[dict[str, Any]], dict[str, Callable[[str], str]]
]:
    tasks: list[dict[str, Any]] = []
    solvers: dict[str, Callable[[str], str]] = {}
    for number, spec in enumerate(SPECS, start=FIRST_NUMBER):
        task_id = f"{BLOCK}-{number:02d}"
        tests = []
        for args, expected in spec["cases"]:
            actual = spec["solver"](*args)
            if actual != expected:
                raise ValueError(
                    f"{task_id}: expected {expected!r}, got {actual!r}"
                )
            tests.append(
                {"input": raw_args(args), "output": canonical(expected)}
            )
        if len(tests) != TESTS_PER_TASK:
            raise ValueError(f"{task_id}: expected 6 tests")
        if len({test["input"] for test in tests}) != TESTS_PER_TASK:
            raise ValueError(f"{task_id}: duplicate test arguments")
        task = {
            "id": task_id,
            "block": BLOCK,
            "block_title": BLOCK_TITLE,
            "number": number,
            "code": f"CW7-{number}",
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
        solver = spec["solver"]
        solvers[task_id] = (
            lambda raw, solver=solver: canonical(solver(*json.loads(raw)))
        )
    return tasks, solvers


def validate_pack(
    tasks: list[dict[str, Any]], solvers: dict[str, Callable[[str], str]]
) -> None:
    errors: list[str] = []
    expected_ids = [
        f"{BLOCK}-{number:02d}"
        for number in range(FIRST_NUMBER, FIRST_NUMBER + TASK_COUNT)
    ]
    actual_ids = [task.get("id") for task in tasks]
    if actual_ids != expected_ids:
        errors.append("task ids or their order do not match the expected list")
    if len(tasks) != TASK_COUNT:
        errors.append(f"expected {TASK_COUNT} tasks, got {len(tasks)}")
    if len(set(actual_ids)) != len(actual_ids):
        errors.append("duplicate task ids")

    seen_codes: set[str] = set()
    seen_inputs: set[str] = set()
    test_count = 0

    required_fields = (
        "id",
        "block",
        "block_title",
        "number",
        "code",
        "title",
        "statement",
        "input_format",
        "output_format",
        "sample_input",
        "sample_output",
        "tests",
        "mode",
        "entry_point",
        "starter_code",
        "time_limit_seconds",
        "budget_seconds",
        "source_url",
        "course",
        "lesson",
    )

    for task in tasks:
        task_id = task.get("id", "<missing>")
        if tuple(task) != required_fields:
            errors.append(f"{task_id}: keys do not match the required schema")
            continue

        number = task["number"]
        if task["block"] != BLOCK:
            errors.append(f"{task_id}: wrong block")
        if task["block_title"] != BLOCK_TITLE:
            errors.append(f"{task_id}: wrong block_title")
        if task["course"] != COURSE or task["lesson"] != LESSON:
            errors.append(f"{task_id}: wrong course or lesson")
        if task["code"] != f"CW7-{number}":
            errors.append(f"{task_id}: wrong code")
        if task["code"] in seen_codes:
            errors.append(f"{task_id}: duplicate code {task['code']}")
        seen_codes.add(task["code"])
        if number != int(task_id.rsplit("-", 1)[1]):
            errors.append(f"{task_id}: number does not match id")
        if task["mode"] != "function":
            errors.append(f"{task_id}: wrong mode")
        if task["time_limit_seconds"] != 8:
            errors.append(f"{task_id}: wrong time limit")
        if task["budget_seconds"] != 30:
            errors.append(f"{task_id}: wrong budget")
        if not task["entry_point"]:
            errors.append(f"{task_id}: empty entry_point")

        statement = task["statement"]
        if not statement.startswith(
            "По мотивам ката CodeWars 7 kyu «"
        ):
            errors.append(f"{task_id}: statement has the wrong preamble")
        for heading in (
            "## Что нужно сделать",
            "## Пример",
            "## Что проверяется",
        ):
            if heading not in statement:
                errors.append(f"{task_id}: statement misses {heading!r}")
        for field in ("title", "statement", "input_format", "output_format"):
            if not task[field].strip():
                errors.append(f"{task_id}: empty {field}")

        tests = task["tests"]
        test_count += len(tests)
        if len(tests) != TESTS_PER_TASK:
            errors.append(
                f"{task_id}: expected {TESTS_PER_TASK} tests, got {len(tests)}"
            )
            continue
        if any(tuple(test) != ("input", "output") for test in tests):
            errors.append(f"{task_id}: test objects must have input/output only")
            continue

        inputs = [test["input"] for test in tests]
        if len(set(inputs)) != TESTS_PER_TASK:
            errors.append(f"{task_id}: duplicate test arguments")
        for raw in inputs:
            if raw in seen_inputs:
                errors.append(f"{task_id}: test input repeats another task")
            seen_inputs.add(raw)

        solver = solvers.get(task_id)
        if solver is None or not callable(solver):
            errors.append(f"{task_id}: missing reference solver")
            continue

        for index, test in enumerate(tests, start=1):
            raw = test["input"]
            expected = test["output"]
            try:
                args = json.loads(raw)
            except json.JSONDecodeError as error:
                errors.append(f"{task_id} case {index}: bad input JSON: {error}")
                continue
            if not isinstance(args, list):
                errors.append(f"{task_id} case {index}: args must be a list")
                continue
            if canonical(json.loads(expected)) != expected:
                errors.append(
                    f"{task_id} case {index}: output is not canonical JSON"
                )
            try:
                actual = solver(raw)
            except Exception as error:  # noqa: BLE001
                errors.append(
                    f"{task_id} case {index}: solver raised "
                    f"{type(error).__name__}: {error}"
                )
                continue
            if actual != expected:
                errors.append(
                    f"{task_id} case {index}: expected {expected!r}, "
                    f"got {actual!r}"
                )

        if task["sample_output"] != public(json.loads(tests[0]["output"])):
            errors.append(f"{task_id}: sample_output is not tests[0]")
        if not task["sample_input"].startswith(
            f"{task['entry_point']}("
        ) or not task["sample_input"].endswith(")"):
            errors.append(f"{task_id}: sample_input is not a function call")

    if errors:
        raise SystemExit("Validation failed:\n" + "\n".join(errors))

    print(f"Validated {len(tasks)} tasks and {test_count} tests.")
    print(f"  {BLOCK}: {len(tasks)} tasks, {test_count} tests - OK")
    print(f"  unique ids: {len(set(actual_ids))}")
    print(f"  unique test argument lists: {len(seen_inputs)}")
    print("Every sample and test output matches its reference solver.")


def main() -> None:
    tasks, solvers = build_tasks()
    validate_pack(tasks, solvers)


if __name__ == "__main__":
    main()
