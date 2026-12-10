"""Build the third batch of CodeWars 8 kyu tasks.

Every task is a real CodeWars 8 kyu kata adaptation: the student writes a
function that returns a value, and hidden tests call that function with
different arguments. Tests and reference solutions live in this module so the
new pack can be validated without touching any other file.

Usage:
    from app.content.build_codewars_8kyu_more import build_tasks

    tasks, solvers = build_tasks()
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from typing import Any

BLOCK = "cw-8kyu"
BLOCK_TITLE = "8 kyu"
COURSE = "CodeWars"
LESSON = "8 kyu"
FIRST_NUMBER = 16
LAST_NUMBER = 40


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


def basic_op(operator: str, value1: int, value2: int) -> int:
    if operator == "+":
        return value1 + value2
    if operator == "-":
        return value1 - value2
    if operator == "*":
        return value1 * value2
    return int(value1 / value2)


def litres(time: float) -> int:
    return math.floor(time / 2)


def summation(number: int) -> int:
    return sum(range(1, number + 1))


def invert(numbers: list[int]) -> list[int]:
    return [-number for number in numbers]


def check(seq: list[Any], elem: Any) -> bool:
    return elem in seq


def count_sheep(sheep: list[bool]) -> int:
    return sum(1 for present in sheep if present)


def maps(numbers: list[int]) -> list[int]:
    return [number * 2 for number in numbers]


def dna_to_rna(dna: str) -> str:
    return dna.replace("T", "U")


def are_you_playing_banjo(name: str) -> str:
    if name.startswith(("r", "R")):
        return f"{name} plays banjo"
    return f"{name} does not play banjo"


def string_to_number(text: str) -> int:
    return int(text)


def remove_exclamation_marks(text: str) -> str:
    return text.replace("!", "")


def find_needle(haystack: list[str]) -> str:
    return f"found the needle at position {haystack.index('needle')}"


def between(a: int, b: int) -> list[int]:
    return list(range(a, b + 1))


def fake_bin(text: str) -> str:
    return "".join("0" if digit < "5" else "1" for digit in text)


def get_grade(score1: int, score2: int, score3: int) -> str:
    average = (score1 + score2 + score3) / 3
    if average >= 90:
        return "A"
    if average >= 80:
        return "B"
    if average >= 70:
        return "C"
    if average >= 60:
        return "D"
    return "F"


def is_divisible(number: int, x: int, y: int) -> bool:
    return number % x == 0 and number % y == 0


def double_integer(number: int) -> int:
    return number * 2


def ensure_question(text: str) -> str:
    return text if text.endswith("?") else text + "?"


def pillars(count: int, distance: int, width: int) -> int:
    if count <= 1:
        return 0
    return (count - 1) * distance * 100 + (count - 2) * width


def rental_car_cost(days: int) -> int:
    cost = days * 40
    if days >= 7:
        cost -= 50
    elif days >= 3:
        cost -= 20
    return cost


def count_by(x: int, n: int) -> list[int]:
    return [x * index for index in range(1, n + 1)]


def array(text: str) -> str:
    parts = text.split(",")
    if len(parts) <= 2:
        return ""
    return " ".join(parts[1:-1])


def build_string(*args: str) -> str:
    return "I like " + ", ".join(args) + "!"


def get_char(code: int) -> str:
    return chr(code)


def min_max(numbers: list[int]) -> list[int]:
    return [min(numbers), max(numbers)]


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------

SPECS: list[dict[str, Any]] = [
    {
        "title": "Базовые математические операции",
        "statement": make_statement(
            "Базовые математические операции",
            "Даны оператор `operator` и два целых числа `value1` и `value2`. "
            "Оператор — одна из строк `+`, `-`, `*` или `/`. Верните результат "
            "применения этой операции к числам.",
            "Реализуйте функцию `basic_op(operator, value1, value2)`, которая "
            "возвращает результат вычисления.",
            '`basic_op("+", 4, 7)` → `11`',
            [
                "функция возвращает число, а не печатает его;",
                "поддерживаются все четыре операции;",
                "при делении без остатка возвращается целое число.",
            ],
        ),
        "input_format": (
            "`operator` — строка `+`, `-`, `*` или `/`; `value1` и `value2` — "
            "целые числа."
        ),
        "output_format": "Целое число — результат операции.",
        "entry_point": "basic_op",
        "starter_code": (
            "def basic_op(operator, value1, value2):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'basic_op("+", 4, 7)',
        "cases": [
            (["+", 4, 7], 11),
            (["-", 15, 18], -3),
            (["*", 5, 5], 25),
            (["/", 49, 7], 7),
            (["+", 0, 0], 0),
            (["-", -5, -3], -2),
        ],
        "solver": basic_op,
        "source_url": "https://www.codewars.com/kata/57356c55867b9b7a60000bd7",
    },
    {
        "title": "Пейте достаточно воды",
        "statement": make_statement(
            "Пейте достаточно воды",
            "Во время поездки на велосипеде каждый час нужно выпивать 0,5 литра "
            "воды. Дано время поездки `time` в часах — целое или дробное число. "
            "Верните целое количество литров, которое нужно выпить, округляя "
            "результат вниз.",
            "Реализуйте функцию `litres(time)`, которая возвращает количество "
            "целых литров.",
            "`litres(2)` → `1`",
            [
                "функция возвращает целое число;",
                "дробное время округляется вниз;",
                "если времени меньше часа, возвращается 0.",
            ],
        ),
        "input_format": (
            "`time` — неотрицательное число часов (может быть дробным)."
        ),
        "output_format": "Целое число — количество литров.",
        "entry_point": "litres",
        "starter_code": (
            "def litres(time):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "litres(2)",
        "cases": [
            ([2], 1),
            ([1.4], 0),
            ([12.3], 6),
            ([0.82], 0),
            ([11.8], 5),
            ([5], 2),
        ],
        "solver": litres,
        "source_url": "https://www.codewars.com/kata/582cb0224e56e068d800003c",
    },
    {
        "title": "Сумма чисел от 1 до n",
        "statement": make_statement(
            "Сумма чисел от 1 до n",
            "Дано целое положительное число `n`. Верните сумму всех целых чисел "
            "от 1 до `n` включительно.",
            "Реализуйте функцию `summation(n)`, которая возвращает сумму.",
            "`summation(8)` → `36`",
            [
                "функция возвращает число, а не печатает его;",
                "число `n` включается в сумму;",
                "решение работает и для больших значений `n`.",
            ],
        ),
        "input_format": "`n` — целое положительное число.",
        "output_format": "Целое число — сумма чисел от 1 до `n`.",
        "entry_point": "summation",
        "starter_code": (
            "def summation(n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "summation(8)",
        "cases": [
            ([8], 36),
            ([1], 1),
            ([2], 3),
            ([100], 5050),
            ([3], 6),
            ([10], 55),
        ],
        "solver": summation,
        "source_url": "https://www.codewars.com/kata/55d24f55d7dd296eb9000030",
    },
    {
        "title": "Инвертировать значения",
        "statement": make_statement(
            "Инвертировать значения",
            "Дан список чисел `numbers`. Верните новый список, в котором у "
            "каждого числа изменён знак на противоположный.",
            "Реализуйте функцию `invert(numbers)`, которая возвращает новый "
            "список.",
            "`invert([1, 2, 3, 4, 5])` → `[-1, -2, -3, -4, -5]`",
            [
                "функция возвращает список, а не печатает его;",
                "исходный список не изменяется;",
                "пустой список даёт пустой список.",
            ],
        ),
        "input_format": "`numbers` — список целых чисел.",
        "output_format": "Новый список чисел с противоположными знаками.",
        "entry_point": "invert",
        "starter_code": (
            "def invert(numbers):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "invert([1, 2, 3, 4, 5])",
        "cases": [
            ([[1, 2, 3, 4, 5]], [-1, -2, -3, -4, -5]),
            ([[1, -2, 3, -4, 5]], [-1, 2, -3, 4, -5]),
            ([[]], []),
            ([[-1, -2, -3]], [1, 2, 3]),
            ([[0, 5, -3]], [0, -5, 3]),
            ([[7]], [-7]),
        ],
        "solver": invert,
        "source_url": "https://www.codewars.com/kata/5899dc03bc95b1bf1b0000ad",
    },
    {
        "title": "Достаточно одного совпадения",
        "statement": make_statement(
            "Достаточно одного совпадения",
            "Дан список `seq` и значение `elem`. Верните `True`, если `elem` "
            "встречается в списке, и `False` в противном случае.",
            "Реализуйте функцию `check(seq, elem)`, которая возвращает "
            "логическое значение.",
            "`check([66, 101], 66)` → `True`",
            [
                "функция возвращает `True` или `False`, а не печатает их;",
                "пустой список даёт `False`;",
                "сравнение работает и для чисел, и для строк.",
            ],
        ),
        "input_format": "`seq` — список; `elem` — искомое значение.",
        "output_format": "Логическое значение: есть ли `elem` в списке.",
        "entry_point": "check",
        "starter_code": (
            "def check(seq, elem):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "check([66, 101], 66)",
        "cases": [
            ([[66, 101], 66], True),
            ([[101, 45, 75, 105, 99, 107], 107], True),
            ([["t", "e", "s", "t"], "e"], True),
            ([["what", "a", "great", "kata"], "kat"], False),
            ([[], 5], False),
            ([[1, 2, 3], 4], False),
        ],
        "solver": check,
        "source_url": "https://www.codewars.com/kata/57cc975ed542d3148f00015b",
    },
    {
        "title": "Посчитать овец",
        "statement": make_statement(
            "Посчитать овец",
            "Дан список логических значений `sheep`. `True` означает, что овца "
            "на месте, а `False` — что она убежала. Верните количество овец, "
            "которые находятся на месте.",
            "Реализуйте функцию `count_sheep(sheep)`, которая возвращает "
            "количество значений `True`.",
            "`count_sheep([True, False, True, True])` → `3`",
            [
                "функция возвращает число, а не печатает его;",
                "значения `False` не учитываются;",
                "пустой список даёт 0.",
            ],
        ),
        "input_format": "`sheep` — список логических значений.",
        "output_format": "Целое число — количество овец на месте.",
        "entry_point": "count_sheep",
        "starter_code": (
            "def count_sheep(sheep):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "count_sheep([True, False, True, True])",
        "cases": [
            ([[True, False, True, True]], 3),
            ([[True]], 1),
            ([[False]], 0),
            ([[]], 0),
            ([[False, False, True, False]], 1),
            (
                [
                    [
                        True, True, True, False, True, True, True, True,
                        True, False, True, False, True, False, False, True,
                        True, True, True, True, False, False, True, True,
                    ]
                ],
                17,
            ),
        ],
        "solver": count_sheep,
        "source_url": "https://www.codewars.com/kata/54edbc7200b811e956000556",
    },
    {
        "title": "Потерялись без карты",
        "statement": make_statement(
            "Потерялись без карты",
            "Дан список целых чисел `x`. Верните новый список, в котором каждое "
            "число удвоено.",
            "Реализуйте функцию `maps(x)`, которая возвращает новый список.",
            "`maps([1, 2, 3])` → `[2, 4, 6]`",
            [
                "каждый элемент умножается на 2;",
                "порядок элементов сохраняется;",
                "пустой список даёт пустой список.",
            ],
        ),
        "input_format": "`x` — список целых чисел.",
        "output_format": "Новый список удвоенных чисел.",
        "entry_point": "maps",
        "starter_code": (
            "def maps(x):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "maps([1, 2, 3])",
        "cases": [
            ([[1, 2, 3]], [2, 4, 6]),
            ([[4, 1, 1, 1, 4]], [8, 2, 2, 2, 8]),
            ([[2, 2, 2, 2, 2, 2]], [4, 4, 4, 4, 4, 4]),
            ([[]], []),
            ([[-1, 0, 3]], [-2, 0, 6]),
            ([[5]], [10]),
        ],
        "solver": maps,
        "source_url": "https://www.codewars.com/kata/57f781872e3d8ca2a000007e",
    },
    {
        "title": "Преобразование ДНК в РНК",
        "statement": make_statement(
            "Преобразование ДНК в РНК",
            "При транскрипции ДНК в РНК тимин `T` заменяется на урацил `U`, а "
            "остальные символы остаются без изменений. Дана строка ДНК `dna`.",
            "Реализуйте функцию `dna_to_rna(dna)`, которая возвращает строку "
            "РНК.",
            '`dna_to_rna("GCAT")` → `GCAU`',
            [
                "заменяются все вхождения `T`;",
                "остальные символы не меняются;",
                "пустая строка даёт пустую строку.",
            ],
        ),
        "input_format": "`dna` — строка, состоящая из символов `A`, `C`, `G`, `T`.",
        "output_format": "Строка РНК, в которой все `T` заменены на `U`.",
        "entry_point": "dna_to_rna",
        "starter_code": (
            "def dna_to_rna(dna):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'dna_to_rna("GCAT")',
        "cases": [
            (["GCAT"], "GCAU"),
            (["TTTT"], "UUUU"),
            ([""], ""),
            (["GACCGCCGCC"], "GACCGCCGCC"),
            (["T"], "U"),
            (["ATCG"], "AUCG"),
        ],
        "solver": dna_to_rna,
        "source_url": "https://www.codewars.com/kata/5556282156230d0e5e000089",
    },
    {
        "title": "Ты играешь на банджо?",
        "statement": make_statement(
            "Ты играешь на банджо?",
            "Дано имя `name`. Если имя начинается с буквы `r` или `R`, верните "
            "строку `<name> plays banjo`. В противном случае верните строку "
            "`<name> does not play banjo`.",
            "Реализуйте функцию `are_you_playing_banjo(name)`, которая "
            "возвращает готовую фразу.",
            '`are_you_playing_banjo("Martin")` → `Martin does not play banjo`',
            [
                "регистр первой буквы учитывается: подходят и `r`, и `R`;",
                "имя возвращается без изменений;",
                "фраза в точности соответствует шаблону.",
            ],
        ),
        "input_format": "`name` — непустая строка с именем.",
        "output_format": "Строка `… plays banjo` или `… does not play banjo`.",
        "entry_point": "are_you_playing_banjo",
        "starter_code": (
            "def are_you_playing_banjo(name):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'are_you_playing_banjo("Martin")',
        "cases": [
            (["Martin"], "Martin does not play banjo"),
            (["Rikke"], "Rikke plays banjo"),
            (["ralph"], "ralph plays banjo"),
            (["Ringo"], "Ringo plays banjo"),
            (["Alex"], "Alex does not play banjo"),
            (["robert"], "robert plays banjo"),
        ],
        "solver": are_you_playing_banjo,
        "source_url": "https://www.codewars.com/kata/53af2b8861023f1d88000832",
    },
    {
        "title": "Строка в число",
        "statement": make_statement(
            "Строка в число",
            "Дана строка `s`, содержащая запись целого числа, возможно со "
            "знаком минус. Верните соответствующее целое число.",
            "Реализуйте функцию `string_to_number(s)`, которая возвращает "
            "число.",
            '`string_to_number("1234")` → `1234`',
            [
                "функция возвращает число, а не строку;",
                "ноль обрабатывается корректно;",
                "отрицательные числа сохраняют знак минус.",
            ],
        ),
        "input_format": "`s` — строка с записью целого числа.",
        "output_format": "Целое число.",
        "entry_point": "string_to_number",
        "starter_code": (
            "def string_to_number(s):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'string_to_number("1234")',
        "cases": [
            (["1234"], 1234),
            (["-7"], -7),
            (["0"], 0),
            (["42"], 42),
            (["-123"], -123),
            (["999"], 999),
        ],
        "solver": string_to_number,
        "source_url": "https://www.codewars.com/kata/544675c6f971f7399a000e79",
    },
    {
        "title": "Убрать восклицательные знаки",
        "statement": make_statement(
            "Убрать восклицательные знаки",
            "Дана строка `s`. Верните новую строку, в которой удалены все "
            "символы `!`.",
            "Реализуйте функцию `remove_exclamation_marks(s)`, которая "
            "возвращает строку без восклицательных знаков.",
            '`remove_exclamation_marks("Hello World!")` → `Hello World`',
            [
                "удаляются все восклицательные знаки;",
                "остальные символы сохраняются;",
                "строка без знаков возвращается без изменений.",
            ],
        ),
        "input_format": "`s` — строка.",
        "output_format": "Строка без символов `!`.",
        "entry_point": "remove_exclamation_marks",
        "starter_code": (
            "def remove_exclamation_marks(s):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'remove_exclamation_marks("Hello World!")',
        "cases": [
            (["Hello World!"], "Hello World"),
            (["Hello World!!!"], "Hello World"),
            (["Hi! Hello!"], "Hi Hello"),
            ([""], ""),
            (["!"], ""),
            (["No marks"], "No marks"),
        ],
        "solver": remove_exclamation_marks,
        "source_url": "https://www.codewars.com/kata/57a0885cbb9944e24c00008e",
    },
    {
        "title": "Иголка в стоге сена",
        "statement": make_statement(
            "Иголка в стоге сена",
            "Дан список строк `haystack`, в котором ровно один элемент равен "
            "`needle`. Верните строку `found the needle at position N`, где "
            "`N` — индекс иголки, начиная с нуля.",
            "Реализуйте функцию `find_needle(haystack)`, которая возвращает "
            "найденную позицию.",
            '`find_needle(["3", "123124234", "needle", "world", "hay"])` '
            "→ `found the needle at position 2`",
            [
                "индексация начинается с нуля;",
                "функция возвращает строку, а не число;",
                "иголка может находиться в любом месте списка.",
            ],
        ),
        "input_format": "`haystack` — список строк, содержащий ровно одну `needle`.",
        "output_format": "Строка `found the needle at position N`.",
        "entry_point": "find_needle",
        "starter_code": (
            "def find_needle(haystack):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'find_needle(["3", "123124234", "needle", "world", "hay"])',
        "cases": [
            (
                [["3", "123124234", "needle", "world", "hay"]],
                "found the needle at position 2",
            ),
            (
                [["hay", "junk", "moreJunk", "needle", "randomJunk"]],
                "found the needle at position 3",
            ),
            ([["needle"]], "found the needle at position 0"),
            (
                [["a", "b", "c", "needle"]],
                "found the needle at position 3",
            ),
            (
                [[
                    "283497238987234", "a dog", "a cat", "some random junk",
                    "a piece of hay", "needle",
                ]],
                "found the needle at position 5",
            ),
            ([["x", "needle", "y"]], "found the needle at position 1"),
        ],
        "solver": find_needle,
        "source_url": "https://www.codewars.com/kata/56676e8fabd2d1ff3000000c",
    },
    {
        "title": "Что находится между?",
        "statement": make_statement(
            "Что находится между?",
            "Даны два целых числа `a` и `b`, причём `a <= b`. Верните список "
            "всех целых чисел от `a` до `b` включительно.",
            "Реализуйте функцию `between(a, b)`, которая возвращает список "
            "чисел.",
            "`between(1, 4)` → `[1, 2, 3, 4]`",
            [
                "оба конца диапазона включаются;",
                "поддерживаются отрицательные числа;",
                "если `a == b`, возвращается список из одного числа.",
            ],
        ),
        "input_format": "`a` и `b` — целые числа, `a <= b`.",
        "output_format": "Список всех целых чисел от `a` до `b` включительно.",
        "entry_point": "between",
        "starter_code": (
            "def between(a, b):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "between(1, 4)",
        "cases": [
            ([1, 4], [1, 2, 3, 4]),
            ([-2, 2], [-2, -1, 0, 1, 2]),
            ([3, 3], [3]),
            ([0, 5], [0, 1, 2, 3, 4, 5]),
            ([-3, -1], [-3, -2, -1]),
            ([10, 12], [10, 11, 12]),
        ],
        "solver": between,
        "source_url": "https://www.codewars.com/kata/55ecd718f46fba02e5000029",
    },
    {
        "title": "Поддельный двоичный код",
        "statement": make_statement(
            "Поддельный двоичный код",
            "Дана строка цифр `s`. Замените каждую цифру, меньшую 5, на `0`, а "
            "каждую цифру от 5 и больше — на `1`. Верните получившуюся "
            "строку.",
            "Реализуйте функцию `fake_bin(s)`, которая возвращает двоичную "
            "строку.",
            '`fake_bin("45385593107843568")` → `01011110001100111`',
            [
                "каждая цифра заменяется ровно одним символом;",
                "порядок символов сохраняется;",
                "пустая строка даёт пустую строку.",
            ],
        ),
        "input_format": "`s` — строка цифр от `0` до `9`.",
        "output_format": "Строка из символов `0` и `1` той же длины.",
        "entry_point": "fake_bin",
        "starter_code": (
            "def fake_bin(s):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'fake_bin("45385593107843568")',
        "cases": [
            (["45385593107843568"], "01011110001100111"),
            (["509321967506747"], "101000111101101"),
            (
                ["366058562030849490134388085"],
                "011011110000101010000011011",
            ),
            (["15889923"], "01111100"),
            (["800857321"], "100111000"),
            ([""], ""),
        ],
        "solver": fake_bin,
        "source_url": "https://www.codewars.com/kata/57eae65a4321032ce000002d",
    },
    {
        "title": "Оценка в классном журнале",
        "statement": make_statement(
            "Оценка в классном журнале",
            "Даны три оценки `s1`, `s2` и `s3` — целые числа от 0 до 100. "
            "Найдите их среднее арифметическое и верните букву: `A` при "
            "среднем 90 и выше, `B` — от 80 до 90, `C` — от 70 до 80, `D` — "
            "от 60 до 70, `F` — ниже 60. Верхняя граница в диапазон не входит.",
            "Реализуйте функцию `get_grade(s1, s2, s3)`, которая возвращает "
            "одну заглавную букву.",
            "`get_grade(95, 90, 93)` → `A`",
            [
                "учитываются все три оценки;",
                "границы диапазонов относятся к более высокой оценке;",
                "возвращается ровно одна заглавная буква.",
            ],
        ),
        "input_format": "`s1`, `s2`, `s3` — целые числа от 0 до 100.",
        "output_format": "Одна заглавная буква: `A`, `B`, `C`, `D` или `F`.",
        "entry_point": "get_grade",
        "starter_code": (
            "def get_grade(s1, s2, s3):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "get_grade(95, 90, 93)",
        "cases": [
            ([95, 90, 93], "A"),
            ([70, 70, 100], "B"),
            ([70, 70, 70], "C"),
            ([65, 70, 59], "D"),
            ([44, 55, 52], "F"),
            ([90, 80, 70], "B"),
        ],
        "solver": get_grade,
        "source_url": "https://www.codewars.com/kata/55cbd4ba903825f7970000f5",
    },
    {
        "title": "Делится ли n на x и y?",
        "statement": make_statement(
            "Делится ли n на x и y?",
            "Даны три целых положительных числа `n`, `x` и `y`. Верните "
            "`True`, если `n` делится без остатка и на `x`, и на `y`, иначе "
            "верните `False`.",
            "Реализуйте функцию `is_divisible(n, x, y)`, которая возвращает "
            "логическое значение.",
            "`is_divisible(12, 3, 4)` → `True`",
            [
                "проверяются оба делителя;",
                "возвращается логическое значение;",
                "если хотя бы одно условие не выполнено, результат `False`.",
            ],
        ),
        "input_format": "`n`, `x`, `y` — целые положительные числа.",
        "output_format": "`True`, если `n` делится на `x` и на `y`, иначе `False`.",
        "entry_point": "is_divisible",
        "starter_code": (
            "def is_divisible(n, x, y):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "is_divisible(12, 3, 4)",
        "cases": [
            ([12, 3, 4], True),
            ([3, 3, 4], False),
            ([8, 3, 4], False),
            ([48, 3, 4], True),
            ([100, 5, 3], False),
            ([10, 2, 5], True),
        ],
        "solver": is_divisible,
        "source_url": "https://www.codewars.com/kata/5545f109004975ea66000086",
    },
    {
        "title": "Удвоить целое число",
        "statement": make_statement(
            "Удвоить целое число",
            "Дано целое число `i`. Верните число, которое вдвое больше "
            "исходного.",
            "Реализуйте функцию `double_integer(i)`, которая возвращает "
            "удвоенное число.",
            "`double_integer(2)` → `4`",
            [
                "функция возвращает число, а не печатает его;",
                "обрабатываются положительные числа, отрицательные и ноль;",
                "знак числа сохраняется.",
            ],
        ),
        "input_format": "`i` — целое число.",
        "output_format": "Целое число, равное `i * 2`.",
        "entry_point": "double_integer",
        "starter_code": (
            "def double_integer(i):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "double_integer(2)",
        "cases": [
            ([2], 4),
            ([-2], -4),
            ([0], 0),
            ([7], 14),
            ([-15], -30),
            ([100], 200),
        ],
        "solver": double_integer,
        "source_url": "https://www.codewars.com/kata/53ee5429ba190077850011d4",
    },
    {
        "title": "Гарантировать вопросительный знак",
        "statement": make_statement(
            "Гарантировать вопросительный знак",
            "Дана строка `s`. Верните строку, которая обязательно "
            "заканчивается на `?`: если знак уже стоит в конце, верните "
            "исходную строку, иначе добавьте `?`.",
            "Реализуйте функцию `ensure_question(s)`, которая возвращает "
            "строку с вопросительным знаком в конце.",
            '`ensure_question("Yes")` → `Yes?`',
            [
                "существующий вопросительный знак не дублируется;",
                "пустая строка превращается в `?`;",
                "остальные символы не меняются.",
            ],
        ),
        "input_format": "`s` — строка.",
        "output_format": "Строка, оканчивающаяся ровно одним `?`.",
        "entry_point": "ensure_question",
        "starter_code": (
            "def ensure_question(s):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'ensure_question("Yes")',
        "cases": [
            (["Yes"], "Yes?"),
            (["No?"], "No?"),
            ([""], "?"),
            (["What?"], "What?"),
            (["Hello"], "Hello?"),
            (["?"], "?"),
        ],
        "solver": ensure_question,
        "source_url": "https://www.codewars.com/kata/5866fc43395d9138a7000006",
    },
    {
        "title": "Столбы вдоль дороги",
        "statement": make_statement(
            "Столбы вдоль дороги",
            "Вдоль линии стоят `n` столбов. Расстояние между соседними "
            "столбами равно `dist` метров, а ширина каждого столба — `width` "
            "сантиметров. Верните расстояние в сантиметрах от первого столба "
            "до последнего: учитываются промежутки между столбами и ширина "
            "промежуточных столбов, но не ширина крайних. Если столб один, "
            "расстояние равно 0.",
            "Реализуйте функцию `pillars(n, dist, width)`, которая возвращает "
            "расстояние в сантиметрах.",
            "`pillars(1, 10, 10)` → `0`",
            [
                "расстояние переводится из метров в сантиметры;",
                "для одного столба возвращается 0;",
                "ширина крайних столбов не учитывается.",
            ],
        ),
        "input_format": (
            "`n` — количество столбов; `dist` — расстояние между соседними "
            "столбами в метрах; `width` — ширина столба в сантиметрах."
        ),
        "output_format": "Целое число — расстояние в сантиметрах.",
        "entry_point": "pillars",
        "starter_code": (
            "def pillars(n, dist, width):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "pillars(1, 10, 10)",
        "cases": [
            ([1, 10, 10], 0),
            ([2, 20, 25], 2000),
            ([11, 15, 30], 15270),
            ([3, 10, 10], 2010),
            ([5, 20, 15], 8045),
            ([10, 5, 20], 4660),
        ],
        "solver": pillars,
        "source_url": "https://www.codewars.com/kata/5bb0c58f484fcd170700063d",
    },
    {
        "title": "Стоимость аренды автомобиля",
        "statement": make_statement(
            "Стоимость аренды автомобиля",
            "Аренда автомобиля стоит 40 долларов за каждый день. Если аренда "
            "длится 7 дней или больше, предоставляется скидка 50 долларов. "
            "Если аренда длится от 3 до 6 дней, скидка составляет 20 долларов. "
            "Скидки не складываются. Верните итоговую стоимость аренды на `d` "
            "дней.",
            "Реализуйте функцию `rental_car_cost(d)`, которая возвращает "
            "стоимость в долларах.",
            "`rental_car_cost(1)` → `40`",
            [
                "базовая стоимость — 40 долларов за день;",
                "скидка 50 применяется при 7 днях и более;",
                "скидка 20 применяется при 3–6 днях.",
            ],
        ),
        "input_format": "`d` — целое положительное число дней.",
        "output_format": "Целое число — итоговая стоимость аренды.",
        "entry_point": "rental_car_cost",
        "starter_code": (
            "def rental_car_cost(d):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "rental_car_cost(1)",
        "cases": [
            ([1], 40),
            ([2], 80),
            ([3], 100),
            ([4], 140),
            ([7], 230),
            ([9], 310),
        ],
        "solver": rental_car_cost,
        "source_url": "https://www.codewars.com/kata/568d0dd208ee69389d000016",
    },
    {
        "title": "Счёт по X",
        "statement": make_statement(
            "Счёт по X",
            "Даны целые положительные числа `x` и `n`. Верните список из `n` "
            "чисел: `x`, `2x`, `3x`, …, `nx`.",
            "Реализуйте функцию `count_by(x, n)`, которая возвращает список "
            "кратных чисел.",
            "`count_by(1, 10)` → `[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]`",
            [
                "первое число равно `x`;",
                "последнее число равно `n * x`;",
                "длина списка равна `n`.",
            ],
        ),
        "input_format": "`x` и `n` — целые положительные числа.",
        "output_format": "Список из `n` чисел, кратных `x`.",
        "entry_point": "count_by",
        "starter_code": (
            "def count_by(x, n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "count_by(1, 10)",
        "cases": [
            ([1, 10], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
            ([2, 5], [2, 4, 6, 8, 10]),
            ([3, 7], [3, 6, 9, 12, 15, 18, 21]),
            ([50, 5], [50, 100, 150, 200, 250]),
            ([7, 3], [7, 14, 21]),
            ([10, 1], [10]),
        ],
        "solver": count_by,
        "source_url": "https://www.codewars.com/kata/5513795bd3fafb56c200049e",
    },
    {
        "title": "Убрать первый и последний элементы, часть 2",
        "statement": make_statement(
            "Убрать первый и последний элементы, часть 2",
            "Дана строка `arr` с последовательностями символов, разделёнными "
            "запятыми. Верните новую строку из всех последовательностей, кроме "
            "первой и последней, разделённых пробелами. Если последовательностей "
            "меньше трёх или строка пуста, верните пустую строку.",
            "Реализуйте функцию `array(arr)`, которая возвращает новую строку.",
            '`array("1,2,3")` → `2`',
            [
                "первая и последняя последовательности удаляются;",
                "средние последовательности соединяются одним пробелом;",
                "для двух и менее элементов возвращается пустая строка.",
            ],
        ),
        "input_format": "`arr` — строка последовательностей, разделённых запятыми.",
        "output_format": "Строка из средних последовательностей или пустая строка.",
        "entry_point": "array",
        "starter_code": (
            "def array(arr):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'array("1,2,3")',
        "cases": [
            (["1,2,3"], "2"),
            (["1,2,3,4"], "2 3"),
            (["1,2,3,4,5"], "2 3 4"),
            ([""], ""),
            (["1"], ""),
            (["1,2"], ""),
        ],
        "solver": array,
        "source_url": "https://www.codewars.com/kata/570597e258b58f6edc00230d",
    },
    {
        "title": "Шаблоны строк: исправление ошибки №5",
        "statement": make_statement(
            "Шаблоны строк: исправление ошибки №5",
            "Функция должна принимать любое количество строк и собирать из них "
            "фразу по шаблону: `I like `, затем все строки через запятую и "
            "пробел, затем `!`. Исправьте реализацию, чтобы шаблон работал для "
            "любого количества аргументов, включая ноль.",
            "Реализуйте функцию `build_string(*args)`, которая возвращает "
            "готовую фразу.",
            '`build_string("Cheese", "Milk", "Chocolate")` '
            "→ `I like Cheese, Milk, Chocolate!`",
            [
                "работает с любым числом аргументов;",
                "между строками ставится запятая и пробел;",
                "фраза заканчивается восклицательным знаком.",
            ],
        ),
        "input_format": "`*args` — произвольное количество строк.",
        "output_format": "Строка вида `I like …!`.",
        "entry_point": "build_string",
        "starter_code": (
            "def build_string(*args):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'build_string("Cheese", "Milk", "Chocolate")',
        "cases": [
            (
                ["Cheese", "Milk", "Chocolate"],
                "I like Cheese, Milk, Chocolate!",
            ),
            (["Cheese", "Milk"], "I like Cheese, Milk!"),
            (["Chocolate"], "I like Chocolate!"),
            ([], "I like !"),
            (
                ["Ham", "Eggs", "Bacon", "Toast"],
                "I like Ham, Eggs, Bacon, Toast!",
            ),
            (["A", "B"], "I like A, B!"),
        ],
        "solver": build_string,
        "source_url": "https://www.codewars.com/kata/55c90cad4b0fe31a7200001f",
    },
    {
        "title": "Символ по ASCII-коду",
        "statement": make_statement(
            "Символ по ASCII-коду",
            "Дан целый код `code` в диапазоне печатных ASCII-символов. Верните "
            "символ, соответствующий этому коду.",
            "Реализуйте функцию `get_char(code)`, которая возвращает символ.",
            "`get_char(65)` → `A`",
            [
                "возвращается ровно один символ;",
                "поддерживаются буквы, цифры и знаки;",
                "код 32 даёт пробел.",
            ],
        ),
        "input_format": "`code` — целое число в диапазоне печатных ASCII-кодов.",
        "output_format": "Строка из одного символа.",
        "entry_point": "get_char",
        "starter_code": (
            "def get_char(code):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "get_char(65)",
        "cases": [
            ([65], "A"),
            ([97], "a"),
            ([32], " "),
            ([48], "0"),
            ([122], "z"),
            ([126], "~"),
        ],
        "solver": get_char,
        "source_url": "https://www.codewars.com/kata/55ad04714f0b468e8200001c",
    },
    {
        "title": "Максимум и минимум списка",
        "statement": make_statement(
            "Максимум и минимум списка",
            "Дан непустой список чисел `numbers`. В оригинальном ката нужно "
            "написать две функции — `minimum` и `maximum`; в этой адаптации "
            "верните оба значения одним списком: сначала минимум, затем "
            "максимум.",
            "Реализуйте функцию `min_max(numbers)`, которая возвращает список "
            "`[минимум, максимум]`.",
            "`min_max([1, 2, 3, 4, 5])` → `[1, 5]`",
            [
                "возвращается список из двух чисел;",
                "минимум стоит первым, максимум вторым;",
                "список всегда непустой.",
            ],
        ),
        "input_format": "`numbers` — непустой список чисел.",
        "output_format": "Список из двух чисел: `[минимум, максимум]`.",
        "entry_point": "min_max",
        "starter_code": (
            "def min_max(numbers):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "min_max([1, 2, 3, 4, 5])",
        "cases": [
            ([[1, 2, 3, 4, 5]], [1, 5]),
            ([[2334454, 5]], [5, 2334454]),
            ([[1]], [1, 1]),
            ([[-5, -1, -10]], [-10, -1]),
            ([[0, 42, -7]], [-7, 42]),
            ([[7, 7, 7]], [7, 7]),
        ],
        "solver": min_max,
        "source_url": "https://www.codewars.com/kata/577a98a6ae28071780000989",
    },
]


def build_tasks() -> tuple[list[dict[str, Any]], dict[str, Callable[[str], str]]]:
    expected_count = LAST_NUMBER - FIRST_NUMBER + 1
    if len(SPECS) != expected_count:
        raise ValueError(
            f"expected {expected_count} specs, got {len(SPECS)}"
        )

    entry_points = [spec["entry_point"] for spec in SPECS]
    if len(set(entry_points)) != len(entry_points):
        raise ValueError("duplicate entry points")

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
        if tests[0]["input"] != raw_args(spec["cases"][0][0]):
            raise ValueError(f"{spec['entry_point']}: sample is not first test")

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
