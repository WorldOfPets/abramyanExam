"""Build and validate twenty-five additional CodeWars 7 kyu function tasks.

Each task is a faithful adaptation of a real CodeWars kata: the student writes
a function that returns a value, and hidden tests call it with different
arguments. The runner compares the canonical JSON representation of the return
value with the expected one.

Run from the repository root::

    uv run python app/content/build_codewars_7kyu_more.py
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from typing import Any

BLOCK = "cw-7kyu"
BLOCK_TITLE = "7 kyu"
COURSE = "CodeWars"
LESSON = "7 kyu"
FIRST_NUMBER = 16
TASK_COUNT = 25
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


def call_text(entry_point: str, args: tuple[Any, ...]) -> str:
    rendered = ", ".join(
        json.dumps(value, ensure_ascii=False) for value in args
    )
    return f"{entry_point}({rendered})"


# ---------------------------------------------------------------------------
# Reference solutions
# ---------------------------------------------------------------------------


def disemvowel(s: str) -> str:
    return "".join(char for char in s if char.lower() not in "aeiou")


def to_jaden_case(string: str) -> str:
    return " ".join(word.capitalize() for word in string.split(" "))


def maskify(cc: str) -> str:
    if len(cc) <= 4:
        return cc
    return "#" * (len(cc) - 4) + cc[-4:]


def validate_pin(pin: str) -> bool:
    return len(pin) in (4, 6) and all("0" <= char <= "9" for char in pin)


def odd_or_even(arr: list[int]) -> str:
    return "even" if sum(arr) % 2 == 0 else "odd"


def open_or_senior(data: list[list[int]]) -> list[str]:
    return [
        "Senior" if age >= 55 and handicap > 7 else "Open"
        for age, handicap in data
    ]


def flatten_and_sort(array: list[list[int]]) -> list[int]:
    return sorted(number for row in array for number in row)


def sum_of_minimums(numbers: list[list[int]]) -> int:
    return sum(min(row) for row in numbers)


def max_multiple(divisor: int, bound: int) -> int:
    return bound - bound % divisor


def string_ends_with(string: str, ending: str) -> bool:
    return string.endswith(ending)


def DNA_strand(dna: str) -> str:
    return dna.translate(str.maketrans("ATCG", "TAGC"))


def reverse_words(text: str) -> str:
    return " ".join(word[::-1] for word in text.split(" "))


def min_value(values: list[int]) -> int:
    return int("".join(sorted({str(value) for value in values})))


def find_next_square(sq: int) -> int:
    root = math.isqrt(sq)
    if root * root != sq:
        return -1
    return (root + 1) ** 2


def printer_error(s: str) -> str:
    errors = sum(char not in "abcdefghijklm" for char in s)
    return f"{errors}/{len(s)}"


def binary_array_to_number(arr: list[int]) -> int:
    value = 0
    for bit in arr:
        value = value * 2 + bit
    return value


def number(bus_stops: list[list[int]]) -> int:
    return sum(on - off for on, off in bus_stops)


def alphabet_war(letters: str) -> str:
    left_power = {"w": 4, "p": 3, "b": 2, "s": 1}
    right_power = {"m": 4, "q": 3, "d": 2, "z": 1}
    left = sum(letters.count(char) * power for char, power in left_power.items())
    right = sum(
        letters.count(char) * power for char, power in right_power.items()
    )
    if left > right:
        return "Left side wins!"
    if right > left:
        return "Right side wins!"
    return "Let's fight again!"


def switcheroo(x: str) -> str:
    return x.translate(str.maketrans("ab", "ba"))


def sort_by_length(arr: list[str]) -> list[str]:
    return sorted(arr, key=len)


def row_sum_odd_numbers(n: int) -> int:
    return n**3


def factorial(n: int) -> int:
    result = 1
    for value in range(2, n + 1):
        result *= value
    return result


def get_sum(a: int, b: int) -> int:
    low, high = sorted((a, b))
    return (low + high) * (high - low + 1) // 2


def evaporator(content: float, evap_per_day: float, threshold: float) -> int:
    limit = content * threshold / 100
    days = 0
    while content >= limit:
        content *= (100 - evap_per_day) / 100
        days += 1
    return days


def remove_duplicate_words(s: str) -> str:
    seen: set[str] = set()
    result: list[str] = []
    for word in s.split(" "):
        if word not in seen:
            seen.add(word)
            result.append(word)
    return " ".join(result)


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------

SPECS: list[dict[str, Any]] = [
    {
        "title": "Тролли без гласных",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Тролли без гласных».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `s`. Верните новую строку, из которой удалены все "
            "гласные буквы `a`, `e`, `i`, `o`, `u` в любом регистре. "
            "Согласные, знаки препинания, пробелы и переводы строк сохраните "
            "без изменений.\n\n"
            "## Пример\n\n"
            '`disemvowel("This website is for losers LOL!")` → '
            '`"Ths wbst s fr lsrs LL!"`\n\n'
            "## Что проверяется\n\n"
            "Функция `disemvowel(s)` должна вернуть строку, а не вывести её. "
            "Проверяются верхний и нижний регистр, строка без гласных и "
            "строка, состоящая только из гласных."
        ),
        "input_format": "`s` — строка, возможно пустая; буквы латинские.",
        "output_format": "Строка без гласных букв.",
        "entry_point": "disemvowel",
        "starter_code": (
            "def disemvowel(s):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (("This website is for losers LOL!",), "Ths wbst s fr lsrs LL!"),
            (
                (
                    ("No offense but,\nYour writing is among the worst "
                    "I've ever read"),
                ),
                "N ffns bt,\nYr wrtng s mng th wrst 'v vr rd",
            ),
            (("What are you, a communist?",), "Wht r y,  cmmnst?"),
            (("AEIOUaeiou",), ""),
            (("Why?!",), "Why?!"),
            (("rhythm",), "rhythm"),
        ],
        "solver": disemvowel,
        "source_url": "https://www.codewars.com/kata/52fba66badcd10859f00097e",
    },
    {
        "title": "Стиль Джадена Смита",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Стиль Джадена Смита».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `string` из слов, разделённых пробелами. Сделайте "
            "первую букву каждого слова заглавной, а остальные буквы слова — "
            "строчными. Порядок слов и количество пробелов между ними "
            "сохраните.\n\n"
            "## Пример\n\n"
            '`to_jaden_case("How can mirrors be real if our eyes aren\'t '
            'real")` → `"How Can Mirrors Be Real If Our Eyes Aren\'t Real"`\n\n'
            "## Что проверяется\n\n"
            "Функция `to_jaden_case(string)` должна вернуть строку, а не "
            "напечатать её. Проверяются одно слово, несколько пробелов "
            "подряд и слова с апострофом."
        ),
        "input_format": "`string` — непустая строка из слов и пробелов.",
        "output_format": (
            "Строка, в которой каждое слово начинается с заглавной буквы."
        ),
        "entry_point": "to_jaden_case",
        "starter_code": (
            "def to_jaden_case(string):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (
                ("How can mirrors be real if our eyes aren't real",),
                "How Can Mirrors Be Real If Our Eyes Aren't Real",
            ),
            (("i want to be a programmer",), "I Want To Be A Programmer"),
            (("hello world",), "Hello World"),
            (("it's a beautiful day",), "It's A Beautiful Day"),
            (("  spaces  between  words",), "  Spaces  Between  Words"),
            (("a",), "A"),
        ],
        "solver": to_jaden_case,
        "source_url": "https://www.codewars.com/kata/5390bac347d09b7da40006f6",
    },
    {
        "title": "Маска кредитной карты",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Маска кредитной карты».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `cc`. Замените все символы, кроме четырёх "
            "последних, на `#`. Если в строке четыре символа или меньше, "
            "верните её без изменений.\n\n"
            "## Пример\n\n"
            '`maskify("4556364607935616")` → `"############5616"`\n\n'
            "## Что проверяется\n\n"
            "Функция `maskify(cc)` должна вернуть строку той же длины. "
            "Проверяются короткие строки, ровно четыре символа и строки с "
            "буквами."
        ),
        "input_format": "`cc` — строка, возможно пустая.",
        "output_format": (
            "Строка, в которой все символы кроме последних четырёх "
            "заменены на `#`."
        ),
        "entry_point": "maskify",
        "starter_code": (
            "def maskify(cc):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (("4556364607935616",), "############5616"),
            (("64607935616",), "#######5616"),
            (("Skippy",), "##ippy"),
            (("abcd",), "abcd"),
            (("123",), "123"),
            (("1234567",), "###4567"),
        ],
        "solver": maskify,
        "source_url": "https://www.codewars.com/kata/5412509bd436bd33920011bc",
    },
    {
        "title": "Проверка PIN-кода",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Проверка PIN-кода».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `pin`. Верните `True`, если она состоит ровно из 4 "
            "или ровно из 6 цифр `0`–`9`, и `False` в остальных случаях. "
            "Пробелы, буквы и другие символы недопустимы.\n\n"
            "## Пример\n\n"
            '`validate_pin("1234")` → `True`\n\n'
            "## Что проверяется\n\n"
            "Функция `validate_pin(pin)` должна вернуть логическое значение. "
            "Проверяются неверная длина, буквы, пробелы и пустая строка."
        ),
        "input_format": "`pin` — строка, возможно пустая.",
        "output_format": "Логическое значение `True` или `False`.",
        "entry_point": "validate_pin",
        "starter_code": (
            "def validate_pin(pin):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (("1234",), True),
            (("123456",), True),
            (("12345",), False),
            (("a234",), False),
            (("0000",), True),
            (("",), False),
        ],
        "solver": validate_pin,
        "source_url": "https://www.codewars.com/kata/55f8a9c06c018a0d6e000132",
    },
    {
        "title": "Чётная или нечётная сумма",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Чётная или нечётная сумма».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список целых чисел `arr`. Найдите сумму элементов. Верните "
            'строку `"even"`, если сумма чётная, и `"odd"`, если нечётная. '
            "Сумма пустого списка равна 0.\n\n"
            "## Пример\n\n"
            '`odd_or_even([0, 1, 2])` → `"odd"`\n\n'
            "## Что проверяется\n\n"
            "Функция `odd_or_even(arr)` должна вернуть строку `even` или "
            "`odd`. Проверяются пустой список, отрицательные числа и ноль."
        ),
        "input_format": "`arr` — список целых чисел, возможно пустой.",
        "output_format": 'Строка `"even"` или `"odd"`.',
        "entry_point": "odd_or_even",
        "starter_code": (
            "def odd_or_even(arr):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (([0, 1, 2],), "odd"),
            (([],), "even"),
            (([2],), "even"),
            (([-1, -2],), "odd"),
            (([0, 1, 5],), "even"),
            (([1023, 1, 2],), "even"),
        ],
        "solver": odd_or_even,
        "source_url": "https://www.codewars.com/kata/5949481f86420f59480000e7",
    },
    {
        "title": "Категории новых членов",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Категории новых членов».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список пар `data`. Каждая пара — `[age, handicap]`, где "
            "`age` — возраст, а `handicap` — уровень инвалидности. Верните "
            'список строк: `"Senior"`, если возраст не меньше 55 и handicap '
            'больше 7, иначе `"Open"`. Порядок пар сохраните.\n\n'
            "## Пример\n\n"
            "`open_or_senior([[18, 20], [45, 2], [61, 12]])` → "
            "`['Open', 'Open', 'Senior']`\n\n"
            "## Что проверяется\n\n"
            "Функция `open_or_senior(data)` должна вернуть новый список. "
            "Проверяются граничные значения 55 и 7, пустые пары не "
            "допускаются."
        ),
        "input_format": "`data` — список пар `[age, handicap]` из целых чисел.",
        "output_format": 'Список строк `"Senior"` и `"Open"`.',
        "entry_point": "open_or_senior",
        "starter_code": (
            "def open_or_senior(data):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (
                ([[18, 20], [45, 2], [61, 12], [37, 6], [21, 21], [78, 9]],),
                ["Open", "Open", "Senior", "Open", "Open", "Senior"],
            ),
            (
                ([[45, 12], [55, 21], [19, 20]],),
                ["Open", "Senior", "Open"],
            ),
            (([[55, 7]],), ["Open"]),
            (([[55, 8]],), ["Senior"]),
            (([[54, 20]],), ["Open"]),
            (([[60, 7]],), ["Open"]),
        ],
        "solver": open_or_senior,
        "source_url": "https://www.codewars.com/kata/5502c9e7b3216ec63c0001aa",
    },
    {
        "title": "Развернуть и отсортировать",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Развернуть и отсортировать».\n\n"
            "## Что нужно сделать\n\n"
            "Дан двумерный список `array`. Разверните его в один список и "
            "отсортируйте числа по возрастанию. Вложенные списки могут быть "
            "пустыми.\n\n"
            "## Пример\n\n"
            "`flatten_and_sort([[3, 2, 1], [4, 6, 5], [9, 7, 8]])` → "
            "`[1, 2, 3, 4, 5, 6, 7, 8, 9]`\n\n"
            "## Что проверяется\n\n"
            "Функция `flatten_and_sort(array)` должна вернуть новый "
            "одномерный список. Проверяются пустые вложенные списки, "
            "отрицательные числа и повторы."
        ),
        "input_format": "`array` — список списков целых чисел.",
        "output_format": "Отсортированный по возрастанию одномерный список.",
        "entry_point": "flatten_and_sort",
        "starter_code": (
            "def flatten_and_sort(array):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (
                ([[3, 2, 1], [4, 6, 5], [9, 7, 8]],),
                [1, 2, 3, 4, 5, 6, 7, 8, 9],
            ),
            (([[1, 3, 5], [2, 4, 6]],), [1, 2, 3, 4, 5, 6]),
            (([[]],), []),
            (([[7], [9], [8]],), [7, 8, 9]),
            (([[-3, -1], [-2, 0]],), [-3, -2, -1, 0]),
            (([[5, 5, 1], [1, 5]],), [1, 1, 5, 5, 5]),
        ],
        "solver": flatten_and_sort,
        "source_url": "https://www.codewars.com/kata/57ee99a16c8df7b02d00045f",
    },
    {
        "title": "Сумма минимумов",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Сумма минимумов».\n\n"
            "## Что нужно сделать\n\n"
            "Дан двумерный список `numbers`. В каждой строке есть хотя бы "
            "одно число. Найдите минимум в каждой строке и верните сумму "
            "этих минимумов.\n\n"
            "## Пример\n\n"
            "`sum_of_minimums([[7, 9, 8, 6, 2], [6, 3, 5, 4, 3], "
            "[5, 8, 7, 4, 5]])` → `9`\n\n"
            "## Что проверяется\n\n"
            "Функция `sum_of_minimums(numbers)` должна вернуть целое число. "
            "Проверяются одна строка, отрицательные числа и нули."
        ),
        "input_format": "`numbers` — список непустых списков целых чисел.",
        "output_format": "Целое число — сумма минимумов строк.",
        "entry_point": "sum_of_minimums",
        "starter_code": (
            "def sum_of_minimums(numbers):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (
                ([[7, 9, 8, 6, 2], [6, 3, 5, 4, 3], [5, 8, 7, 4, 5]],),
                9,
            ),
            (([[1, 2, 3], [4, 5, 6]],), 5),
            (([[10]],), 10),
            (([[-1, -2, -3], [4, 5, 6]],), 1),
            (([[0, 100], [50, 0]],), 0),
            (([[8, 2], [9, 3], [5, 7]],), 10),
        ],
        "solver": sum_of_minimums,
        "source_url": "https://www.codewars.com/kata/5d5ee4c35162d9001af7d699",
    },
    {
        "title": "Наибольшее кратное",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Наибольшее кратное».\n\n"
            "## Что нужно сделать\n\n"
            "Даны целые числа `divisor` (`divisor > 0`) и `bound`. Верните "
            "наибольшее целое `N`, для которого `0 < N <= bound` и `N` "
            "делится на `divisor` без остатка. Если такого числа нет, "
            "верните 0.\n\n"
            "## Пример\n\n"
            "`max_multiple(2, 7)` → `6`\n\n"
            "## Что проверяется\n\n"
            "Функция `max_multiple(divisor, bound)` должна вернуть целое "
            "число. Проверяются `bound`, равный кратному, `bound` меньше "
            "делителя и большие значения."
        ),
        "input_format": "`divisor` и `bound` — целые числа, `divisor > 0`.",
        "output_format": "Наибольшее кратное или 0, если его нет.",
        "entry_point": "max_multiple",
        "starter_code": (
            "def max_multiple(divisor, bound):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            ((2, 7), 6),
            ((3, 10), 9),
            ((7, 17), 14),
            ((10, 50), 50),
            ((5, 4), 0),
            ((37, 100), 74),
        ],
        "solver": max_multiple,
        "source_url": "https://www.codewars.com/kata/5aba780a6a176b029800041c",
    },
    {
        "title": "Строка заканчивается на...?",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Строка заканчивается на...?».\n\n"
            "## Что нужно сделать\n\n"
            "Даны строки `string` и `ending`. Верните `True`, если `string` "
            "заканчивается на `ending`, и `False` иначе. Пустая строка "
            "`ending` является окончанием любой строки. Регистр важен.\n\n"
            "## Пример\n\n"
            '`string_ends_with("samurai", "ai")` → `True`\n\n'
            "## Что проверяется\n\n"
            "Функция `string_ends_with(string, ending)` должна вернуть "
            "логическое значение. Проверяются пустое окончание, окончание "
            "длиннее строки и несовпадение регистра."
        ),
        "input_format": "`string` и `ending` — строки, возможно пустые.",
        "output_format": "Логическое значение `True` или `False`.",
        "entry_point": "string_ends_with",
        "starter_code": (
            "def string_ends_with(string, ending):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (("samurai", "ai"), True),
            (("Hello", "hello"), False),
            (("ninja", "ja"), True),
            (("sensei", ""), True),
            (("", "a"), False),
            (("abc", "abcd"), False),
        ],
        "solver": string_ends_with,
        "source_url": "https://www.codewars.com/kata/51f2d1cafc9c0f745c00037d",
    },
    {
        "title": "Комплементарная ДНК",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Комплементарная ДНК».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `dna` из заглавных букв `A`, `T`, `C`, `G`. "
            "Верните комплементарную цепь по правилам `A → T`, `T → A`, "
            "`C → G`, `G → C`. Порядок букв сохраните.\n\n"
            "## Пример\n\n"
            '`DNA_strand("ATTGC")` → `"TAACG"`\n\n'
            "## Что проверяется\n\n"
            "Функция `DNA_strand(dna)` должна вернуть строку той же длины. "
            "Проверяются все четыре буквы, короткие цепочки и повторяющиеся "
            "буквы."
        ),
        "input_format": "`dna` — строка из букв `A`, `T`, `C`, `G`.",
        "output_format": "Комплементарная строка из тех же по длине букв.",
        "entry_point": "DNA_strand",
        "starter_code": (
            "def DNA_strand(dna):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (("ATTGC",), "TAACG"),
            (("GTAT",), "CATA"),
            (("A",), "T"),
            (("CG",), "GC"),
            (("TTTT",), "AAAA"),
            (("ACGT",), "TGCA"),
        ],
        "solver": DNA_strand,
        "source_url": "https://www.codewars.com/kata/554e4a2f232cdd87d9000038",
    },
    {
        "title": "Слова наоборот",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Слова наоборот».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text`. Верните строку, в которой каждое слово "
            "записано в обратном порядке. Порядок слов и все пробелы между "
            "ними сохраните. Словом считается непустая последовательность "
            "символов между пробелами.\n\n"
            "## Пример\n\n"
            '`reverse_words("The quick brown fox jumps over the lazy dog.")` '
            '→ `"ehT kciuq nworb xof spmuj revo eht yzal .god"`\n\n'
            "## Что проверяется\n\n"
            "Функция `reverse_words(text)` должна вернуть строку. "
            "Проверяются несколько пробелов подряд, знаки препинания и "
            "пробелы по краям."
        ),
        "input_format": "`text` — строка, возможно пустая.",
        "output_format": "Строка с обратными словами и прежними пробелами.",
        "entry_point": "reverse_words",
        "starter_code": (
            "def reverse_words(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (
                ("The quick brown fox jumps over the lazy dog.",),
                "ehT kciuq nworb xof spmuj revo eht yzal .god",
            ),
            (("apple",), "elppa"),
            (("a b c d",), "a b c d"),
            (("double  spaced  words",), "elbuod  decaps  sdrow"),
            (("  leading and trailing  ",), "  gnidael dna gniliart  "),
            (("code!",), "!edoc"),
        ],
        "solver": reverse_words,
        "source_url": "https://www.codewars.com/kata/5259b20d6021e9e14c0010d4",
    },
    {
        "title": "Минимальное число из цифр",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Минимальное число из цифр».\n\n"
            "## Что нужно сделать\n\n"
            "Дан непустой список цифр `values` (целые от 0 до 9). Уберите "
            "повторяющиеся цифры, отсортируйте оставшиеся по возрастанию и "
            "склейте в одно целое число. Ведущие нули в числе "
            "отбрасываются.\n\n"
            "## Пример\n\n"
            "`min_value([1, 3, 1])` → `13`\n\n"
            "## Что проверяется\n\n"
            "Функция `min_value(values)` должна вернуть целое число. "
            "Проверяются повторяющиеся цифры, ноль и одна цифра."
        ),
        "input_format": "`values` — непустой список целых чисел от 0 до 9.",
        "output_format": "Минимальное число из уникальных цифр.",
        "entry_point": "min_value",
        "starter_code": (
            "def min_value(values):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (([1, 3, 1],), 13),
            (([4, 7, 5, 7],), 457),
            (([9, 2, 1, 4, 3],), 12349),
            (([0, 0, 0],), 0),
            (([1, 0, 9],), 19),
            (([5],), 5),
        ],
        "solver": min_value,
        "source_url": "https://www.codewars.com/kata/5ac6932b2f317b96980000ca",
    },
    {
        "title": "Следующий идеальный квадрат",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Следующий идеальный квадрат».\n\n"
            "## Что нужно сделать\n\n"
            "Дано неотрицательное целое число `sq`. Если `sq` является "
            "полным квадратом, верните следующий полный квадрат, то есть "
            "`(корень + 1)²`. Иначе верните `-1`.\n\n"
            "## Пример\n\n"
            "`find_next_square(121)` → `144`\n\n"
            "## Что проверяется\n\n"
            "Функция `find_next_square(sq)` должна вернуть целое число. "
            "Проверяются полные и неполные квадраты, а также большие "
            "значения."
        ),
        "input_format": "`sq` — неотрицательное целое число.",
        "output_format": "Следующий полный квадрат или `-1`.",
        "entry_point": "find_next_square",
        "starter_code": (
            "def find_next_square(sq):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            ((121,), 144),
            ((625,), 676),
            ((114,), -1),
            ((100,), 121),
            ((16,), 25),
            ((81,), 100),
        ],
        "solver": find_next_square,
        "source_url": "https://www.codewars.com/kata/56269eb78ad2e4ced1000013",
    },
    {
        "title": "Ошибки принтера",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Ошибки принтера».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `s` из строчных латинских букв. Буквы `a`–`m` "
            "считаются корректными, буквы `n`–`z` — ошибками. Верните "
            'строку вида `"ошибки/всего"`, где первое число — количество '
            "ошибок, а второе — длина строки.\n\n"
            "## Пример\n\n"
            '`printer_error("aaaxbbbbyyhwawiwjjjwwm")` → `"8/22"`\n\n'
            "## Что проверяется\n\n"
            "Функция `printer_error(s)` должна вернуть строку с дробью. "
            "Проверяются строка без ошибок, строка только из ошибок и один "
            "символ."
        ),
        "input_format": "`s` — непустая строка из строчных латинских букв.",
        "output_format": 'Строка вида `"ошибки/всего"`.',
        "entry_point": "printer_error",
        "starter_code": (
            "def printer_error(s):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (
                (
                    ("aaaaaaaaaaaaaaaabbbbbbbbbbbbbbbbbbmmmmmmmmmmmmmmmmmmm"
                    "xyz"),
                ),
                "3/56",
            ),
            (("abcdefghijklm",), "0/13"),
            (("nopqrstuvwxyz",), "13/13"),
            (("aaaxbbbbyyhwawiwjjjwwm",), "8/22"),
            (("m",), "0/1"),
            (("q",), "1/1"),
        ],
        "solver": printer_error,
        "source_url": "https://www.codewars.com/kata/56541980fa08ab47a0000040",
    },
    {
        "title": "Единицы и нули",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Единицы и нули».\n\n"
            "## Что нужно сделать\n\n"
            "Дан непустой список `arr` из нулей и единиц, который "
            "представляет двоичную запись числа (первый элемент — старший "
            "бит). Верните это число в десятичной системе.\n\n"
            "## Пример\n\n"
            "`binary_array_to_number([0, 0, 0, 1])` → `1`\n\n"
            "## Что проверяется\n\n"
            "Функция `binary_array_to_number(arr)` должна вернуть целое "
            "число. Проверяются один бит, все единицы и длинная двоичная "
            "запись."
        ),
        "input_format": "`arr` — непустой список из нулей и единиц.",
        "output_format": "Целое число в десятичной системе.",
        "entry_point": "binary_array_to_number",
        "starter_code": (
            "def binary_array_to_number(arr):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (([0, 0, 0, 1],), 1),
            (([0, 0, 1, 0],), 2),
            (([1, 1, 1, 1],), 15),
            (([1, 0, 1, 1],), 11),
            (([0],), 0),
            (([1, 0, 0, 0, 0, 0, 0, 0],), 128),
        ],
        "solver": binary_array_to_number,
        "source_url": "https://www.codewars.com/kata/578553c3a1b8d5c40300037c",
    },
    {
        "title": "Пассажиры автобуса",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Пассажиры автобуса».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список остановок `bus_stops`. Каждая остановка — пара "
            "`[вошли, вышли]`. Верните количество пассажиров в автобусе "
            "после последней остановки. На первой остановке пассажиры не "
            "выходят.\n\n"
            "## Пример\n\n"
            "`number([[10, 0], [3, 5], [5, 8]])` → `5`\n\n"
            "## Что проверяется\n\n"
            "Функция `number(bus_stops)` должна вернуть целое число. "
            "Проверяются одна остановка, пустой автобус в конце и несколько "
            "остановок."
        ),
        "input_format": "`bus_stops` — список пар `[вошли, вышли]`.",
        "output_format": "Целое число пассажиров после последней остановки.",
        "entry_point": "number",
        "starter_code": (
            "def number(bus_stops):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (([[10, 0], [3, 5], [5, 8]],), 5),
            (
                ([[3, 0], [9, 1], [4, 10], [12, 2], [6, 1], [7, 10]],),
                17,
            ),
            (([[0, 0]],), 0),
            (([[10, 0], [0, 10]],), 0),
            (([[1, 0]],), 1),
            (([[5, 0], [0, 5], [3, 0], [0, 3]],), 0),
        ],
        "solver": number,
        "source_url": "https://www.codewars.com/kata/5648b12ce68d9daa6b000099",
    },
    {
        "title": "Война алфавитов",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Война алфавитов».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `letters` из строчных латинских букв. Буквы левой "
            "стороны имеют силы: `w` — 4, `p` — 3, `b` — 2, `s` — 1. Буквы "
            "правой стороны: `m` — 4, `q` — 3, `d` — 2, `z` — 1. Остальные "
            "буквы не влияют на счёт. Сравните суммы и верните "
            '`"Left side wins!"`, `"Right side wins!"` или '
            '`"Let\'s fight again!"`, если силы равны.\n\n'
            "## Пример\n\n"
            '`alphabet_war("z")` → `"Right side wins!"`\n\n'
            "## Что проверяется\n\n"
            "Функция `alphabet_war(letters)` должна вернуть одну из трёх "
            "строк. Проверяются победа каждой стороны, равенство и строка "
            "без нужных букв."
        ),
        "input_format": "`letters` — строка из строчных латинских букв.",
        "output_format": "Строка с результатом битвы.",
        "entry_point": "alphabet_war",
        "starter_code": (
            "def alphabet_war(letters):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (("z",), "Right side wins!"),
            (("zdqmwpbs",), "Let's fight again!"),
            (("wq",), "Left side wins!"),
            (("zzzzs",), "Right side wins!"),
            (("c",), "Let's fight again!"),
            (("wwwwww",), "Left side wins!"),
        ],
        "solver": alphabet_war,
        "source_url": "https://www.codewars.com/kata/59377c53e66267c8f6000027",
    },
    {
        "title": "Переключатель a и b",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Переключатель a и b».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `x`, состоящая из букв `a`, `b` и `c`. Поменяйте "
            "местами `a` и `b` (`a → b`, `b → a`), а все `c` оставьте без "
            "изменений. Верните новую строку.\n\n"
            "## Пример\n\n"
            '`switcheroo("acb")` → `"bca"`\n\n'
            "## Что проверяется\n\n"
            "Функция `switcheroo(x)` должна вернуть строку той же длины. "
            "Проверяются только `a`, только `b`, только `c` и смешанные "
            "строки."
        ),
        "input_format": "`x` — строка из букв `a`, `b`, `c`.",
        "output_format": "Строка с заменёнными `a` и `b`.",
        "entry_point": "switcheroo",
        "starter_code": (
            "def switcheroo(x):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (("acb",), "bca"),
            (("abc",), "bac"),
            (("aaabccc",), "bbbaccc"),
            (("bbb",), "aaa"),
            (("ccc",), "ccc"),
            (("ab",), "ba"),
        ],
        "solver": switcheroo,
        "source_url": "https://www.codewars.com/kata/57f759bb664021a30300007d",
    },
    {
        "title": "Сортировка по длине строк",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Сортировка по длине строк».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список строк `arr`. Верните новый список, отсортированный "
            "по возрастанию длины строк. Строки одинаковой длины должны "
            "сохранить исходный относительный порядок.\n\n"
            "## Пример\n\n"
            "`sort_by_length(['Telescopes', 'Glasses', 'Eyes', 'Monocles'])` "
            "→ `['Eyes', 'Glasses', 'Monocles', 'Telescopes']`\n\n"
            "## Что проверяется\n\n"
            "Функция `sort_by_length(arr)` должна вернуть новый список. "
            "Проверяются строки одинаковой длины и одна строка."
        ),
        "input_format": "`arr` — список строк, возможно пустой.",
        "output_format": "Новый список строк, отсортированный по длине.",
        "entry_point": "sort_by_length",
        "starter_code": (
            "def sort_by_length(arr):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (
                (["Telescopes", "Glasses", "Eyes", "Monocles"],),
                ["Eyes", "Glasses", "Monocles", "Telescopes"],
            ),
            ((["beg", "life", "i", "to"],), ["i", "to", "beg", "life"]),
            ((["a", "b", "c"],), ["a", "b", "c"]),
            ((["aa", "b", "cc", "d"],), ["b", "d", "aa", "cc"]),
            ((["x"],), ["x"]),
            ((["same", "size"],), ["same", "size"]),
        ],
        "solver": sort_by_length,
        "source_url": "https://www.codewars.com/kata/57ea5b0b75ae11d1e800006c",
    },
    {
        "title": "Сумма нечётных чисел",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Сумма нечётных чисел».\n\n"
            "## Что нужно сделать\n\n"
            "Нечётные числа выложены треугольником: в первой строке `[1]`, "
            "во второй `[3, 5]`, в третьей `[7, 9, 11]` и так далее. Дано "
            "целое число `n` (`n >= 1`). Верните сумму чисел в n-й строке.\n\n"
            "## Пример\n\n"
            "`row_sum_odd_numbers(2)` → `8`\n\n"
            "## Что проверяется\n\n"
            "Функция `row_sum_odd_numbers(n)` должна вернуть целое число. "
            "Проверяются первая строка, несколько строк и большое `n`."
        ),
        "input_format": "`n` — целое число, `n >= 1`.",
        "output_format": "Сумма чисел n-й строки треугольника.",
        "entry_point": "row_sum_odd_numbers",
        "starter_code": (
            "def row_sum_odd_numbers(n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            ((2,), 8),
            ((3,), 27),
            ((4,), 64),
            ((6,), 216),
            ((8,), 512),
            ((10,), 1000),
        ],
        "solver": row_sum_odd_numbers,
        "source_url": "https://www.codewars.com/kata/55fd2d567d94ac3bc9000064",
    },
    {
        "title": "Факториал",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Факториал».\n\n"
            "## Что нужно сделать\n\n"
            "Дано целое число `n` от 0 до 12. Верните факториал `n!`. "
            "Напомним, что `0! = 1`.\n\n"
            "## Пример\n\n"
            "`factorial(5)` → `120`\n\n"
            "## Что проверяется\n\n"
            "Функция `factorial(n)` должна вернуть целое число. Проверяются "
            "ноль, единица и несколько больших значений."
        ),
        "input_format": "`n` — целое число от 0 до 12.",
        "output_format": "Целое число — факториал `n`.",
        "entry_point": "factorial",
        "starter_code": (
            "def factorial(n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            ((5,), 120),
            ((0,), 1),
            ((1,), 1),
            ((7,), 5040),
            ((9,), 362880),
            ((12,), 479001600),
        ],
        "solver": factorial,
        "source_url": "https://www.codewars.com/kata/54ff0d1f355cfd20e60001fc",
    },
    {
        "title": "Сумма чисел от A до B",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Сумма чисел от A до B».\n\n"
            "## Что нужно сделать\n\n"
            "Даны целые числа `a` и `b`. Верните сумму всех целых чисел от "
            "меньшего из них до большего включительно. Если `a` равно `b`, "
            "верните это число.\n\n"
            "## Пример\n\n"
            "`get_sum(1, 0)` → `1`\n\n"
            "## Что проверяется\n\n"
            "Функция `get_sum(a, b)` должна вернуть целое число. "
            "Проверяются обратный порядок аргументов, отрицательные числа и "
            "равные границы."
        ),
        "input_format": "`a` и `b` — целые числа.",
        "output_format": "Сумма всех целых чисел между границами включительно.",
        "entry_point": "get_sum",
        "starter_code": (
            "def get_sum(a, b):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            ((1, 0), 1),
            ((1, 2), 3),
            ((0, 1), 1),
            ((-1, 2), 2),
            ((-5, -1), -15),
            ((5, 5), 5),
        ],
        "solver": get_sum,
        "source_url": "https://www.codewars.com/kata/55f2b110f61eb01779000053",
    },
    {
        "title": "Испарение дезодоранта",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Испарение дезодоранта».\n\n"
            "## Что нужно сделать\n\n"
            "Дан начальный объём `content`, процент `evap_per_day`, который "
            "испаряется за день от текущего объёма, и порог `threshold` в "
            "процентах от начального объёма. Каждый день объём уменьшается "
            "на `evap_per_day` процентов от текущего значения. Верните номер "
            "дня, когда объём впервые станет строго меньше `threshold` "
            "процентов от начального.\n\n"
            "## Пример\n\n"
            "`evaporator(10, 10, 10)` → `22`\n\n"
            "## Что проверяется\n\n"
            "Функция `evaporator(content, evap_per_day, threshold)` должна "
            "вернуть целое число дней. Проверяются разные проценты испарения "
            "и пороги."
        ),
        "input_format": (
            "`content`, `evap_per_day`, `threshold` — положительные числа; "
            "`threshold` задан в процентах от начального объёма."
        ),
        "output_format": "Целое число дней до достижения порога.",
        "entry_point": "evaporator",
        "starter_code": (
            "def evaporator(content, evap_per_day, threshold):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            ((10, 10, 10), 22),
            ((10, 10, 5), 29),
            ((100, 5, 5), 59),
            ((10, 10, 4), 31),
            ((20, 5, 5), 59),
            ((100, 1, 1), 459),
        ],
        "solver": evaporator,
        "source_url": "https://www.codewars.com/kata/5506b230a11c0aeab3000c1f",
    },
    {
        "title": "Удалить повторяющиеся слова",
        "statement": (
            "По мотивам ката CodeWars 7 kyu «Удалить повторяющиеся слова».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `s` из слов, разделённых одним пробелом. Удалите "
            "повторные вхождения слов, оставив только первое. Верните "
            "оставшиеся слова через один пробел в исходном порядке. Регистр "
            "важен: `Hello` и `hello` — разные слова.\n\n"
            "## Пример\n\n"
            '`remove_duplicate_words("my cat is my cat fat")` → '
            '`"my cat is fat"`\n\n'
            "## Что проверяется\n\n"
            "Функция `remove_duplicate_words(s)` должна вернуть строку. "
            "Проверяются несколько повторов, одно слово и слова с разным "
            "регистром."
        ),
        "input_format": "`s` — строка из слов, разделённых пробелами.",
        "output_format": "Строка без повторных слов.",
        "entry_point": "remove_duplicate_words",
        "starter_code": (
            "def remove_duplicate_words(s):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "cases": [
            (
                (
                    ("alpha beta beta gamma gamma gamma delta alpha beta "
                    "beta gamma gamma gamma delta"),
                ),
                "alpha beta gamma delta",
            ),
            (("my cat is my cat fat",), "my cat is fat"),
            (("one one one",), "one"),
            (("a b a b c",), "a b c"),
            (("Hello hello Hello world",), "Hello hello world"),
            (("single",), "single"),
        ],
        "solver": remove_duplicate_words,
        "source_url": "https://www.codewars.com/kata/5b39e3772ae7545f650000fc",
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
                {
                    "input": raw_args(list(args)),
                    "output": canonical(expected),
                }
            )
        if len(tests) != TESTS_PER_TASK:
            raise ValueError(f"{task_id}: expected 6 tests")
        if len({test["input"] for test in tests}) != TESTS_PER_TASK:
            raise ValueError(f"{task_id}: duplicate test arguments")
        sample_args = spec["cases"][0][0]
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
            "sample_input": call_text(spec["entry_point"], sample_args),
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
    seen_entry_points: set[str] = set()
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
        if not task["entry_point"] or not task["entry_point"].isidentifier():
            errors.append(f"{task_id}: invalid entry_point")
        if task["entry_point"] in seen_entry_points:
            errors.append(f"{task_id}: duplicate entry_point")
        seen_entry_points.add(task["entry_point"])

        statement = task["statement"]
        if not statement.startswith("По мотивам ката CodeWars 7 kyu «"):
            errors.append(f"{task_id}: statement has the wrong preamble")
        for heading in (
            "## Что нужно сделать",
            "## Пример",
            "## Что проверяется",
        ):
            if heading not in statement:
                errors.append(f"{task_id}: statement misses {heading!r}")
        for field in (
            "title",
            "statement",
            "input_format",
            "output_format",
            "sample_input",
            "sample_output",
            "entry_point",
            "starter_code",
        ):
            if not task[field].strip():
                errors.append(f"{task_id}: empty {field}")
        if not task["source_url"].startswith(
            "https://www.codewars.com/kata/"
        ):
            errors.append(f"{task_id}: wrong source_url")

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
        if task["sample_input"] != call_text(
            task["entry_point"], tuple(json.loads(tests[0]["input"]))
        ):
            errors.append(f"{task_id}: sample_input is not tests[0]")

    if errors:
        raise SystemExit("Validation failed:\n" + "\n".join(errors))

    print(f"Validated {len(tasks)} tasks and {test_count} tests.")
    print(f"  {BLOCK}: {len(tasks)} tasks, {test_count} tests - OK")
    print(f"  unique ids: {len(set(actual_ids))}")
    print(f"  unique entry points: {len(seen_entry_points)}")
    print(f"  unique test argument lists: {len(seen_inputs)}")
    print("Every sample and test output matches its reference solver.")


def main() -> None:
    tasks, solvers = build_tasks()
    validate_pack(tasks, solvers)


if __name__ == "__main__":
    main()
