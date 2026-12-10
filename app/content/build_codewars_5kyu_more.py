"""Build 25 additional 5 kyu CodeWars-style tasks.

Every task is a real CodeWars kata adaptation: the student writes a function
that returns a value, and hidden tests call that function with different
arguments. The runner compares the canonical JSON representation of the
returned value.

The module never writes files: it returns the task dictionaries and the
reference solvers used to (re)compute the expected outputs.

Run:
    uv run python app/content/build_codewars_5kyu_more.py
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from itertools import combinations
from math import gcd, isqrt
from typing import Any

BLOCK = "cw-5kyu"
BLOCK_TITLE = "5 kyu"
CODE = "CW5"
LESSON = "5 kyu"
FIRST_NUMBER = 11
LAST_NUMBER = 35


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


def scramble(s1: str, s2: str) -> bool:
    available = Counter(s1)
    for char in s2:
        if available[char] == 0:
            return False
        available[char] -= 1
    return True


def cakes(recipe: dict[str, int], available: dict[str, int]) -> int:
    if not recipe:
        return 0
    return min(
        available.get(ingredient, 0) // amount
        for ingredient, amount in recipe.items()
    )


def zeros(n: int) -> int:
    count = 0
    power = 5
    while power <= n:
        count += n // power
        power *= 5
    return count


def score(dice: list[int]) -> int:
    counts = Counter(dice)
    total = 0
    for value in range(1, 7):
        triples = counts[value] // 3
        if value == 1:
            total += triples * 1000
        else:
            total += triples * value * 100
        counts[value] %= 3
    total += counts[1] * 100
    total += counts[5] * 50
    return total


def perimeter(n: int) -> int:
    previous, current = 1, 1
    total = 2
    for _ in range(n - 1):
        previous, current = current, previous + current
        total += current
    return 4 * total


def product_fib(prod: int) -> list[Any]:
    a, b = 0, 1
    while a * b < prod:
        a, b = b, a + b
    return [a, b, a * b == prod]


def choose_best_sum(t: int, k: int, ls: list[int]) -> int | None:
    best: int | None = None
    for combo in combinations(ls, k):
        total = sum(combo)
        if total <= t and (best is None or total > best):
            best = total
    return best


def max_sequence(arr: list[int]) -> int:
    best = 0
    current = 0
    for value in arr:
        current = max(0, current + value)
        best = max(best, current)
    return best


def _ip_to_int(ip: str) -> int:
    value = 0
    for part in ip.split("."):
        value = value * 256 + int(part)
    return value


def ips_between(start: str, end: str) -> int:
    return _ip_to_int(end) - _ip_to_int(start)


def int32_to_ip(int32: int) -> str:
    return ".".join(
        str((int32 >> shift) & 255) for shift in (24, 16, 8, 0)
    )


def _digit_sum(text: str) -> int:
    return sum(int(digit) for digit in text)


def order_weight(text: str) -> str:
    return " ".join(
        sorted(text.split(), key=lambda word: (_digit_sum(word), word))
    )


def anagrams(word: str, words: list[str]) -> list[str]:
    target = sorted(word)
    return [candidate for candidate in words if sorted(candidate) == target]


def lcm(*numbers: int) -> int:
    result = 1
    for number in numbers:
        result = result * number // gcd(result, number)
    return result


def josephus_survivor(n: int, k: int) -> int:
    survivor = 0
    for size in range(2, n + 1):
        survivor = (survivor + k) % size
    return survivor + 1


def create_spiral(n: int) -> list[list[int]]:
    if n <= 0:
        return []
    matrix = [[0] * n for _ in range(n)]
    top, bottom = 0, n - 1
    left, right = 0, n - 1
    value = 1
    while top <= bottom and left <= right:
        for column in range(left, right + 1):
            matrix[top][column] = value
            value += 1
        top += 1

        for row in range(top, bottom + 1):
            matrix[row][right] = value
            value += 1
        right -= 1

        if top <= bottom:
            for column in range(right, left - 1, -1):
                matrix[bottom][column] = value
                value += 1
            bottom -= 1

        if left <= right:
            for row in range(bottom, top - 1, -1):
                matrix[row][left] = value
                value += 1
            left += 1
    return matrix


def mixed_fraction(fraction: str) -> str:
    numerator_text, denominator_text = fraction.split("/")
    numerator = int(numerator_text)
    denominator = int(denominator_text)
    if denominator == 0:
        raise ZeroDivisionError("denominator must not be zero")
    if numerator == 0:
        return "0"

    negative = (numerator < 0) != (denominator < 0)
    numerator, denominator = abs(numerator), abs(denominator)
    divisor = gcd(numerator, denominator)
    numerator //= divisor
    denominator //= divisor

    whole, remainder = divmod(numerator, denominator)
    if remainder == 0:
        body = str(whole)
    elif whole == 0:
        body = f"{remainder}/{denominator}"
    else:
        body = f"{whole} {remainder}/{denominator}"
    return f"-{body}" if negative else body


def sum_pairs(ints: list[int], s: int) -> list[int] | None:
    seen: set[int] = set()
    for number in ints:
        needed = s - number
        if needed in seen:
            return [needed, number]
        seen.add(number)
    return None


def _primes_up_to(n: int) -> list[int]:
    is_prime = [True] * (n + 1)
    if n >= 0:
        is_prime[0] = False
    if n >= 1:
        is_prime[1] = False
    for number in range(2, isqrt(n) + 1):
        if is_prime[number]:
            for multiple in range(number * number, n + 1, number):
                is_prime[multiple] = False
    return [number for number in range(2, n + 1) if is_prime[number]]


def decomp(n: int) -> str:
    if n < 2:
        return ""
    parts = []
    for prime in _primes_up_to(n):
        exponent = 0
        quotient = n
        while quotient:
            quotient //= prime
            exponent += quotient
        if exponent == 1:
            parts.append(str(prime))
        else:
            parts.append(f"{prime}^{exponent}")
    return " * ".join(parts)


def who_is_next(names: list[str], r: int) -> str:
    count = len(names)
    block = 1
    while r > count * block:
        r -= count * block
        block *= 2
    return names[(r - 1) // block]


def increment_string(text: str) -> str:
    index = len(text)
    while index > 0 and text[index - 1].isdigit():
        index -= 1
    prefix, digits = text[:index], text[index:]
    if not digits:
        return text + "1"
    return prefix + str(int(digits) + 1).zfill(len(digits))


def sol_equa(n: int) -> list[list[int]]:
    solutions: list[list[int]] = []
    for a in range(1, isqrt(n) + 1):
        if n % a:
            continue
        b = n // a
        if (a + b) % 2 or (b - a) % 4:
            continue
        x = (a + b) // 2
        y = (b - a) // 4
        if y > 0:
            solutions.append([x, y])
    solutions.sort(reverse=True)
    return solutions


_BUDDY_LIMIT = 0
_BUDDY_SUMS: list[int] = []


def _ensure_buddy_sums(limit: int) -> None:
    global _BUDDY_LIMIT, _BUDDY_SUMS
    if limit <= _BUDDY_LIMIT:
        return
    sums = [0] * (limit + 1)
    for divisor in range(2, limit // 2 + 1):
        for multiple in range(divisor * 2, limit + 1, divisor):
            sums[multiple] += divisor
    _BUDDY_LIMIT = limit
    _BUDDY_SUMS = sums


def _divisor_sum_large(n: int) -> int:
    total = 0
    for divisor in range(2, isqrt(n) + 1):
        if n % divisor == 0:
            total += divisor
            other = n // divisor
            if other != divisor:
                total += other
    return total


def buddy(start: int, limit: int) -> list[int] | str:
    _ensure_buddy_sums(limit)
    for number in range(start, limit + 1):
        partner = _BUDDY_SUMS[number]
        if partner <= number:
            continue
        if partner <= _BUDDY_LIMIT:
            back = _BUDDY_SUMS[partner]
        else:
            back = _divisor_sum_large(partner)
        if back == number:
            return [number, partner]
    return "Nothing"


def pick_peaks(arr: list[int]) -> dict[str, list[int]]:
    positions: list[int] = []
    peaks: list[int] = []
    index = 1
    while index < len(arr) - 1:
        if arr[index] > arr[index - 1]:
            plateau_end = index
            while (
                plateau_end < len(arr) - 1
                and arr[plateau_end] == arr[plateau_end + 1]
            ):
                plateau_end += 1
            if (
                plateau_end < len(arr) - 1
                and arr[plateau_end] > arr[plateau_end + 1]
            ):
                positions.append(index)
                peaks.append(arr[index])
            index = plateau_end + 1
        else:
            index += 1
    return {"pos": positions, "peaks": peaks}


def convert_fracts(fractions: list[list[int]]) -> list[list[int]]:
    if not fractions:
        return []
    common = 1
    for _, denominator in fractions:
        common = common * denominator // gcd(common, denominator)
    return [
        [numerator * (common // denominator), common]
        for numerator, denominator in fractions
    ]


def prime_factors(n: int) -> str:
    if n < 2:
        return ""
    parts = []
    remaining = n
    divisor = 2
    while divisor * divisor <= remaining:
        exponent = 0
        while remaining % divisor == 0:
            remaining //= divisor
            exponent += 1
        if exponent == 1:
            parts.append(f"({divisor})")
        elif exponent > 1:
            parts.append(f"({divisor}**{exponent})")
        divisor += 1 if divisor == 2 else 2
    if remaining > 1:
        parts.append(f"({remaining})")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------


SPECS: list[dict[str, Any]] = [
    {
        "title": "Скрэмбл",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Scramblies».\n\n"
            "## Что нужно сделать\n\n"
            "Даны две строки `s1` и `s2` из строчных латинских букв. "
            "Определите, можно ли составить строку `s2`, используя буквы "
            "строки `s1` не более одного раза каждую. Порядок букв в `s2` "
            "не важен. Верните `True`, если строку составить можно, и "
            "`False` в противном случае.\n\n"
            "## Пример\n\n"
            '`scramble("rkqodlw", "world")` → `True`\n\n'
            "## Что проверяется\n\n"
            "Функция `scramble(s1, s2)` должна вернуть логическое значение "
            "и ничего не печатает. Проверяются пустая вторая строка, "
            "нехватка букв, повторяющиеся буквы и случай, когда вторая "
            "строка длиннее первой."
        ),
        "input_format": (
            "`s1` и `s2` — строки из строчных латинских букв; обе могут "
            "быть пустыми."
        ),
        "output_format": (
            "`True`, если из букв `s1` можно составить `s2`, иначе `False`."
        ),
        "entry_point": "scramble",
        "starter_code": (
            "def scramble(s1, s2):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'scramble("rkqodlw", "world")',
        "cases": [
            (["rkqodlw", "world"], True),
            (["cedewaraaossoqqyt", "codewars"], True),
            (["katas", "steak"], False),
            (["scriptjavx", "javascript"], False),
            (["", ""], True),
            (["abc", "abcd"], False),
        ],
        "solver": scramble,
    },
    {
        "title": "Пит, пекарь",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Pete, the baker».\n\n"
            "## Что нужно сделать\n\n"
            "Дан рецепт `recipe`: словарь, где ключ — название ингредиента, "
            "а значение — сколько единиц нужно для одного пирога. В словаре "
            "`available` указано, сколько единиц каждого ингредиента есть на "
            "складе. Пит печёт одинаковые пироги, пока хватает всех "
            "ингредиентов. Верните максимальное количество пирогов, которое "
            "он может испечь. Если какого-то ингредиента нет, его количество "
            "считается равным нулю.\n\n"
            "## Пример\n\n"
            '`cakes({"flour": 500, "sugar": 200, "eggs": 1}, '
            '{"flour": 1200, "sugar": 1200, "eggs": 5})` → `2`\n\n'
            "## Что проверяется\n\n"
            "Функция `cakes(recipe, available)` возвращает целое число и "
            "ничего не печатает. Проверяются нехватка одного ингредиента, "
            "пустой склад, избыток одних продуктов и ровное количество "
            "других."
        ),
        "input_format": (
            "`recipe` и `available` — словари с целыми неотрицательными "
            "значениями; в `recipe` есть хотя бы один ингредиент."
        ),
        "output_format": "Целое число — максимальное количество пирогов.",
        "entry_point": "cakes",
        "starter_code": (
            "def cakes(recipe, available):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": (
            'cakes({"flour": 500, "sugar": 200, "eggs": 1}, '
            '{"flour": 1200, "sugar": 1200, "eggs": 5})'
        ),
        "cases": [
            (
                [
                    {"flour": 500, "sugar": 200, "eggs": 1},
                    {"flour": 1200, "sugar": 1200, "eggs": 5},
                ],
                2,
            ),
            (
                [
                    {
                        "apples": 3,
                        "flour": 300,
                        "sugar": 150,
                        "milk": 100,
                        "oil": 100,
                    },
                    {"sugar": 500, "flour": 2000, "milk": 2000},
                ],
                0,
            ),
            ([{"flour": 100}, {"flour": 1000}], 10),
            ([{"eggs": 2, "flour": 100}, {"eggs": 3, "flour": 100000}], 1),
            ([{"milk": 1}, {}], 0),
            (
                [
                    {"flour": 500, "sugar": 200, "eggs": 1},
                    {"flour": 1000, "sugar": 400, "eggs": 1},
                ],
                1,
            ),
        ],
        "solver": cakes,
    },
    {
        "title": "Нули в конце факториала",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Number of trailing zeros "
            "of N!».\n\n"
            "## Что нужно сделать\n\n"
            "Дано неотрицательное целое число `n`. Верните количество "
            "нулей, с которых заканчивается запись числа `n!` "
            "(факториала `n`). Ноль факториала равен единице.\n\n"
            "## Пример\n\n"
            "`zeros(6)` → `1` (6! = 720)\n\n"
            "## Что проверяется\n\n"
            "Функция `zeros(n)` возвращает целое число и ничего не печатает. "
            "Проверяются ноль, небольшие числа, степени пятёрки и значение "
            "1000, для которого факториал нельзя вычислять напрямую."
        ),
        "input_format": "`n` — целое число от 0 до 1 000 000.",
        "output_format": "Целое число — количество нулей в конце `n!`.",
        "entry_point": "zeros",
        "starter_code": (
            "def zeros(n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "zeros(6)",
        "cases": [
            ([6], 1),
            ([0], 0),
            ([12], 2),
            ([25], 6),
            ([100], 24),
            ([1000], 249),
        ],
        "solver": zeros,
    },
    {
        "title": "Жадность — это хорошо",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Greed is Good».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список `dice` с результатами бросков кубика (числа от 1 "
            "до 6). Посчитайте очки по правилам игры Greed: три единицы "
            "дают 1000 очков, три одинаковые цифры от 2 до 6 дают "
            "`цифра * 100` очков; каждая оставшаяся единица даёт 100 "
            "очков, каждая оставшаяся пятёрка — 50 очков. Остальные цифры "
            "очков не приносят. Если цифра входит в тройку, она уже не "
            "считается отдельно.\n\n"
            "## Пример\n\n"
            "`score([5, 1, 3, 4, 1])` → `250`\n\n"
            "## Что проверяется\n\n"
            "Функция `score(dice)` возвращает целое число и ничего не "
            "печатает. Проверяются тройка единиц, тройки других цифр, "
            "отдельные единицы и пятёрки, а также бросок без очков."
        ),
        "input_format": (
            "`dice` — список целых чисел от 1 до 6; обычно пять элементов."
        ),
        "output_format": "Целое число — сумма очков.",
        "entry_point": "score",
        "starter_code": (
            "def score(dice):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "score([5, 1, 3, 4, 1])",
        "cases": [
            ([[5, 1, 3, 4, 1]], 250),
            ([[1, 1, 1, 1, 3]], 1100),
            ([[2, 3, 4, 6, 2]], 0),
            ([[2, 4, 4, 5, 4]], 450),
            ([[3, 3, 3]], 300),
            ([[1, 5, 1, 5, 1]], 1100),
        ],
        "solver": score,
    },
    {
        "title": "Периметр квадратов в прямоугольнике",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Perimeter of squares in a "
            "rectangle».\n\n"
            "## Что нужно сделать\n\n"
            "Рассмотрим прямоугольник, составленный из квадратов. Длины "
            "сторон квадратов равны числам Фибоначчи: 1, 1, 2, 3, 5, 8, … "
            "Квадраты прикладываются друг к другу так, что получается "
            "прямоугольник. Дано целое число `n`. Верните суммарный периметр "
            "первых `n + 1` квадратов этой последовательности.\n\n"
            "## Пример\n\n"
            "`perimeter(5)` → `80`\n\n"
            "## Что проверяется\n\n"
            "Функция `perimeter(n)` возвращает целое число и ничего не "
            "печатает. Проверяются маленькие значения, где легко посчитать "
            "вручную, и `n = 20`, где ответ уже большой."
        ),
        "input_format": "`n` — целое число от 1 до 100.",
        "output_format": "Целое число — суммарный периметр квадратов.",
        "entry_point": "perimeter",
        "starter_code": (
            "def perimeter(n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "perimeter(5)",
        "cases": [
            ([5], 80),
            ([1], 8),
            ([2], 16),
            ([3], 28),
            ([7], 216),
            ([20], 114624),
        ],
        "solver": perimeter,
    },
    {
        "title": "Произведение соседних чисел Фибоначчи",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Product of consecutive Fib "
            "numbers».\n\n"
            "## Что нужно сделать\n\n"
            "Дано неотрицательное целое число `prod`. Найдите такие два "
            "соседних числа Фибоначчи `F(n)` и `F(n + 1)`, что их "
            "произведение равно `prod`. Если такого произведения нет, "
            "верните первую пару соседних чисел Фибоначчи, произведение "
            "которых больше `prod`. Результат — список "
            "`[F(n), F(n + 1), True]`, если произведение равно `prod`, и "
            "`[F(n), F(n + 1), False]` иначе. Последовательность начинается "
            "с `0, 1`.\n\n"
            "## Пример\n\n"
            "`product_fib(4895)` → `[55, 89, True]`\n\n"
            "## Что проверяется\n\n"
            "Функция `product_fib(prod)` возвращает список и ничего не "
            "печатает. Проверяются ноль, единица, точное произведение, "
            "промежуточное значение и отсутствие точного совпадения."
        ),
        "input_format": "`prod` — целое число от 0 до 10^15.",
        "output_format": (
            "Список `[F(n), F(n + 1), True]` или `[F(n), F(n + 1), False]`."
        ),
        "entry_point": "product_fib",
        "starter_code": (
            "def product_fib(prod):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "product_fib(4895)",
        "cases": [
            ([4895], [55, 89, True]),
            ([5895], [89, 144, False]),
            ([800], [34, 55, False]),
            ([0], [0, 1, True]),
            ([1], [1, 1, True]),
            ([2], [1, 2, True]),
        ],
        "solver": product_fib,
    },
    {
        "title": "Лучшее путешествие",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Best travel».\n\n"
            "## Что нужно сделать\n\n"
            "Джон хочет посетить ровно `k` городов из списка `ls`, где "
            "каждое число — расстояние до города. Суммарное расстояние не "
            "должно превышать `t`. Верните максимально возможную сумму "
            "расстояний для ровно `k` различных городов, не превосходящую "
            "`t`. Если выбрать `k` городов невозможно, верните `None`.\n\n"
            "## Пример\n\n"
            "`choose_best_sum(163, 3, [50, 55, 56, 57, 58])` → `163`\n\n"
            "## Что проверяется\n\n"
            "Функция `choose_best_sum(t, k, ls)` возвращает целое число или "
            "`None` и ничего не печатает. Проверяются слишком короткий "
            "список, точное попадание в лимит, несколько вариантов и "
            "случай, когда подходящей суммы нет."
        ),
        "input_format": (
            "`t` — максимальное расстояние; `k` — количество городов; "
            "`ls` — список положительных целых расстояний."
        ),
        "output_format": (
            "Максимальная сумма ровно `k` расстояний, не большая `t`, "
            "или `None`."
        ),
        "entry_point": "choose_best_sum",
        "starter_code": (
            "def choose_best_sum(t, k, ls):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "choose_best_sum(163, 3, [50, 55, 56, 57, 58])",
        "cases": [
            ([163, 3, [50, 55, 56, 57, 58]], 163),
            ([230, 3, [91, 74, 73, 85, 73, 81, 87]], 228),
            ([163, 3, [50]], None),
            ([100, 1, [50, 60, 40]], 60),
            ([100, 2, [10, 20, 30, 40, 50]], 90),
            ([100, 3, [20, 20, 20, 20]], 60),
        ],
        "solver": choose_best_sum,
    },
    {
        "title": "Максимальная сумма подмассива",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Maximum subarray sum».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список целых чисел `arr`. Найдите максимальную сумму "
            "непрерывного подмассива. Если список пуст или все числа "
            "отрицательны, верните `0`: пустой подмассив тоже допустим и "
            "имеет сумму 0.\n\n"
            "## Пример\n\n"
            "`max_sequence([-2, 1, -3, 4, -1, 2, 1, -5, 4])` → `6`\n\n"
            "## Что проверяется\n\n"
            "Функция `max_sequence(arr)` возвращает целое число и ничего не "
            "печатает. Проверяются пустой список, только отрицательные "
            "числа, только положительные числа, нули и чередование знаков."
        ),
        "input_format": "`arr` — список целых чисел; может быть пустым.",
        "output_format": "Целое число — максимальная сумма подмассива.",
        "entry_point": "max_sequence",
        "starter_code": (
            "def max_sequence(arr):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "max_sequence([-2, 1, -3, 4, -1, 2, 1, -5, 4])",
        "cases": [
            ([[-2, 1, -3, 4, -1, 2, 1, -5, 4]], 6),
            ([[]], 0),
            ([[-2, -1, -3]], 0),
            ([[1, 2, 3, 4]], 10),
            ([[2, -1, 2]], 3),
            ([[-1, 0, -2]], 0),
        ],
        "solver": max_sequence,
    },
    {
        "title": "Количество IP-адресов",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Count IP Addresses».\n\n"
            "## Что нужно сделать\n\n"
            "Даны два IPv4-адреса `start` и `end` в виде строк. Верните "
            "количество адресов в полуинтервале от `start` включительно до "
            "`end` не включая. Иными словами, вычислите разность "
            "32-битных целых представлений этих адресов.\n\n"
            "## Пример\n\n"
            '`ips_between("10.0.0.0", "10.0.0.50")` → `50`\n\n'
            "## Что проверяется\n\n"
            "Функция `ips_between(start, end)` возвращает целое число и "
            "ничего не печатает. Проверяются одинаковые адреса, переход "
            "через границу октета, весь диапазон IPv4 и минимальные "
            "различия."
        ),
        "input_format": (
            "`start` и `end` — строки с IPv4-адресами; `end >= start`."
        ),
        "output_format": "Целое число — количество адресов в интервале.",
        "entry_point": "ips_between",
        "starter_code": (
            "def ips_between(start, end):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'ips_between("10.0.0.0", "10.0.0.50")',
        "cases": [
            (["10.0.0.0", "10.0.0.50"], 50),
            (["20.0.0.10", "20.0.1.0"], 246),
            (["1.0.0.0", "1.0.0.0"], 0),
            (["0.0.0.0", "255.255.255.255"], 4294967295),
            (["10.0.0.0", "10.0.1.0"], 256),
            (["1.2.3.4", "1.2.3.5"], 1),
        ],
        "solver": ips_between,
    },
    {
        "title": "int32 в IPv4",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «int32 to IPv4».\n\n"
            "## Что нужно сделать\n\n"
            "Дано беззнаковое 32-битное целое число `int32`. Верните его "
            "представление в виде IPv4-адреса: четыре десятичных октета, "
            "разделённых точками, без ведущих нулей.\n\n"
            "## Пример\n\n"
            "`int32_to_ip(2154959208)` → `\"128.114.17.104\"`\n\n"
            "## Что проверяется\n\n"
            "Функция `int32_to_ip(int32)` возвращает строку и ничего не "
            "печатает. Проверяются ноль, максимальное значение, числа, "
            "дающие нули в октетах, и значение, где меняется только "
            "последний октет."
        ),
        "input_format": "`int32` — целое число от 0 до 4294967295.",
        "output_format": "Строка с IPv4-адресом.",
        "entry_point": "int32_to_ip",
        "starter_code": (
            "def int32_to_ip(int32):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "int32_to_ip(2154959208)",
        "cases": [
            ([2154959208], "128.114.17.104"),
            ([0], "0.0.0.0"),
            ([2149583361], "128.32.10.1"),
            ([32], "0.0.0.32"),
            ([4294967295], "255.255.255.255"),
            ([16777216], "1.0.0.0"),
        ],
        "solver": int32_to_ip,
    },
    {
        "title": "Вес числа",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Weight for weight».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text` с натуральными числами, разделёнными "
            "пробелами. «Вес» числа — сумма его цифр. Отсортируйте числа по "
            "возрастанию веса. Если веса равны, сравнивайте числа как "
            "строки в лексикографическом порядке. Верните числа через один "
            "пробел в новом порядке; повторяющиеся числа сохраняются.\n\n"
            "## Пример\n\n"
            '`order_weight("103 123 4444 99 2000")` → '
            '`"2000 103 123 4444 99"`\n\n'
            "## Что проверяется\n\n"
            "Функция `order_weight(text)` возвращает строку и ничего не "
            "печатает. Проверяются одинаковые веса, числа с ведущими "
            "единицами и нулями, а также длинные последовательности."
        ),
        "input_format": (
            "`text` — строка с натуральными числами, разделёнными пробелами."
        ),
        "output_format": "Строка с числами в новом порядке через пробел.",
        "entry_point": "order_weight",
        "starter_code": (
            "def order_weight(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'order_weight("103 123 4444 99 2000")',
        "cases": [
            (["103 123 4444 99 2000"], "2000 103 123 4444 99"),
            (
                ["2000 10003 1234000 44444444 9999 11 11 22 123"],
                "11 11 2000 10003 22 123 1234000 44444444 9999",
            ),
            (["1 2 3 4"], "1 2 3 4"),
            (["10 100 1000"], "10 100 1000"),
            (["99 180 9"], "180 9 99"),
            (
                ["56 65 74 100 99 68 86 180 90"],
                "100 180 90 56 65 74 68 86 99",
            ),
        ],
        "solver": order_weight,
    },
    {
        "title": "Где мои анаграммы?",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Where my anagrams at?».\n\n"
            "## Что нужно сделать\n\n"
            "Дано слово `word` и список слов `words`. Верните список слов "
            "из `words`, которые являются анаграммами слова `word`: состоят "
            "из тех же букв с той же кратностью. Порядок слов в результате "
            "должен совпадать с порядком в исходном списке. Все строки "
            "состоят из строчных латинских букв.\n\n"
            "## Пример\n\n"
            '`anagrams("abba", ["aabb", "abcd", "bbaa", "dada"])` → '
            "`['aabb', 'bbaa']`\n\n"
            "## Что проверяется\n\n"
            "Функция `anagrams(word, words)` возвращает список и ничего не "
            "печатает. Проверяются пустое слово, пустой список, повторяющиеся "
            "анаграммы и слова, которые не являются анаграммами."
        ),
        "input_format": (
            "`word` — строка; `words` — список строк; все строки из "
            "строчных латинских букв."
        ),
        "output_format": "Список анаграмм в исходном порядке.",
        "entry_point": "anagrams",
        "starter_code": (
            "def anagrams(word, words):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'anagrams("abba", ["aabb", "abcd", "bbaa", "dada"])',
        "cases": [
            (["abba", ["aabb", "abcd", "bbaa", "dada"]], ["aabb", "bbaa"]),
            (
                ["racer", ["crazer", "carer", "racar", "caers", "racer"]],
                ["carer", "racer"],
            ),
            (
                ["laser", ["lazing", "lazing", "lacer", "laser", "saler"]],
                ["laser", "saler"],
            ),
            (["", ["", "a"]], [""]),
            (["a", ["a", "b", "a"]], ["a", "a"]),
            (["abc", []], []),
        ],
        "solver": anagrams,
    },
    {
        "title": "Наименьшее общее кратное",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Least Common Multiple».\n\n"
            "## Что нужно сделать\n\n"
            "Дано два или больше натуральных чисел. Верните их наименьшее "
            "общее кратное (НОК). Функция принимает произвольное число "
            "позиционных аргументов.\n\n"
            "## Пример\n\n"
            "`lcm(4, 6)` → `12`\n\n"
            "## Что проверяется\n\n"
            "Функция `lcm(*numbers)` возвращает целое число и ничего не "
            "печатает. Проверяются два и три аргумента, взаимно простые "
            "числа, единицы и случай, когда одно число делится на другое."
        ),
        "input_format": (
            "`numbers` — два или больше натуральных чисел, переданных как "
            "отдельные аргументы."
        ),
        "output_format": "Целое число — НОК всех аргументов.",
        "entry_point": "lcm",
        "starter_code": (
            "def lcm(*numbers):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "lcm(4, 6)",
        "cases": [
            ([4, 6], 12),
            ([2, 3, 4], 12),
            ([21, 6], 42),
            ([5, 7, 11], 385),
            ([1, 1], 1),
            ([12, 15, 20], 60),
        ],
        "solver": lcm,
    },
    {
        "title": "Иосиф Флавий",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Josephus Survivor».\n\n"
            "## Что нужно сделать\n\n"
            "В кругу стоят `n` человек с номерами от 1 до `n`. Счёт "
            "начинается с человека номер 1; каждого `k`-го человека "
            "удаляют из круга, после чего счёт продолжается со следующего "
            "за удалённым. Верните номер последнего оставшегося человека.\n\n"
            "## Пример\n\n"
            "`josephus_survivor(7, 3)` → `4`\n\n"
            "## Что проверяется\n\n"
            "Функция `josephus_survivor(n, k)` возвращает целое число и "
            "ничего не печатает. Проверяются один человек, шаг 1, шаг "
            "больше числа людей и большие значения `n` и `k`."
        ),
        "input_format": "`n` и `k` — натуральные числа; `n >= 1`.",
        "output_format": "Целое число — номер выжившего (от 1 до `n`).",
        "entry_point": "josephus_survivor",
        "starter_code": (
            "def josephus_survivor(n, k):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "josephus_survivor(7, 3)",
        "cases": [
            ([7, 3], 4),
            ([11, 19], 10),
            ([1, 300], 1),
            ([14, 2], 13),
            ([100, 1], 100),
            ([7, 7], 5),
        ],
        "solver": josephus_survivor,
    },
    {
        "title": "Спираль по часовой стрелке",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «The Clockwise Spiral».\n\n"
            "## Что нужно сделать\n\n"
            "Дано целое число `n`. Постройте квадратную матрицу `n × n`, "
            "заполненную числами от 1 до `n²` по спирали по часовой "
            "стрелке. Заполнение начинается в левом верхнем углу и идёт "
            "вправо. Верните матрицу как список списков. Если `n <= 0`, "
            "верните пустой список.\n\n"
            "## Пример\n\n"
            "`create_spiral(3)` → `[[1, 2, 3], [8, 9, 4], [7, 6, 5]]`\n\n"
            "## Что проверяется\n\n"
            "Функция `create_spiral(n)` возвращает список списков и ничего "
            "не печатает. Проверяются `n = 1`, чётные и нечётные размеры, "
            "большая матрица и неположительное `n`."
        ),
        "input_format": "`n` — целое число; может быть неположительным.",
        "output_format": (
            "Матрица `n × n` со спиральным заполнением или `[]` при "
            "`n <= 0`."
        ),
        "entry_point": "create_spiral",
        "starter_code": (
            "def create_spiral(n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "create_spiral(3)",
        "cases": [
            ([3], [[1, 2, 3], [8, 9, 4], [7, 6, 5]]),
            ([1], [[1]]),
            ([2], [[1, 2], [4, 3]]),
            (
                [4],
                [
                    [1, 2, 3, 4],
                    [12, 13, 14, 5],
                    [11, 16, 15, 6],
                    [10, 9, 8, 7],
                ],
            ),
            (
                [5],
                [
                    [1, 2, 3, 4, 5],
                    [16, 17, 18, 19, 6],
                    [15, 24, 25, 20, 7],
                    [14, 23, 22, 21, 8],
                    [13, 12, 11, 10, 9],
                ],
            ),
            ([0], []),
        ],
        "solver": create_spiral,
    },
    {
        "title": "Простая дробь в смешанное число",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Simple fraction to mixed "
            "number converter».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `fraction` вида `\"a/b\"`, где `a` и `b` — целые "
            "числа, а `b` не равно нулю. Сократите дробь и запишите её в "
            "виде смешанного числа: целая часть, пробел, правильная дробь. "
            "Если дробь сокращается до целого числа, верните только целую "
            "часть. Если целая часть равна нулю, верните только правильную "
            "дробь. Знак минус ставится перед всей записью. Для нулевого "
            "числителя верните `\"0\"`.\n\n"
            "## Пример\n\n"
            '`mixed_fraction("42/9")` → `"4 2/3"`\n\n'
            "## Что проверяется\n\n"
            "Функция `mixed_fraction(fraction)` возвращает строку и ничего "
            "не печатает. Проверяются сократимые дроби, целые значения, "
            "отрицательные дроби, ноль и обыкновенная правильная дробь."
        ),
        "input_format": (
            "`fraction` — строка `\"a/b\"` с целыми `a` и `b`, `b != 0`."
        ),
        "output_format": "Строка с сокращённым смешанным числом.",
        "entry_point": "mixed_fraction",
        "starter_code": (
            "def mixed_fraction(fraction):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'mixed_fraction("42/9")',
        "cases": [
            (["42/9"], "4 2/3"),
            (["6/3"], "2"),
            (["-10/7"], "-1 3/7"),
            (["0/2"], "0"),
            (["7/3"], "2 1/3"),
            (["-4/6"], "-2/3"),
        ],
        "solver": mixed_fraction,
    },
    {
        "title": "Сумма пар",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Sum of Pairs».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список целых чисел `ints` и целое число `s`. Найдите "
            "первую пару различных элементов списка, сумма которых равна "
            "`s`, и верните её как `[первый, второй]`. Первой считается "
            "пара, у которой второй элемент имеет наименьший индекс. Если "
            "подходящей пары нет, верните `None`.\n\n"
            "## Пример\n\n"
            "`sum_pairs([11, 3, 7, 5], 10)` → `[3, 7]`\n\n"
            "## Что проверяется\n\n"
            "Функция `sum_pairs(ints, s)` возвращает список или `None` и "
            "ничего не печатает. Проверяются пара из двух элементов, "
            "отсутствие пары, повторяющиеся числа, ноль и два одинаковых "
            "значения в разных позициях."
        ),
        "input_format": (
            "`ints` — список целых чисел; `s` — целое число."
        ),
        "output_format": (
            "Список из двух чисел `[a, b]`, где `a + b == s`, или `None`."
        ),
        "entry_point": "sum_pairs",
        "starter_code": (
            "def sum_pairs(ints, s):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "sum_pairs([11, 3, 7, 5], 10)",
        "cases": [
            ([[11, 3, 7, 5], 10], [3, 7]),
            ([[4, 3, 2, 3, 4], 6], [4, 2]),
            ([[1, 4, 8, 7, 3, 15], 8], [1, 7]),
            ([[1, 2], 3], [1, 2]),
            ([[1], 2], None),
            ([[0, 0, 1], 0], [0, 0]),
        ],
        "solver": sum_pairs,
    },
    {
        "title": "Разложение факториала",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Factorial decomposition».\n\n"
            "## Что нужно сделать\n\n"
            "Дано целое число `n >= 2`. Разложите `n!` на простые "
            "множители и верните строку с разложением. Каждый простой "
            "множитель записывается как `p` или `p^k`, где `k` — его "
            "степень; множители заключаются в круглые скобки и разделяются "
            "строкой `\" * \"`. Простые множители идут по возрастанию.\n\n"
            "## Пример\n\n"
            "`decomp(5)` → `\"2^3 * 3 * 5\"`\n\n"
            "## Что проверяется\n\n"
            "Функция `decomp(n)` возвращает строку и ничего не печатает. "
            "Проверяются простое число, степень двойки, небольшие "
            "факториалы и `n = 25` с большим количеством множителей."
        ),
        "input_format": "`n` — целое число от 2 до 10 000.",
        "output_format": (
            "Строка с разложением `n!` на простые множители в указанном "
            "формате."
        ),
        "entry_point": "decomp",
        "starter_code": (
            "def decomp(n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "decomp(5)",
        "cases": [
            ([5], "2^3 * 3 * 5"),
            ([2], "2"),
            ([10], "2^8 * 3^4 * 5^2 * 7"),
            ([17], "2^15 * 3^6 * 5^3 * 7^2 * 11 * 13 * 17"),
            (
                [22],
                "2^19 * 3^9 * 5^4 * 7^3 * 11^2 * 13 * 17 * 19",
            ),
            (
                [25],
                "2^22 * 3^10 * 5^6 * 7^3 * 11^2 * 13 * 17 * 19 * 23",
            ),
        ],
        "solver": decomp,
    },
    {
        "title": "Двойная кола",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Double Cola».\n\n"
            "## Что нужно сделать\n\n"
            "В очереди за колой стоят пять человек; их имена заданы в "
            "списке `names` в порядке очереди. Первый человек берёт банку, "
            "выпивает её и встаёт в конец очереди дважды (то есть "
            "размножается). Затем то же делает следующий, и так далее. "
            "Дано натуральное число `r`. Верните имя человека, который "
            "возьмёт `r`-ю банку.\n\n"
            "## Пример\n\n"
            '`who_is_next(["Sheldon", "Leonard", "Penny", "Rajesh", '
            '"Howard"], 1)` → `"Sheldon"`\n\n'
            "## Что проверяется\n\n"
            "Функция `who_is_next(names, r)` возвращает строку и ничего не "
            "печатает. Проверяются первые банки, конец первого круга, "
            "очень большое `r` и очередь из пяти человек с другими "
            "именами."
        ),
        "input_format": (
            "`names` — список из пяти строк; `r` — натуральное число."
        ),
        "output_format": "Имя человека, который возьмёт `r`-ю банку.",
        "entry_point": "who_is_next",
        "starter_code": (
            "def who_is_next(names, r):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": (
            'who_is_next(["Sheldon", "Leonard", "Penny", "Rajesh", '
            '"Howard"], 1)'
        ),
        "cases": [
            (
                [
                    ["Sheldon", "Leonard", "Penny", "Rajesh", "Howard"],
                    1,
                ],
                "Sheldon",
            ),
            (
                [
                    ["Sheldon", "Leonard", "Penny", "Rajesh", "Howard"],
                    52,
                ],
                "Penny",
            ),
            (
                [
                    ["Sheldon", "Leonard", "Penny", "Rajesh", "Howard"],
                    7230702951,
                ],
                "Leonard",
            ),
            ([["A", "B", "C", "D", "E"], 6], "A"),
            ([["A", "B", "C", "D", "E"], 5], "E"),
            ([["A", "B", "C", "D", "E"], 100], "B"),
        ],
        "solver": who_is_next,
    },
    {
        "title": "Инкремент строки",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «String incrementer».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text`. Если она заканчивается числом, увеличьте "
            "это число на 1, сохранив ведущие нули и ширину числа. Если при "
            "увеличении число становится длиннее, лишние ведущие нули "
            "отбрасываются: `\"foo9\"` превращается в `\"foo10\"`, а "
            "`\"foo099\"` — в `\"foo100\"`. Если строка не заканчивается "
            "цифрой, припишите к ней `\"1\"`. Пустая строка даёт `\"1\"`.\n\n"
            "## Пример\n\n"
            '`increment_string("foo")` → `"foo1"`\n\n'
            "## Что проверяется\n\n"
            "Функция `increment_string(text)` возвращает строку и ничего не "
            "печатает. Проверяются ведущие нули, рост разрядности, строка "
            "без цифр, цифры в середине и пустая строка."
        ),
        "input_format": (
            "`text` — строка из строчных латинских букв и цифр; может быть "
            "пустой."
        ),
        "output_format": "Новая строка с увеличенным числовым окончанием.",
        "entry_point": "increment_string",
        "starter_code": (
            "def increment_string(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'increment_string("foo")',
        "cases": [
            (["foo"], "foo1"),
            (["foobar23"], "foobar24"),
            (["foo0042"], "foo0043"),
            (["foo9"], "foo10"),
            (["foo099"], "foo100"),
            ([""], "1"),
        ],
        "solver": increment_string,
    },
    {
        "title": "Диофантово уравнение",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Diophantine Equation».\n\n"
            "## Что нужно сделать\n\n"
            "Дано натуральное число `n`. Найдите все пары положительных "
            "целых чисел `(x, y)`, удовлетворяющие уравнению "
            "`x² - 4*y² = n`. Верните список пар `[x, y]`, упорядоченный по "
            "убыванию `x`. Если решений нет, верните пустой список.\n\n"
            "## Пример\n\n"
            "`sol_equa(9001)` → `[[4501, 2250]]`\n\n"
            "## Что проверяется\n\n"
            "Функция `sol_equa(n)` возвращает список списков и ничего не "
            "печатает. Проверяются отсутствие решений, одно решение, "
            "несколько решений и число 90005 с четырьмя парами."
        ),
        "input_format": "`n` — натуральное число.",
        "output_format": (
            "Список пар `[x, y]`, отсортированный по убыванию `x`, или `[]`."
        ),
        "entry_point": "sol_equa",
        "starter_code": (
            "def sol_equa(n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "sol_equa(9001)",
        "cases": [
            ([9001], [[4501, 2250]]),
            (
                [90005],
                [[45003, 22501], [9003, 4499], [981, 467], [309, 37]],
            ),
            ([5], [[3, 1]]),
            ([12], [[4, 1]]),
            ([65], [[33, 16], [9, 2]]),
            ([3], []),
        ],
        "solver": sol_equa,
    },
    {
        "title": "Пары друзей",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Buddy Pairs».\n\n"
            "## Что нужно сделать\n\n"
            "Назовём числом друзей `S(m)` сумму собственных делителей `m`, "
            "которые больше 1: всех делителей, кроме 1 и самого `m`. Два "
            "разных числа `m` и `n` — друзья, если `S(m) = n` и "
            "`S(n) = m`. Даны числа `start` и `limit`. Найдите первое "
            "`m` в диапазоне от `start` до `limit` включительно, у "
            "которого есть друг `n > m`, и верните `[m, n]`. Если такой "
            "пары нет, верните строку `\"Nothing\"`. Друг `n` может быть "
            "больше `limit`.\n\n"
            "## Пример\n\n"
            "`buddy(10, 50)` → `[48, 75]`\n\n"
            "## Что проверяется\n\n"
            "Функция `buddy(start, limit)` возвращает список или строку и "
            "ничего не печатает. Проверяются отсутствие пары, несколько "
            "известных пар и большие диапазоны, где нужен эффективный "
            "подсчёт суммы делителей."
        ),
        "input_format": (
            "`start` и `limit` — натуральные числа; `start <= limit`."
        ),
        "output_format": (
            "Список `[m, n]` с `m < n` или строка `\"Nothing\"`."
        ),
        "entry_point": "buddy",
        "starter_code": (
            "def buddy(start, limit):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "buddy(10, 50)",
        "cases": [
            ([10, 50], [48, 75]),
            ([2177, 4357], "Nothing"),
            ([57345, 90061], [62744, 75495]),
            ([1071625, 1103735], [1081184, 1331967]),
            ([100, 500], [140, 195]),
            ([1, 47], "Nothing"),
        ],
        "solver": buddy,
    },
    {
        "title": "Поиск пиков",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Pick peaks».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список целых чисел `arr`. Пик — элемент, который строго "
            "больше соседей слева и справа. Если несколько одинаковых "
            "элементов подряд образуют плато-пик, верните позицию первого "
            "элемента плато. Элементы на краях списка пиками не считаются. "
            "Верните словарь `{\"pos\": [...], \"peaks\": [...]}` с "
            "позициями и значениями пиков.\n\n"
            "## Пример\n\n"
            "`pick_peaks([1, 2, 3, 6, 4, 1, 2, 3, 2, 1, 2, 3])` → "
            "`{'pos': [3, 7], 'peaks': [6, 3]}`\n\n"
            "## Что проверяется\n\n"
            "Функция `pick_peaks(arr)` возвращает словарь и ничего не "
            "печатает. Проверяются отсутствие пиков, пик на плато, "
            "нисходящее плато, пики на краях и несколько пиков подряд."
        ),
        "input_format": "`arr` — список целых чисел; может быть пустым.",
        "output_format": (
            "Словарь с ключами `pos` и `peaks` — списками одинаковой длины."
        ),
        "entry_point": "pick_peaks",
        "starter_code": (
            "def pick_peaks(arr):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "pick_peaks([1, 2, 3, 6, 4, 1, 2, 3, 2, 1, 2, 3])",
        "cases": [
            (
                [[1, 2, 3, 6, 4, 1, 2, 3, 2, 1, 2, 3]],
                {"pos": [3, 7], "peaks": [6, 3]},
            ),
            ([[1, 2, 2, 2, 1]], {"pos": [1], "peaks": [2]}),
            ([[3, 2, 2, 2, 1]], {"pos": [], "peaks": []}),
            ([[1, 2, 3]], {"pos": [], "peaks": []}),
            ([[3, 2, 1]], {"pos": [], "peaks": []}),
            ([[1, 3, 3, 2]], {"pos": [1], "peaks": [3]}),
        ],
        "solver": pick_peaks,
    },
    {
        "title": "Общие знаменатели",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Common Denominators».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список дробей `fractions`, где каждая дробь — пара "
            "`[числитель, знаменатель]`. Приведите все дроби к общему "
            "знаменателю, равному наименьшему общему кратному исходных "
            "знаменателей, и верните новый список пар в исходном порядке. "
            "Для пустого списка верните `[]`. Сами дроби сокращать не "
            "нужно — нужно только привести их к общему знаменателю.\n\n"
            "## Пример\n\n"
            "`convert_fracts([[1, 2], [1, 3], [1, 4]])` → "
            "`[[6, 12], [4, 12], [3, 12]]`\n\n"
            "## Что проверяется\n\n"
            "Функция `convert_fracts(fractions)` возвращает список пар и "
            "ничего не печатает. Проверяются одна дробь, пустой список, "
            "взаимно простые знаменатели и известный пример с тремя "
            "дробями."
        ),
        "input_format": (
            "`fractions` — список пар `[numerator, denominator]` с "
            "положительными знаменателями; может быть пустым."
        ),
        "output_format": (
            "Список пар `[new_numerator, common_denominator]` в исходном "
            "порядке."
        ),
        "entry_point": "convert_fracts",
        "starter_code": (
            "def convert_fracts(fractions):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "convert_fracts([[1, 2], [1, 3], [1, 4]])",
        "cases": [
            (
                [[[1, 2], [1, 3], [1, 4]]],
                [[6, 12], [4, 12], [3, 12]],
            ),
            (
                [[[69, 130], [87, 1310], [3, 4]]],
                [[18078, 34060], [2262, 34060], [25545, 34060]],
            ),
            ([[[1, 2]]], [[1, 2]]),
            ([[]], []),
            ([[[2, 3], [5, 7]]], [[14, 21], [15, 21]]),
            ([[[3, 4], [1, 2]]], [[3, 4], [2, 4]]),
        ],
        "solver": convert_fracts,
    },
    {
        "title": "Простые множители",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Primes in numbers».\n\n"
            "## Что нужно сделать\n\n"
            "Дано натуральное число `n`. Разложите его на простые множители "
            "и верните строку в формате `(p1**k1)(p2**k2)...`, где "
            "`p1 < p2 < ...` — простые числа, а `k` — их степени. Если "
            "степень равна единице, `**1` не пишется. Для `n = 1` верните "
            "пустую строку.\n\n"
            "## Пример\n\n"
            "`prime_factors(7775460)` → "
            "`\"(2**2)(3**3)(5)(7)(11**2)(17)\"`\n\n"
            "## Что проверяется\n\n"
            "Функция `prime_factors(n)` возвращает строку и ничего не "
            "печатает. Проверяются простое число, степень двойки, "
            "несколько простых множителей и `n = 1`."
        ),
        "input_format": "`n` — целое число от 1 до 10^12.",
        "output_format": (
            "Строка с разложением на простые множители в указанном "
            "формате."
        ),
        "entry_point": "prime_factors",
        "starter_code": (
            "def prime_factors(n):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "prime_factors(7775460)",
        "cases": [
            ([7775460], "(2**2)(3**3)(5)(7)(11**2)(17)"),
            ([86240], "(2**5)(5)(7**2)(11)"),
            ([2], "(2)"),
            ([17], "(17)"),
            ([100], "(2**2)(5**2)"),
            ([1], ""),
        ],
        "solver": prime_factors,
    },
]


def build_tasks() -> tuple[list[dict[str, Any]], dict[str, Callable[[str], str]]]:
    tasks: list[dict[str, Any]] = []
    solvers: dict[str, Callable[[str], str]] = {}
    for number, spec in enumerate(SPECS, start=FIRST_NUMBER):
        block = BLOCK
        tests = []
        for args, expected in spec["cases"]:
            actual = spec["solver"](*args)
            if actual != expected:
                raise ValueError(
                    f"{block}-{number:02d}: expected {expected!r}, "
                    f"got {actual!r}"
                )
            tests.append(
                {"input": raw_args(args), "output": canonical(expected)}
            )
        if len(tests) != 6:
            raise ValueError(f"{block}-{number:02d}: expected 6 tests")
        if len({test["input"] for test in tests}) != 6:
            raise ValueError(f"{block}-{number:02d}: duplicate test arguments")
        if tests[0]["input"] != raw_args(spec["cases"][0][0]):
            raise ValueError(f"{block}-{number:02d}: sample is not first")
        sample_output = public(spec["cases"][0][1])
        task = {
            "id": f"{block}-{number:02d}",
            "block": block,
            "block_title": BLOCK_TITLE,
            "number": number,
            "code": f"{CODE}-{number}",
            "title": spec["title"],
            "statement": spec["statement"],
            "input_format": spec["input_format"],
            "output_format": spec["output_format"],
            "sample_input": spec["sample_call"],
            "sample_output": sample_output,
            "tests": tests,
            "mode": "function",
            "entry_point": spec["entry_point"],
            "starter_code": spec["starter_code"],
            "time_limit_seconds": 8,
            "budget_seconds": 30,
            "course": "CodeWars",
            "lesson": LESSON,
        }
        tasks.append(task)
        solvers[task["id"]] = (
            lambda raw, solver=spec["solver"]: canonical(
                solver(*json.loads(raw))
            )
        )
    return tasks, solvers


def main() -> None:
    tasks, solvers = build_tasks()
    expected_count = LAST_NUMBER - FIRST_NUMBER + 1
    if len(tasks) != expected_count:
        raise ValueError(f"expected {expected_count} tasks, got {len(tasks)}")
    expected_ids = [
        f"{BLOCK}-{number:02d}"
        for number in range(FIRST_NUMBER, LAST_NUMBER + 1)
    ]
    if [task["id"] for task in tasks] != expected_ids:
        raise ValueError("task ids must be cw-5kyu-11..cw-5kyu-35")
    if [task["number"] for task in tasks] != list(
        range(FIRST_NUMBER, LAST_NUMBER + 1)
    ):
        raise ValueError("task numbers must be 11..35")
    if [task["code"] for task in tasks] != [
        f"{CODE}-{number}"
        for number in range(FIRST_NUMBER, LAST_NUMBER + 1)
    ]:
        raise ValueError("task codes must be CW5-11..CW5-35")
    if len({task["id"] for task in tasks}) != expected_count:
        raise ValueError("duplicate task ids")
    if len({task["entry_point"] for task in tasks}) != expected_count:
        raise ValueError("duplicate entry points")

    total = 0
    expected_keys = {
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
        "course",
        "lesson",
    }
    for task in tasks:
        if set(task) != expected_keys:
            raise ValueError(
                f"{task['id']}: unexpected keys {sorted(set(task) ^ expected_keys)}"
            )
        if task["block"] != BLOCK or task["block_title"] != BLOCK_TITLE:
            raise ValueError(f"{task['id']}: wrong block metadata")
        if task["mode"] != "function":
            raise ValueError(f"{task['id']}: mode must be function")
        if task["time_limit_seconds"] != 8 or task["budget_seconds"] != 30:
            raise ValueError(f"{task['id']}: wrong limits")
        if task["course"] != "CodeWars" or task["lesson"] != LESSON:
            raise ValueError(f"{task['id']}: wrong course metadata")
        statement = task["statement"]
        if not statement.startswith("По мотивам ката CodeWars 5 kyu «"):
            raise ValueError(f"{task['id']}: bad statement prefix")
        for heading in (
            "## Что нужно сделать",
            "## Пример",
            "## Что проверяется",
        ):
            if heading not in statement:
                raise ValueError(
                    f"{task['id']}: missing statement section {heading!r}"
                )
        if len(task["tests"]) != 6:
            raise ValueError(f"{task['id']}: expected 6 tests")
        inputs = [case["input"] for case in task["tests"]]
        if len(set(inputs)) != 6:
            raise ValueError(f"{task['id']}: duplicate inputs")
        for case in task["tests"]:
            actual = solvers[task["id"]](case["input"])
            if actual != case["output"]:
                raise ValueError(
                    f"{task['id']}: solver mismatch for {case['input']}"
                )
            total += 1
        print(
            f"{task['id']} {task['code']} {task['entry_point']}: "
            f"{len(task['tests'])} tests OK"
        )
    print(f"tasks: {len(tasks)}")
    print(f"tests: {total}")
    print("unique inputs per task: 6/6")
    print("validation: OK")


if __name__ == "__main__":
    main()
