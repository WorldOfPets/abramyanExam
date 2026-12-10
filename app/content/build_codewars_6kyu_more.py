"""Build the third part of the CodeWars 6 kyu task pack.

Twenty-five more real CodeWars 6 kyu katas adapted to the same function-return
harness as ``build_codewars_6kyu.py``. The module never writes files: it returns
task dictionaries and reference solvers so the main pack builder can merge them.

Run a quick self-check:
    uv run python app/content/build_codewars_6kyu_more.py
"""

from __future__ import annotations

import ast
import json
import re
import string
from collections.abc import Callable
from typing import Any

BLOCK = "cw-6kyu"
BLOCK_TITLE = "6 kyu"
LESSON = "6 kyu"
FIRST_NUMBER = 11
TASK_COUNT = 25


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


def _parse_call(call: str, entry_point: str) -> list[Any]:
    """Return the literal arguments of a real sample call such as f([1, 2])."""
    node = ast.parse(call, mode="eval").body
    if not isinstance(node, ast.Call):
        raise TypeError(f"sample is not a call: {call}")
    if not isinstance(node.func, ast.Name) or node.func.id != entry_point:
        raise ValueError(f"sample calls the wrong function: {call}")
    if node.keywords:
        raise ValueError(f"sample uses keyword arguments: {call}")
    return [ast.literal_eval(argument) for argument in node.args]


# ---------------------------------------------------------------------------
# Reference solutions
# ---------------------------------------------------------------------------


def multiples_of_3_or_5(number: int) -> int:
    return sum(i for i in range(number) if i % 3 == 0 or i % 5 == 0)


def find_uniq(arr: list[float]) -> float:
    a, b, c = arr[:3]
    common = a if (a == b or a == c) else b
    return next(item for item in arr if item != common)


def spin_words(sentence: str) -> str:
    return " ".join(
        word[::-1] if len(word) >= 5 else word for word in sentence.split(" ")
    )


def break_camel_case(text: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", " ", text)


def wave(people: str) -> list[str]:
    return [
        people[:index] + character.upper() + people[index + 1 :]
        for index, character in enumerate(people)
        if character != " "
    ]


def longest_consec(strarr: list[str], k: int) -> str:
    if not strarr or k <= 0 or k > len(strarr):
        return ""
    best = max(
        range(len(strarr) - k + 1),
        key=lambda index: len("".join(strarr[index : index + k])),
    )
    return "".join(strarr[best : best + k])


def two_sum(numbers: list[int], target: int) -> list[int]:
    seen: dict[int, int] = {}
    for index, number in enumerate(numbers):
        if target - number in seen:
            return [seen[target - number], index]
        seen[number] = index
    return []


def find_even_index(arr: list[int]) -> int:
    total = sum(arr)
    left = 0
    for index, number in enumerate(arr):
        if left == total - left - number:
            return index
        left += number
    return -1


ROMAN = [
    (1000, "M"),
    (900, "CM"),
    (500, "D"),
    (400, "CD"),
    (100, "C"),
    (90, "XC"),
    (50, "L"),
    (40, "XL"),
    (10, "X"),
    (9, "IX"),
    (5, "V"),
    (4, "IV"),
    (1, "I"),
]

ROMAN_VALUES = {
    "I": 1,
    "V": 5,
    "X": 10,
    "L": 50,
    "C": 100,
    "D": 500,
    "M": 1000,
}


def roman_encode(number: int) -> str:
    parts: list[str] = []
    for value, symbol in ROMAN:
        while number >= value:
            parts.append(symbol)
            number -= value
    return "".join(parts)


def roman_decode(roman: str) -> int:
    total = 0
    for index, character in enumerate(roman):
        value = ROMAN_VALUES[character]
        if index + 1 < len(roman) and ROMAN_VALUES[roman[index + 1]] > value:
            total -= value
        else:
            total += value
    return total


def order(sentence: str) -> str:
    if not sentence:
        return ""
    return " ".join(
        sorted(sentence.split(), key=lambda word: int(re.search(r"\d", word).group()))
    )


def encrypt_this(text: str) -> str:
    encrypted: list[str] = []
    for word in text.split(" "):
        if not word:
            encrypted.append("")
            continue
        head = str(ord(word[0]))
        if len(word) == 1:
            encrypted.append(head)
        elif len(word) == 2:
            encrypted.append(head + word[1])
        else:
            encrypted.append(head + word[-1] + word[2:-1] + word[1])
    return " ".join(encrypted)


MORSE = {
    "A": ".-",
    "B": "-...",
    "C": "-.-.",
    "D": "-..",
    "E": ".",
    "F": "..-.",
    "G": "--.",
    "H": "....",
    "I": "..",
    "J": ".---",
    "K": "-.-",
    "L": ".-..",
    "M": "--",
    "N": "-.",
    "O": "---",
    "P": ".--.",
    "Q": "--.-",
    "R": ".-.",
    "S": "...",
    "T": "-",
    "U": "..-",
    "V": "...-",
    "W": ".--",
    "X": "-..-",
    "Y": "-.--",
    "Z": "--..",
    "0": "-----",
    "1": ".----",
    "2": "..---",
    "3": "...--",
    "4": "....-",
    "5": ".....",
    "6": "-....",
    "7": "--...",
    "8": "---..",
    "9": "----.",
}

MORSE_REVERSE = {code: letter for letter, code in MORSE.items()}


def decode_morse(code: str) -> str:
    code = code.strip()
    if not code:
        return ""
    words: list[str] = []
    for word in code.split("   "):
        words.append(
            "".join(MORSE_REVERSE.get(letter, "") for letter in word.split(" "))
        )
    return " ".join(words)


def dig_pow(n: int, p: int) -> int:
    total = sum(int(digit) ** (p + index) for index, digit in enumerate(str(n)))
    return total // n if total % n == 0 else -1


def valid_braces(braces: str) -> bool:
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[str] = []
    for character in braces:
        if character in "([{":
            stack.append(character)
        elif character in pairs:
            if not stack or stack.pop() != pairs[character]:
                return False
        else:
            return False
    return not stack


def data_reverse(data: list[int]) -> list[int]:
    chunks = [data[index : index + 8] for index in range(0, len(data), 8)]
    return [bit for chunk in reversed(chunks) for bit in chunk]


def tower_builder(n_floors: int) -> list[str]:
    return [
        " " * (n_floors - index - 1)
        + "*" * (2 * index + 1)
        + " " * (n_floors - index - 1)
        for index in range(n_floors)
    ]


def delete_nth(order: list[int], max_e: int) -> list[int]:
    counts: dict[int, int] = {}
    kept: list[int] = []
    for item in order:
        if counts.get(item, 0) < max_e:
            kept.append(item)
            counts[item] = counts.get(item, 0) + 1
    return kept


def count_chars(string: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for character in string:
        counts[character] = counts.get(character, 0) + 1
    return counts


def sort_odd(array: list[int]) -> list[int]:
    odds = iter(sorted(number for number in array if number % 2))
    return [next(odds) if number % 2 else number for number in array]


def find_outlier(integers: list[int]) -> int:
    first = [number % 2 for number in integers[:3]]
    odd_majority = first.count(1) > 1
    for number in integers:
        if (number % 2 == 1) != odd_majority:
            return number
    return integers[0]


def in_array(array1: list[str], array2: list[str]) -> list[str]:
    return sorted(
        {word for word in array1 if any(word in item for item in array2)}
    )


def is_pangram(s: str) -> bool:
    letters = {character for character in s.lower() if "a" <= character <= "z"}
    return letters == set(string.ascii_lowercase)


def title_case(title: str, minor_words: str = "") -> str:
    minor = set(minor_words.lower().split())
    words = title.lower().split()
    return " ".join(
        word if index > 0 and word in minor else word.capitalize()
        for index, word in enumerate(words)
    )


def count_smileys(arr: list[str]) -> int:
    return sum(
        1 for face in arr if re.fullmatch(r"[:;][-~]?[)D]", face)
    )


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------

SPECS: list[dict[str, Any]] = [
    {
        "title": "Кратные 3 или 5",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Кратные 3 или 5».\n\n"
            "Функция `multiples_of_3_or_5(number)` получает целое число и "
            "возвращает сумму всех натуральных чисел, которые строго меньше "
            "`number` и кратны 3 или 5.\n\n"
            "## Что нужно сделать\n\n"
            "Просуммируйте числа `1, 2, ..., number - 1`, делящиеся на 3 или "
            "на 5 без остатка. Если число делится и на 3, и на 5, оно "
            "учитывается ровно один раз. Для `number <= 0` верните 0.\n\n"
            "## Пример\n\n"
            "```python\n"
            "multiples_of_3_or_5(10)\n"
            "# 23\n"
            "```\n\n"
            "Подходящие числа: 3, 5, 6 и 9; их сумма равна 23.\n\n"
            "## Что проверяется\n\n"
            "- границы 0 и 1;\n"
            "- числа, кратные и 3, и 5 одновременно;\n"
            "- небольшое и большое значение;\n"
            "- возврат целого числа, а не вывод в консоль."
        ),
        "input_format": "`number` — целое число, обычно неотрицательное.",
        "output_format": "Целое число — сумма подходящих чисел меньше `number`.",
        "entry_point": "multiples_of_3_or_5",
        "starter_code": (
            "def multiples_of_3_or_5(number):\n    # ваш код\n    pass\n"
        ),
        "sample_call": "multiples_of_3_or_5(10)",
        "cases": [
            ([10], 23),
            ([0], 0),
            ([1], 0),
            ([6], 8),
            ([20], 78),
            ([100], 2318),
        ],
        "solver": multiples_of_3_or_5,
    },
    {
        "title": "Найти уникальное число",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Найти уникальное число».\n\n"
            "Функция `find_uniq(arr)` получает список чисел, в котором все "
            "элементы одинаковы, кроме одного. Верните это уникальное число.\n\n"
            "## Что нужно сделать\n\n"
            "Найдите элемент, который отличается от остальных. В списке не "
            "меньше трёх элементов, и ровно один из них уникален. Числа могут "
            "быть целыми, дробными и отрицательными. Верните само значение, "
            "сохранив его тип.\n\n"
            "## Пример\n\n"
            "```python\n"
            "find_uniq([1, 1, 1, 2, 1, 1])\n"
            "# 2\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- уникальное число в начале, в середине и в конце;\n"
            "- отрицательные значения и ноль;\n"
            "- дробные числа;\n"
            "- возврат числа, а не вывод в консоль."
        ),
        "input_format": (
            "`arr` — список минимум из трёх чисел; все элементы, кроме одного, "
            "равны."
        ),
        "output_format": "Уникальное число из списка.",
        "entry_point": "find_uniq",
        "starter_code": "def find_uniq(arr):\n    # ваш код\n    pass\n",
        "sample_call": "find_uniq([1, 1, 1, 2, 1, 1])",
        "cases": [
            ([[1, 1, 1, 2, 1, 1]], 2),
            ([[0, 0, 0.55, 0, 0]], 0.55),
            ([[1, 1, 1, 0]], 0),
            ([[3, 3, 3, 3, 7]], 7),
            ([[-2, -2, -2, -2, -2, 3]], 3),
            ([[1.5, 1.5, 2.5]], 2.5),
        ],
        "solver": find_uniq,
    },
    {
        "title": "Переверни длинные слова",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Остановите вращение слов!».\n\n"
            "Функция `spin_words(sentence)` получает предложение и переворачивает "
            "каждое слово длиной пять символов или больше. Слова короче пяти "
            "символов остаются без изменений.\n\n"
            "## Что нужно сделать\n\n"
            "Разделите предложение по пробелам, обработайте каждое слово и "
            "снова соедините слова одним пробелом. Порядок слов сохраняется. "
            "Знаки препинания считаются частью слова и переворачиваются вместе "
            "с ним.\n\n"
            "## Пример\n\n"
            "```python\n"
            "spin_words('Hey fellow warriors')\n"
            "# 'Hey wollef sroirraw'\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- слова короче пяти символов;\n"
            "- слова ровно из пяти символов;\n"
            "- несколько длинных слов в предложении;\n"
            "- сохранение порядка слов;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": (
            "`sentence` — строка из слов, разделённых одиночными пробелами."
        ),
        "output_format": "Строка с перевёрнутыми длинными словами.",
        "entry_point": "spin_words",
        "starter_code": "def spin_words(sentence):\n    # ваш код\n    pass\n",
        "sample_call": "spin_words('Hey fellow warriors')",
        "cases": [
            (["Hey fellow warriors"], "Hey wollef sroirraw"),
            (["This is a test"], "This is a test"),
            (["This is another test"], "This is rehtona test"),
            (["Welcome"], "emocleW"),
            (
                ["You are almost to the last test"],
                "You are tsomla to the last test",
            ),
            (
                ["Seriously this is the last one"],
                "ylsuoireS this is the last one",
            ),
        ],
        "solver": spin_words,
    },
    {
        "title": "Разбить camelCase",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Разбить camelCase».\n\n"
            "Функция `break_camel_case(text)` получает строку в стиле camelCase "
            "и вставляет пробел перед каждой заглавной буквой.\n\n"
            "## Что нужно сделать\n\n"
            "Верните новую строку, в которой перед каждой заглавной буквой, "
            "кроме самой первой позиции, стоит пробел. Остальные символы и их "
            "порядок не меняются. Если заглавных букв нет, строка остаётся "
            "прежней. Входная строка начинается со строчной буквы.\n\n"
            "## Пример\n\n"
            "```python\n"
            "break_camel_case('camelCasingTest')\n"
            "# 'camel Casing Test'\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- одно слово без заглавных букв;\n"
            "- одна и несколько заглавных букв;\n"
            "- подряд идущие заглавные буквы;\n"
            "- сохранение длины текста без добавленных пробелов;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": (
            "`text` — строка из латинских букв, начинающаяся со строчной буквы."
        ),
        "output_format": "Строка с пробелами перед заглавными буквами.",
        "entry_point": "break_camel_case",
        "starter_code": "def break_camel_case(text):\n    # ваш код\n    pass\n",
        "sample_call": "break_camel_case('camelCasing')",
        "cases": [
            (["camelCasing"], "camel Casing"),
            (["identifier"], "identifier"),
            (["camelCasingTest"], "camel Casing Test"),
            (["breakCamelCase"], "break Camel Case"),
            (["aBcDeF"], "a Bc De F"),
            (["helloWorldAgain"], "hello World Again"),
        ],
        "solver": break_camel_case,
    },
    {
        "title": "Мексиканская волна",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Мексиканская волна».\n\n"
            "Функция `wave(people)` получает строку и возвращает список строк, "
            "каждая из которых изображает один момент «волны»: одна буква "
            "поднята, то есть переведена в верхний регистр, а остальные остаются "
            "строчными.\n\n"
            "## Что нужно сделать\n\n"
            "Пройдите по строке слева направо. Для каждой позиции, где стоит не "
            "пробел, создайте копию строки с заглавной буквой в этой позиции. "
            "Пробелы не участвуют в волне, но сохраняются на своих местах. "
            "Длина каждой строки равна длине исходной. Пустая строка даёт пустой "
            "список.\n\n"
            "## Пример\n\n"
            "```python\n"
            "wave('hello')\n"
            "# ['Hello', 'hEllo', 'heLlo', 'helLo', 'hellO']\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- волна в каждом символе;\n"
            "- пропуск пробелов и сохранение их позиций;\n"
            "- строка из одного символа и пустая строка;\n"
            "- точная длина и порядок вариантов;\n"
            "- возврат списка строк, а не вывод в консоль."
        ),
        "input_format": (
            "`people` — строка из строчных латинских букв и пробелов; может "
            "быть пустой."
        ),
        "output_format": (
            "Список строк — все варианты волны в порядке слева направо."
        ),
        "entry_point": "wave",
        "starter_code": "def wave(people):\n    # ваш код\n    pass\n",
        "sample_call": "wave('hello')",
        "cases": [
            (
                ["hello"],
                ["Hello", "hEllo", "heLlo", "helLo", "hellO"],
            ),
            (
                ["codewars"],
                [
                    "Codewars",
                    "cOdewars",
                    "coDewars",
                    "codEwars",
                    "codeWars",
                    "codewArs",
                    "codewaRs",
                    "codewarS",
                ],
            ),
            (["gap"], ["Gap", "gAp", "gaP"]),
            (
                ["two words"],
                [
                    "Two words",
                    "tWo words",
                    "twO words",
                    "two Words",
                    "two wOrds",
                    "two woRds",
                    "two worDs",
                    "two wordS",
                ],
            ),
            ([" a "], [" A "]),
            ([""], []),
        ],
        "solver": wave,
    },
    {
        "title": "Последовательные строки",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Последовательные строки».\n\n"
            "Функция `longest_consec(strarr, k)` получает список строк и число "
            "`k`. Нужно найти самую длинную строку, которую можно получить "
            "склеиванием ровно `k` последовательных элементов списка.\n\n"
            "## Что нужно сделать\n\n"
            "Рассмотрите все окна длины `k` и выберите то, чья склеенная строка "
            "имеет наибольшую длину. Верните эту склеенную строку. Если список "
            "пуст, `k <= 0` или `k` больше количества элементов, верните пустую "
            "строку. При равной длине выбирается первое окно.\n\n"
            "## Пример\n\n"
            "```python\n"
            "longest_consec(['zone', 'abigail', 'theta'], 2)\n"
            "# 'abigailtheta'\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- обычные окна и максимальная длина;\n"
            "- равные длины и выбор первого окна;\n"
            "- пустой список;\n"
            "- `k` больше длины списка и `k = 0`;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": (
            "`strarr` — список непустых строк; `k` — целое число."
        ),
        "output_format": "Склеенная строка самого длинного окна или пустая строка.",
        "entry_point": "longest_consec",
        "starter_code": (
            "def longest_consec(strarr, k):\n    # ваш код\n    pass\n"
        ),
        "sample_call": (
            "longest_consec(['zone', 'abigail', 'theta', 'form', 'libe', 'zas', "
            "'theta', 'abigail'], 2)"
        ),
        "cases": [
            (
                [
                    [
                        "zone", "abigail", "theta", "form",
                        "libe", "zas", "theta", "abigail",
                    ],
                    2,
                ],
                "abigailtheta",
            ),
            (
                [
                    [
                        "zone", "abigail", "theta", "form",
                        "libe", "zas", "theta", "abigail",
                    ],
                    3,
                ],
                "zoneabigailtheta",
            ),
            (
                [["it", "wkppv", "ixoyx", "3452", "zzzzzzzzzzzz"], 3],
                "ixoyx3452zzzzzzzzzzzz",
            ),
            ([[], 3], ""),
            ([["a", "b", "c"], 5], ""),
            ([["a", "b", "c"], 0], ""),
        ],
        "solver": longest_consec,
    },
    {
        "title": "Сумма двух",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Сумма двух».\n\n"
            "Функция `two_sum(numbers, target)` получает список целых чисел и "
            "целевую сумму. Верните индексы двух элементов, которые в сумме "
            "дают `target`.\n\n"
            "## Что нужно сделать\n\n"
            "В списке ровно одна подходящая пара, и один и тот же элемент нельзя "
            "использовать дважды. Верните список из двух индексов по возрастанию: "
            "сначала меньший. Порядок чисел в исходном списке не меняется. Числа "
            "могут быть отрицательными.\n\n"
            "## Пример\n\n"
            "```python\n"
            "two_sum([1, 2, 3], 4)\n"
            "# [0, 2]\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- пара в начале, в середине и в конце;\n"
            "- одинаковые числа на разных позициях;\n"
            "- отрицательные числа и ноль;\n"
            "- возрастающий порядок индексов;\n"
            "- возврат списка, а не вывод в консоль."
        ),
        "input_format": (
            "`numbers` — список целых чисел; `target` — целое число. Решение "
            "существует ровно одно."
        ),
        "output_format": "Список из двух индексов `[меньший, больший]`.",
        "entry_point": "two_sum",
        "starter_code": (
            "def two_sum(numbers, target):\n    # ваш код\n    pass\n"
        ),
        "sample_call": "two_sum([1, 2, 3], 4)",
        "cases": [
            ([[1, 2, 3], 4], [0, 2]),
            ([[1234, 5678, 9012], 14690], [1, 2]),
            ([[2, 2, 3], 4], [0, 1]),
            ([[3, 2, 4], 6], [1, 2]),
            ([[5, 75, 25], 100], [1, 2]),
            ([[-3, 4, 3, 90], 0], [0, 2]),
        ],
        "solver": two_sum,
    },
    {
        "title": "Равные стороны массива",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Равные стороны массива».\n\n"
            "Функция `find_even_index(arr)` получает непустой список целых чисел "
            "и ищет индекс, на котором сумма элементов слева равна сумме "
            "элементов справа.\n\n"
            "## Что нужно сделать\n\n"
            "Верните наименьший подходящий индекс. Для индекса 0 сумма слева "
            "равна 0, для последнего индекса сумма справа равна 0. Если "
            "подходящих индексов несколько, верните первый. Если такого индекса "
            "нет, верните -1. Числа могут быть отрицательными.\n\n"
            "## Пример\n\n"
            "```python\n"
            "find_even_index([1, 2, 3, 4, 3, 2, 1])\n"
            "# 3\n"
            "```\n\n"
            "Слева и справа от индекса 3 стоят суммы 6 и 6.\n\n"
            "## Что проверяется\n\n"
            "- совпадение в середине, в начале и в конце;\n"
            "- несколько подходящих индексов;\n"
            "- отсутствие решения;\n"
            "- отрицательные числа;\n"
            "- возврат индекса, а не вывод в консоль."
        ),
        "input_format": (
            "`arr` — непустой список целых чисел; значения могут быть "
            "отрицательными."
        ),
        "output_format": "Индекс с равными суммами слева и справа или -1.",
        "entry_point": "find_even_index",
        "starter_code": "def find_even_index(arr):\n    # ваш код\n    pass\n",
        "sample_call": "find_even_index([1, 2, 3, 4, 3, 2, 1])",
        "cases": [
            ([[1, 2, 3, 4, 3, 2, 1]], 3),
            ([[1, 100, 50, -51, 1, 1]], 1),
            ([[20, 10, -80, 10, 10, 15, 35]], 0),
            ([[1, 2, 3]], -1),
            ([[0, 0, 0, 0, 0]], 0),
            ([[10, -80, 10, 10, 15, 35, 20]], 6),
        ],
        "solver": find_even_index,
    },
    {
        "title": "Кодировщик римских цифр",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Кодировщик римских цифр».\n\n"
            "Функция `roman_encode(number)` получает целое число от 1 до 3999 и "
            "возвращает его запись римскими цифрами.\n\n"
            "## Что нужно сделать\n\n"
            "Используйте стандартные римские цифры `I, V, X, L, C, D, M` и "
            "вычитающую запись для четвёрок и девяток: `IV`, `IX`, `XL`, `XC`, "
            "`CD`, `CM`. Результат записывается заглавными буквами. Например, "
            "1990 записывается как `MCMXC`.\n\n"
            "## Пример\n\n"
            "```python\n"
            "roman_encode(1990)\n"
            "# 'MCMXC'\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- числа 4 и 9 с вычитающей записью;\n"
            "- тысячи, сотни, десятки и единицы;\n"
            "- минимальное и максимальное значение диапазона;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": "`number` — целое число от 1 до 3999 включительно.",
        "output_format": "Строка из заглавных римских цифр.",
        "entry_point": "roman_encode",
        "starter_code": "def roman_encode(number):\n    # ваш код\n    pass\n",
        "sample_call": "roman_encode(1990)",
        "cases": [
            ([1990], "MCMXC"),
            ([1000], "M"),
            ([2008], "MMVIII"),
            ([1666], "MDCLXVI"),
            ([3999], "MMMCMXCIX"),
            ([4], "IV"),
        ],
        "solver": roman_encode,
    },
    {
        "title": "Декодер римских цифр",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Декодер римских цифр».\n\n"
            "Функция `roman_decode(roman)` получает корректную запись числа "
            "римскими цифрами и возвращает это число.\n\n"
            "## Что нужно сделать\n\n"
            "Сложите значения цифр, учитывая вычитающую запись: если меньшая "
            "цифра стоит перед большей, она вычитается. Например, `IV` — это 4, "
            "а `MCMXC` — 1990. Входная строка непустая и содержит корректную "
            "запись числа от 1 до 3999.\n\n"
            "## Пример\n\n"
            "```python\n"
            "roman_decode('MCMXC')\n"
            "# 1990\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- обычное сложение цифр;\n"
            "- вычитающие пары `IV`, `IX`, `XL`, `XC`, `CD`, `CM`;\n"
            "- число из одной цифры и максимальное значение;\n"
            "- возврат целого числа, а не вывод в консоль."
        ),
        "input_format": (
            "`roman` — непустая строка из заглавных римских цифр, корректная "
            "запись числа от 1 до 3999."
        ),
        "output_format": "Целое число — значение римской записи.",
        "entry_point": "roman_decode",
        "starter_code": "def roman_decode(roman):\n    # ваш код\n    pass\n",
        "sample_call": "roman_decode('MCMXC')",
        "cases": [
            (["MCMXC"], 1990),
            (["MMVIII"], 2008),
            (["MDCLXVI"], 1666),
            (["MMMCMXCIX"], 3999),
            (["IV"], 4),
            (["CDXLIV"], 444),
        ],
        "solver": roman_decode,
    },
    {
        "title": "Ваш заказ, пожалуйста",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Ваш заказ, пожалуйста».\n\n"
            "Функция `order(sentence)` получает строку, в каждом слове которой "
            "спрятана одна цифра. Цифра показывает, на какое место нужно "
            "поставить слово.\n\n"
            "## Что нужно сделать\n\n"
            "Верните слова в порядке возрастания спрятанных цифр, разделив их "
            "одним пробелом. Сами слова вместе с цифрами сохраняются без "
            "изменений. Цифры в предложении уникальны и образуют "
            "последовательность 1, 2, ..., N. Пустая строка даёт пустую строку.\n\n"
            "## Пример\n\n"
            "```python\n"
            "order('is2 Thi1s T4est 3a')\n"
            "# 'Thi1s is2 3a T4est'\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- несколько слов в произвольном порядке;\n"
            "- слова с цифрой внутри;\n"
            "- одно слово и пустая строка;\n"
            "- сохранение исходного написания слов;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": (
            "`sentence` — строка из слов через пробел; в каждом слове ровно одна "
            "цифра 1..9. Строка может быть пустой."
        ),
        "output_format": "Строка из тех же слов в порядке цифр.",
        "entry_point": "order",
        "starter_code": "def order(sentence):\n    # ваш код\n    pass\n",
        "sample_call": "order('is2 Thi1s T4est 3a')",
        "cases": [
            (["is2 Thi1s T4est 3a"], "Thi1s is2 3a T4est"),
            (
                ["4of Fo1r pe6ople g3ood th5e the2"],
                "Fo1r the2 g3ood 4of th5e pe6ople",
            ),
            ([""], ""),
            (["Thi1s"], "Thi1s"),
            (["wor2ld Hel1lo"], "Hel1lo wor2ld"),
            (["a3 b1 c2"], "b1 c2 a3"),
        ],
        "solver": order,
    },
    {
        "title": "Зашифруй это!",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Зашифруй это!».\n\n"
            "Функция `encrypt_this(text)` шифрует каждое слово строки по "
            "собственным правилам.\n\n"
            "## Что нужно сделать\n\n"
            "Для каждого слова:\n"
            "- замените первый символ его ASCII-кодом в десятичной записи;\n"
            "- в слове длиной больше двух поменяйте местами второй и последний "
            "символы, оставив середину на месте;\n"
            "- слово из одного символа превращается только в код;\n"
            "- слово из двух символов — код плюс второй символ.\n\n"
            "Слова разделены одиночными пробелами, порядок слов сохраняется.\n\n"
            "## Пример\n\n"
            "```python\n"
            "encrypt_this('Hello good')\n"
            "# '72olle 103doo'\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- слова разной длины: 1, 2, 3 и больше;\n"
            "- несколько слов в строке;\n"
            "- заглавные и строчные буквы;\n"
            "- сохранение порядка слов;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": (
            "`text` — строка из слов через пробел; слова состоят из латинских "
            "букв."
        ),
        "output_format": "Строка с зашифрованными словами через пробел.",
        "entry_point": "encrypt_this",
        "starter_code": "def encrypt_this(text):\n    # ваш код\n    pass\n",
        "sample_call": "encrypt_this('Hello')",
        "cases": [
            (["Hello"], "72olle"),
            (["good"], "103doo"),
            (["hello world"], "104olle 119drlo"),
            (
                ["A wise old owl lived in an oak"],
                "65 119esi 111dl 111lw 108dvei 105n 97n 111ka",
            ),
            (["a"], "97"),
            (["ab"], "97b"),
        ],
        "solver": encrypt_this,
    },
    {
        "title": "Декодируй азбуку Морзе",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Декодируй азбуку Морзе».\n\n"
            "Функция `decode_morse(code)` получает строку с кодом Морзе и "
            "возвращает расшифрованный текст.\n\n"
            "## Что нужно сделать\n\n"
            "В коде Морзе сигналы одной буквы разделены одним пробелом, а слова "
            "— тремя пробелами. В начале и в конце строки могут быть лишние "
            "пробелы, их нужно отбросить. Поддерживаются заглавные латинские "
            "буквы `A`–`Z` и цифры `0`–`9`. Верните слова заглавными буквами "
            "через один пробел. Пустая строка даёт пустую строку.\n\n"
            "## Пример\n\n"
            "```python\n"
            "decode_morse('.... . -.--   .--- ..- -.. .')\n"
            "# 'HEY JUDE'\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- одно слово и несколько слов;\n"
            "- цифры в коде;\n"
            "- лишние пробелы по краям;\n"
            "- пустая строка;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": (
            "`code` — строка из точек, тире и пробелов; буквы разделены одним "
            "пробелом, слова — тремя. Строка может быть пустой."
        ),
        "output_format": "Расшифрованный текст заглавными буквами.",
        "entry_point": "decode_morse",
        "starter_code": "def decode_morse(code):\n    # ваш код\n    pass\n",
        "sample_call": "decode_morse('.... . -.--   .--- ..- -.. .')",
        "cases": [
            ([".... . -.--   .--- ..- -.. ."], "HEY JUDE"),
            (["... --- ..."], "SOS"),
            (
                [".... . .-.. .-.. ---   .-- --- .-. .-.. -.."],
                "HELLO WORLD",
            ),
            (["."], "E"),
            (["-.-. --- -.. .   .-- .- .-. ..."], "CODE WARS"),
            (["----. ---.. ...-- ..--- .---- -----"], "983210"),
        ],
        "solver": decode_morse,
    },
    {
        "title": "Игра с цифрами",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Игра с цифрами».\n\n"
            "Функция `dig_pow(n, p)` получает натуральное число `n` и степень "
            "`p`. Цифры числа по порядку возводятся в степени `p`, `p + 1`, "
            "`p + 2` и так далее, а результаты складываются.\n\n"
            "## Что нужно сделать\n\n"
            "Пусть сумма равна `s`. Если `s` делится на `n` без остатка, верните "
            "частное `s // n`. Иначе верните -1. Например, для `n = 89`, `p = 1` "
            "получаем `8^1 + 9^2 = 89`, поэтому ответ 1. Для `n = 92`, `p = 1` "
            "сумма равна 13 и на 92 не делится, поэтому ответ -1.\n\n"
            "## Пример\n\n"
            "```python\n"
            "dig_pow(89, 1)\n"
            "# 1\n\n"
            "dig_pow(92, 1)\n"
            "# -1\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- делимость и отсутствие делимости;\n"
            "- разные степени;\n"
            "- однозначное число;\n"
            "- большое значение;\n"
            "- возврат целого числа, а не вывод в консоль."
        ),
        "input_format": (
            "`n` — натуральное число; `p` — целая положительная степень."
        ),
        "output_format": "Целое частное `s // n` или -1.",
        "entry_point": "dig_pow",
        "starter_code": "def dig_pow(n, p):\n    # ваш код\n    pass\n",
        "sample_call": "dig_pow(89, 1)",
        "cases": [
            ([89, 1], 1),
            ([92, 1], -1),
            ([695, 2], 2),
            ([46288, 3], 51),
            ([114, 1], -1),
            ([1, 1], 1),
        ],
        "solver": dig_pow,
    },
    {
        "title": "Правильные скобки",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Правильные скобки».\n\n"
            "Функция `valid_braces(braces)` получает строку из круглых, "
            "квадратных и фигурных скобок и проверяет, правильно ли они "
            "расставлены.\n\n"
            "## Что нужно сделать\n\n"
            "Верните `True`, если каждая открывающая скобка закрывается "
            "подходящей закрывающей в правильном порядке, и `False` иначе. "
            "Пустая строка считается правильной. Любой другой символ делает "
            "строку неправильной.\n\n"
            "## Пример\n\n"
            "```python\n"
            "valid_braces('(){}[]')\n"
            "# True\n\n"
            "valid_braces('[(])')\n"
            "# False\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- правильная вложенность;\n"
            "- перекрёстные пары;\n"
            "- лишние открывающие и закрывающие скобки;\n"
            "- пустая строка;\n"
            "- возврат `True`/`False`, а не вывод в консоль."
        ),
        "input_format": (
            "`braces` — строка из символов `()[]{}`; может быть пустой."
        ),
        "output_format": "Логическое значение `True` или `False`.",
        "entry_point": "valid_braces",
        "starter_code": "def valid_braces(braces):\n    # ваш код\n    pass\n",
        "sample_call": "valid_braces('(){}[]')",
        "cases": [
            (["(){}[]"], True),
            (["([{}])"], True),
            (["(}"], False),
            (["[(])"], False),
            (["(((({{"], False),
            ([""], True),
        ],
        "solver": valid_braces,
    },
    {
        "title": "Обратные данные",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Обратные данные».\n\n"
            "Функция `data_reverse(data)` получает список битов, разбитый на "
            "байты по 8 битов, и меняет порядок байтов на обратный.\n\n"
            "## Что нужно сделать\n\n"
            "Разделите список на группы по 8 элементов, расположите группы в "
            "обратном порядке, но внутри каждой группы сохраните порядок битов. "
            "Верните новый список той же длины. Пустой список даёт пустой "
            "список. Длина входа кратна 8.\n\n"
            "## Пример\n\n"
            "```python\n"
            "data_reverse([1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1])\n"
            "# [0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0]\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- два байта и больше;\n"
            "- один байт остаётся без изменений;\n"
            "- пустой список;\n"
            "- сохранение порядка битов внутри байта;\n"
            "- возврат списка, а не вывод в консоль."
        ),
        "input_format": (
            "`data` — список из 0 и 1; длина кратна 8, список может быть пустым."
        ),
        "output_format": "Список битов с обратным порядком байтов.",
        "entry_point": "data_reverse",
        "starter_code": "def data_reverse(data):\n    # ваш код\n    pass\n",
        "sample_call": (
            "data_reverse([1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, "
            "0, 0, 0, 0, 1, 1, 1, 1, 1, 0, 1, 0, 1, 0, 1, 0])"
        ),
        "cases": [
            (
                [
                    [
                        1, 1, 1, 1, 1, 1, 1, 1,
                        0, 0, 0, 0, 0, 0, 0, 0,
                        0, 0, 0, 0, 1, 1, 1, 1,
                        1, 0, 1, 0, 1, 0, 1, 0,
                    ]
                ],
                [
                    1, 0, 1, 0, 1, 0, 1, 0,
                    0, 0, 0, 0, 1, 1, 1, 1,
                    0, 0, 0, 0, 0, 0, 0, 0,
                    1, 1, 1, 1, 1, 1, 1, 1,
                ],
            ),
            ([[]], []),
            ([[1, 0, 1, 0, 1, 0, 1, 0]], [1, 0, 1, 0, 1, 0, 1, 0]),
            (
                [[0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1]],
                [1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0],
            ),
            (
                [[1, 1, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 1, 1]],
                [0, 0, 1, 1, 0, 0, 1, 1, 1, 1, 0, 0, 1, 1, 0, 0],
            ),
            (
                [[1, 0, 0, 1, 0, 1, 1, 0]],
                [1, 0, 0, 1, 0, 1, 1, 0],
            ),
        ],
        "solver": data_reverse,
    },
    {
        "title": "Построй башню",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Построй башню».\n\n"
            "Функция `tower_builder(n_floors)` получает количество этажей и "
            "возвращает башню в виде списка строк.\n\n"
            "## Что нужно сделать\n\n"
            "Постройте башню из звёздочек: на первом этаже одна звезда, на "
            "каждом следующем — на две больше. Каждый этаж центрируется "
            "относительно ширины нижнего этажа, поэтому строки содержат пробелы "
            "и слева, и справа. Все строки имеют одинаковую длину `2 * n - 1`. "
            "Для `n = 0` верните пустой список.\n\n"
            "## Пример\n\n"
            "```python\n"
            "tower_builder(3)\n"
            "# ['  *  ', ' *** ', '*****']\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- один, два и три этажа;\n"
            "- несколько этажей с правильным центрированием;\n"
            "- нулевая высота;\n"
            "- наличие пробелов справа и слева;\n"
            "- возврат списка строк, а не вывод в консоль."
        ),
        "input_format": "`n_floors` — неотрицательное целое число этажей.",
        "output_format": (
            "Список строк сверху вниз; каждая строка длины `2 * n - 1`."
        ),
        "entry_point": "tower_builder",
        "starter_code": "def tower_builder(n_floors):\n    # ваш код\n    pass\n",
        "sample_call": "tower_builder(3)",
        "cases": [
            ([3], ["  *  ", " *** ", "*****"]),
            ([1], ["*"]),
            ([2], [" * ", "***"]),
            (
                [6],
                [
                    "     *     ",
                    "    ***    ",
                    "   *****   ",
                    "  *******  ",
                    " ********* ",
                    "***********",
                ],
            ),
            ([0], []),
            ([4], ["   *   ", "  ***  ", " ***** ", "*******"]),
        ],
        "solver": tower_builder,
    },
    {
        "title": "Удалить лишние вхождения",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Удалить вхождения элемента, если "
            "их больше N».\n\n"
            "Функция `delete_nth(order, max_e)` получает список чисел и "
            "предельное количество повторов `max_e`.\n\n"
            "## Что нужно сделать\n\n"
            "Верните новый список, в котором каждое число встречается не больше "
            "`max_e` раз. Порядок элементов сохраняется: оставляйте первые "
            "вхождения, а лишние удаляйте. При `max_e = 0` верните пустой "
            "список. Пустой вход также даёт пустой список.\n\n"
            "## Пример\n\n"
            "```python\n"
            "delete_nth([20, 37, 20, 21], 1)\n"
            "# [20, 37, 21]\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- разные значения и повторы;\n"
            "- лимит 0 и лимит больше количества повторов;\n"
            "- пустой список;\n"
            "- сохранение порядка первых вхождений;\n"
            "- возврат нового списка, а не вывод в консоль."
        ),
        "input_format": (
            "`order` — список целых чисел; `max_e` — неотрицательное целое "
            "число."
        ),
        "output_format": "Новый список с ограниченным числом повторов.",
        "entry_point": "delete_nth",
        "starter_code": (
            "def delete_nth(order, max_e):\n    # ваш код\n    pass\n"
        ),
        "sample_call": "delete_nth([20, 37, 20, 21], 1)",
        "cases": [
            ([[20, 37, 20, 21], 1], [20, 37, 21]),
            ([[1, 1, 3, 3, 7, 2, 2, 2, 2], 2], [1, 1, 3, 3, 7, 2, 2]),
            (
                [[1, 2, 3, 1, 1, 2, 1, 2, 3, 3, 2, 4, 5, 3, 1], 3],
                [1, 2, 3, 1, 1, 2, 2, 3, 3, 4, 5],
            ),
            ([[1, 2, 3], 0], []),
            ([[], 2], []),
            ([[1, 1, 1, 1], 4], [1, 1, 1, 1]),
        ],
        "solver": delete_nth,
    },
    {
        "title": "Подсчёт символов в строке",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Подсчёт символов в вашей "
            "строке».\n\n"
            "Функция `count_chars(string)` подсчитывает, сколько раз каждый "
            "символ встречается в строке.\n\n"
            "## Что нужно сделать\n\n"
            "Верните словарь, где ключ — символ, а значение — количество его "
            "вхождений. Регистр важен: `A` и `a` — разные символы. Пробелы, "
            "цифры и знаки препинания учитываются наравне с буквами. Для пустой "
            "строки верните пустой словарь.\n\n"
            "## Пример\n\n"
            "```python\n"
            "count_chars('aba')\n"
            "# {'a': 2, 'b': 1}\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- повторяющиеся и одиночные символы;\n"
            "- пустая строка и строка из одного символа;\n"
            "- учёт регистра;\n"
            "- несколько разных символов;\n"
            "- возврат словаря, а не вывод в консоль."
        ),
        "input_format": "`string` — строка; может быть пустой.",
        "output_format": "Словарь `символ -> количество вхождений`.",
        "entry_point": "count_chars",
        "starter_code": "def count_chars(string):\n    # ваш код\n    pass\n",
        "sample_call": "count_chars('aba')",
        "cases": [
            (["aba"], {"a": 2, "b": 1}),
            ([""], {}),
            (["a"], {"a": 1}),
            (["aab"], {"a": 2, "b": 1}),
            (["Hello"], {"H": 1, "e": 1, "l": 2, "o": 1}),
            (["abcabc"], {"a": 2, "b": 2, "c": 2}),
        ],
        "solver": count_chars,
    },
    {
        "title": "Отсортируй нечётные",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Отсортируй нечётные».\n\n"
            "Функция `sort_odd(array)` получает список целых чисел. Нужно "
            "отсортировать по возрастанию только нечётные числа, оставив чётные "
            "на своих местах.\n\n"
            "## Что нужно сделать\n\n"
            "Соберите все нечётные значения, отсортируйте их и расставьте в "
            "исходные позиции нечётных элементов. Чётные элементы и их позиции "
            "не меняются. Верните новый список той же длины. Пустой список даёт "
            "пустой список.\n\n"
            "## Пример\n\n"
            "```python\n"
            "sort_odd([5, 3, 2, 8, 1, 4])\n"
            "# [1, 3, 2, 8, 5, 4]\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- нечётные вперемешку с чётными;\n"
            "- только нечётные и только чётные;\n"
            "- отрицательные нечётные значения;\n"
            "- пустой список;\n"
            "- возврат списка, а не вывод в консоль."
        ),
        "input_format": "`array` — список целых чисел; может быть пустым.",
        "output_format": "Новый список с отсортированными нечётными элементами.",
        "entry_point": "sort_odd",
        "starter_code": "def sort_odd(array):\n    # ваш код\n    pass\n",
        "sample_call": "sort_odd([5, 3, 2, 8, 1, 4])",
        "cases": [
            ([[5, 3, 2, 8, 1, 4]], [1, 3, 2, 8, 5, 4]),
            ([[5, 3, 1, 8, 0]], [1, 3, 5, 8, 0]),
            ([[7, 1]], [1, 7]),
            ([[]], []),
            ([[2, 4, 6]], [2, 4, 6]),
            ([[9, 7, 5, 3, 1]], [1, 3, 5, 7, 9]),
        ],
        "solver": sort_odd,
    },
    {
        "title": "Найди выброс по чётности",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Найди выброс по чётности».\n\n"
            "Функция `find_outlier(integers)` получает список целых чисел, в "
            "котором все числа имеют одну чётность, кроме одного. Верните это "
            "единственное отличающееся число.\n\n"
            "## Что нужно сделать\n\n"
            "Определите, каких чисел больше — чётных или нечётных, и найдите "
            "единственный элемент противоположной чётности. Ноль считается "
            "чётным. Отрицательные числа тоже допустимы. В списке минимум три "
            "элемента.\n\n"
            "## Пример\n\n"
            "```python\n"
            "find_outlier([2, 4, 0, 100, 4, 11, 2602, 36])\n"
            "# 11\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- выброс-нечётное среди чётных;\n"
            "- выброс-чётное среди нечётных;\n"
            "- отрицательные числа и ноль;\n"
            "- длинный список;\n"
            "- возврат числа, а не вывод в консоль."
        ),
        "input_format": (
            "`integers` — список минимум из трёх целых чисел; ровно одно число "
            "отличается по чётности."
        ),
        "output_format": "Единственное число с другой чётностью.",
        "entry_point": "find_outlier",
        "starter_code": "def find_outlier(integers):\n    # ваш код\n    pass\n",
        "sample_call": "find_outlier([2, 4, 0, 100, 4, 11, 2602, 36])",
        "cases": [
            ([[2, 4, 0, 100, 4, 11, 2602, 36]], 11),
            ([[160, 3, 1719, 19, 11, 13, -21]], 160),
            ([[1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 2]], 2),
            ([[2, 4, 6, 8, 10, 1]], 1),
            ([[1, -3, 5, -7, 9, -11, 13, 15, -17, 19, 2]], 2),
            ([[2, -4, 6, -8, 10, -12, 3]], 3),
        ],
        "solver": find_outlier,
    },
    {
        "title": "Какие из них?",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Какие из них?».\n\n"
            "Функция `in_array(array1, array2)` получает два списка строк. "
            "Верните строки из первого списка, которые являются подстроками "
            "хотя бы одной строки из второго списка.\n\n"
            "## Что нужно сделать\n\n"
            "Проверьте каждую строку из `array1`: содержится ли она целиком в "
            "какой-нибудь строке из `array2`. Результат не должен содержать "
            "дубликатов и должен быть отсортирован по возрастанию. Если "
            "подходящих строк нет, верните пустой список. Пустые списки "
            "допустимы.\n\n"
            "## Пример\n\n"
            "```python\n"
            "in_array(['arp', 'live', 'strong'],\n"
            "         ['lively', 'alive', 'harp', 'sharp', 'armstrong'])\n"
            "# ['arp', 'live', 'strong']\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- подстроки в разных словах;\n"
            "- отсутствие совпадений;\n"
            "- сортировка и удаление дубликатов;\n"
            "- пустые списки;\n"
            "- возврат списка, а не вывод в консоль."
        ),
        "input_format": (
            "`array1` и `array2` — списки строк; любой из них может быть пустым."
        ),
        "output_format": "Отсортированный список уникальных подстрок из `array1`.",
        "entry_point": "in_array",
        "starter_code": (
            "def in_array(array1, array2):\n    # ваш код\n    pass\n"
        ),
        "sample_call": (
            "in_array(['arp', 'live', 'strong'], ['lively', 'alive', 'harp', "
            "'sharp', 'armstrong'])"
        ),
        "cases": [
            (
                [
                    ["arp", "live", "strong"],
                    ["lively", "alive", "harp", "sharp", "armstrong"],
                ],
                ["arp", "live", "strong"],
            ),
            (
                [
                    ["xyz", "live", "strong"],
                    ["lively", "alive", "harp", "sharp", "armstrong"],
                ],
                ["live", "strong"],
            ),
            ([["a", "b", "c"], ["abc", "def"]], ["a", "b", "c"]),
            (
                [["tomato", "apple"], ["tomato soup", "apple pie"]],
                ["apple", "tomato"],
            ),
            ([["one", "two"], ["three", "four"]], []),
            ([["aa", "ab", "ba"], ["aba", "bab"]], ["ab", "ba"]),
        ],
        "solver": in_array,
    },
    {
        "title": "Панграмма",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Панграмма».\n\n"
            "Функция `is_pangram(s)` проверяет, является ли строка панграммой — "
            "содержит ли она все буквы латинского алфавита.\n\n"
            "## Что нужно сделать\n\n"
            "Верните `True`, если в строке встречается каждая из 26 букв от `a` "
            "до `z` хотя бы один раз. Регистр не важен. Остальные символы — "
            "пробелы, цифры и знаки препинания — игнорируются. Пустая строка не "
            "является панграммой.\n\n"
            "## Пример\n\n"
            "```python\n"
            "is_pangram('The quick, brown fox jumps over the lazy dog!')\n"
            "# True\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- полная панграмма;\n"
            "- строка без одной или нескольких букв;\n"
            "- верхний и нижний регистр;\n"
            "- пустая строка;\n"
            "- возврат `True`/`False`, а не вывод в консоль."
        ),
        "input_format": "`s` — строка произвольной длины; может быть пустой.",
        "output_format": "Логическое значение `True` или `False`.",
        "entry_point": "is_pangram",
        "starter_code": "def is_pangram(s):\n    # ваш код\n    pass\n",
        "sample_call": (
            "is_pangram('The quick, brown fox jumps over the lazy dog!')"
        ),
        "cases": [
            (["The quick, brown fox jumps over the lazy dog!"], True),
            (["This is not a pangram"], False),
            (["abcdefghijklmnopqrstuvwxyz"], True),
            (["ABCDEFGHIJKLMNOPQRSTUVWXYZ"], True),
            ([""], False),
            (["Pack my box with five dozen liquor jugs."], True),
        ],
        "solver": is_pangram,
    },
    {
        "title": "Заголовок с большой буквы",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Заголовок с большой буквы».\n\n"
            "Функция `title_case(title, minor_words='')` приводит строку к "
            "формату заголовка.\n\n"
            "## Что нужно сделать\n\n"
            "Разбейте строку на слова по пробелам. Первое слово всегда "
            "начинается с заглавной буквы. Остальные слова пишутся с заглавной "
            "буквы, кроме служебных слов из `minor_words`: они остаются "
            "строчными. Если список служебных слов пуст, каждое слово "
            "начинается с заглавной буквы. Остальные буквы слова переводятся в "
            "нижний регистр. Пустая строка даёт пустую строку.\n\n"
            "## Пример\n\n"
            "```python\n"
            "title_case('a clash of KINGS', 'a an the of')\n"
            "# 'A Clash of Kings'\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- служебные слова в середине и в начале;\n"
            "- верхний и нижний регистр во входе;\n"
            "- пустой список служебных слов;\n"
            "- пустая строка;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": (
            "`title` — строка из слов через пробел; `minor_words` — строка со "
            "служебными словами через пробел, может быть пустой."
        ),
        "output_format": "Строка в формате заголовка.",
        "entry_point": "title_case",
        "starter_code": (
            "def title_case(title, minor_words=''):\n    # ваш код\n    pass\n"
        ),
        "sample_call": "title_case('a clash of KINGS', 'a an the of')",
        "cases": [
            (
                ["a clash of KINGS", "a an the of"],
                "A Clash of Kings",
            ),
            (
                ["THE WIND IN THE WILLOWS", "The In"],
                "The Wind in the Willows",
            ),
            (["the quick brown fox"], "The Quick Brown Fox"),
            (["", "a an the"], ""),
            (["a bc", "bc"], "A bc"),
            (["of Mice and MEN", "of and"], "Of Mice and Men"),
        ],
        "solver": title_case,
    },
    {
        "title": "Посчитай смайлики",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Посчитай смайлики».\n\n"
            "Функция `count_smileys(arr)` получает список строк и считает, "
            "сколько среди них корректных смайликов.\n\n"
            "## Что нужно сделать\n\n"
            "Смайлик состоит ровно из двух или трёх символов:\n"
            "- глаза — `:` или `;`;\n"
            "- необязательный нос — `-` или `~`;\n"
            "- рот — `)` или `D`.\n\n"
            "Например, `:)`, `;D`, `:-)` и `;~D` корректны, а `:-}`, `;]` и "
            "`:) ` с лишним символом — нет. Верните количество корректных "
            "смайликов; для пустого списка верните 0.\n\n"
            "## Пример\n\n"
            "```python\n"
            "count_smileys([':)', ';D', ':-}', ':-(', ';~)'])\n"
            "# 3\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- смайлики без носа и с носом;\n"
            "- разные глаза и рты;\n"
            "- неправильные рты и лишние символы;\n"
            "- пустой список;\n"
            "- возврат целого числа, а не вывод в консоль."
        ),
        "input_format": (
            "`arr` — список строк; строки могут быть любой длины, корректные "
            "смайлики имеют длину 2 или 3."
        ),
        "output_format": "Целое число — количество корректных смайликов.",
        "entry_point": "count_smileys",
        "starter_code": "def count_smileys(arr):\n    # ваш код\n    pass\n",
        "sample_call": "count_smileys([':)', ';D', ':-}', ':-(', ';~)'])",
        "cases": [
            (
                [[":)", ";D", ":-}", ":-(", ";~)"]],
                3,
            ),
            (
                [[":)", ";[", ";}", ":-D"]],
                2,
            ),
            (
                [[";D", ":-(", ":-)", ";~)"]],
                3,
            ),
            (
                [[";]", ":[", ";*", ":$", ";-D"]],
                1,
            ),
            ([[]], 0),
            (
                [[":)", ";)", ":D", ";D", ":-)", ";-)", ":~D", ";~D"]],
                8,
            ),
        ],
        "solver": count_smileys,
    },
]


def build_tasks() -> tuple[list[dict[str, Any]], dict[str, Callable[[str], str]]]:
    tasks: list[dict[str, Any]] = []
    solvers: dict[str, Callable[[str], str]] = {}
    entry_points: set[str] = set()
    for offset, spec in enumerate(SPECS):
        number = FIRST_NUMBER + offset
        task_id = f"{BLOCK}-{number:02d}"
        entry_point = spec["entry_point"]
        if entry_point in entry_points:
            raise ValueError(f"{task_id}: duplicate entry point {entry_point}")
        entry_points.add(entry_point)
        cases = spec["cases"]
        if len(cases) != 6:
            raise ValueError(f"{task_id}: expected 6 tests")
        sample_args = _parse_call(spec["sample_call"], entry_point)
        if sample_args != cases[0][0]:
            raise ValueError(f"{task_id}: sample call is not the first test")
        tests = []
        for args, expected in cases:
            actual = spec["solver"](*args)
            if canonical(actual) != canonical(expected):
                raise ValueError(
                    f"{task_id}: expected {expected!r}, got {actual!r}"
                )
            tests.append({"input": raw_args(args), "output": canonical(expected)})
        if len({test["input"] for test in tests}) != 6:
            raise ValueError(f"{task_id}: duplicate test arguments")
        task = {
            "id": task_id,
            "block": BLOCK,
            "block_title": BLOCK_TITLE,
            "number": number,
            "code": f"CW6-{number}",
            "title": spec["title"],
            "statement": spec["statement"],
            "input_format": spec["input_format"],
            "output_format": spec["output_format"],
            "sample_input": spec["sample_call"],
            "sample_output": public(cases[0][1]),
            "tests": tests,
            "mode": "function",
            "entry_point": entry_point,
            "starter_code": spec["starter_code"],
            "time_limit_seconds": 8,
            "budget_seconds": 30,
            "course": "CodeWars",
            "lesson": LESSON,
        }
        tasks.append(task)
        solvers[task_id] = (
            lambda raw, solver=spec["solver"]: canonical(
                solver(*json.loads(raw))
            )
        )
    if len(tasks) != TASK_COUNT:
        raise ValueError(f"expected {TASK_COUNT} tasks")
    return tasks, solvers


def main() -> None:
    tasks, solvers = build_tasks()
    for task in tasks:
        for test in task["tests"]:
            if solvers[task["id"]](test["input"]) != test["output"]:
                raise ValueError(f"{task['id']}: solver mismatch")
    print(f"tasks: {len(tasks)}")
    print(f"tests: {sum(len(task['tests']) for task in tasks)}")
    for task in tasks:
        print(
            f"  {task['id']} {task['code']}: "
            f"{task['entry_point']} ({len(task['tests'])} tests)"
        )


if __name__ == "__main__":
    main()
