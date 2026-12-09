"""Build the second part of the CodeWars 6 kyu task pack.

Eight real CodeWars 6 kyu katas adapted to the same function-return harness as
``build_codewars_pack.py``. The module never writes files: it returns task
dictionaries and reference solvers so the main pack builder can merge them.

Run a quick self-check:
    uv run python app/content/build_codewars_6kyu.py
"""

from __future__ import annotations

import ast
import json
from collections.abc import Callable
from typing import Any

BLOCK = "cw-6kyu"
BLOCK_TITLE = "6 kyu"
LESSON = "6 kyu"
FIRST_NUMBER = 3
SOURCE = "https://www.codewars.com/kata/"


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


def likes(names: list[str]) -> str:
    if not names:
        return "no one likes this"
    if len(names) == 1:
        return f"{names[0]} likes this"
    if len(names) == 2:
        return f"{names[0]} and {names[1]} like this"
    if len(names) == 3:
        return f"{names[0]}, {names[1]} and {names[2]} like this"
    return f"{names[0]}, {names[1]} and {len(names) - 2} others like this"


def create_phone_number(digits: list[int]) -> str:
    return (
        f"({digits[0]}{digits[1]}{digits[2]}) "
        f"{digits[3]}{digits[4]}{digits[5]}-"
        f"{digits[6]}{digits[7]}{digits[8]}{digits[9]}"
    )


def count_bits(number: int) -> int:
    return (number).bit_count()


def array_diff(a: list[int], b: list[int]) -> list[int]:
    excluded = set(b)
    return [item for item in a if item not in excluded]


def duplicate_encode(word: str) -> str:
    lowered = word.lower()
    counts: dict[str, int] = {}
    for character in lowered:
        counts[character] = counts.get(character, 0) + 1
    return "".join("(" if counts[character] == 1 else ")" for character in lowered)


def is_valid_walk(walk: list[str]) -> bool:
    return (
        len(walk) == 10
        and walk.count("n") == walk.count("s")
        and walk.count("e") == walk.count("w")
    )


def duplicate_count(text: str) -> int:
    lowered = text.lower()
    return sum(lowered.count(character) > 1 for character in set(lowered))


def persistence(number: int) -> int:
    steps = 0
    while number >= 10:
        product = 1
        for digit in str(number):
            product *= int(digit)
        number = product
        steps += 1
    return steps


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------

SPECS: list[dict[str, Any]] = [
    {
        "title": "Кто это любит?",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Кто это любит?».\n\n"
            "Функция `likes(names)` получает список имён людей, которым "
            "понравилась публикация, и возвращает готовую фразу на английском "
            "языке.\n\n"
            "## Что нужно сделать\n\n"
            "Постройте строку по правилам:\n"
            "- пустой список — `no one likes this`;\n"
            "- одно имя — `<имя> likes this`;\n"
            "- два имени — `<имя1> and <имя2> like this`;\n"
            "- три имени — `<имя1>, <имя2> and <имя3> like this`;\n"
            "- четыре имени и больше — `<имя1>, <имя2> and <N> others like this`, "
            "где `N` — количество имён после первых двух.\n\n"
            "Порядок имён сохраняется. Функция возвращает строку, а не печатает "
            "её.\n\n"
            "## Пример\n\n"
            "```python\n"
            'likes(["Peter"])\n'
            '# "Peter likes this"\n\n'
            'likes(["Alex", "Jacob", "Mark", "Max"])\n'
            '# "Alex, Jacob and 2 others like this"\n'
            "```\n\n"
            "## Что проверяется\n\n"
            "- все пять веток: 0, 1, 2, 3 и 4+ имён;\n"
            "- точные формулировки и расстановка запятых;\n"
            "- сохранение порядка имён;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": "`names` — список строк с именами; список может быть пустым.",
        "output_format": "Строка с фразой на английском языке.",
        "entry_point": "likes",
        "starter_code": "def likes(names):\n    # ваш код\n    pass\n",
        "sample_call": 'likes(["Peter"])',
        "cases": [
            ([["Peter"]], "Peter likes this"),
            ([[]], "no one likes this"),
            ([["Jacob", "Alex"]], "Jacob and Alex like this"),
            ([["Max", "John", "Mark"]], "Max, John and Mark like this"),
            (
                [["Alex", "Jacob", "Mark", "Max"]],
                "Alex, Jacob and 2 others like this",
            ),
            (
                [["Anna", "Viktor", "Dmitry", "Elena", "Igor"]],
                "Anna, Viktor and 3 others like this",
            ),
        ],
        "solver": likes,
        "source_url": SOURCE + "5266873f46d4f5b3c8000c1a",
    },
    {
        "title": "Создать номер телефона",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Создать номер телефона».\n\n"
            "Функция `create_phone_number(digits)` получает список из ровно "
            "10 цифр и собирает из них номер телефона в американском формате.\n\n"
            "## Что нужно сделать\n\n"
            "Верните строку вида `(123) 456-7890`: первые три цифры в круглых "
            "скобках, затем пробел, следующие три цифры, дефис и последние "
            "четыре цифры. Цифры сохраняют исходный порядок, ведущие нули не "
            "отбрасываются.\n\n"
            "## Пример\n\n"
            "```python\n"
            "create_phone_number([1, 2, 3, 4, 5, 6, 7, 8, 9, 0])\n"
            '# "(123) 456-7890"\n'
            "```\n\n"
            "## Что проверяется\n\n"
            "- точный формат со скобками, пробелом и дефисом;\n"
            "- сохранение порядка цифр;\n"
            "- ведущие и повторяющиеся нули;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": "`digits` — список из ровно 10 целых чисел от 0 до 9.",
        "output_format": "Строка формата `(123) 456-7890`.",
        "entry_point": "create_phone_number",
        "starter_code": (
            "def create_phone_number(digits):\n    # ваш код\n    pass\n"
        ),
        "sample_call": "create_phone_number([1, 2, 3, 4, 5, 6, 7, 8, 9, 0])",
        "cases": [
            ([[1, 2, 3, 4, 5, 6, 7, 8, 9, 0]], "(123) 456-7890"),
            ([[0, 0, 0, 0, 0, 0, 0, 0, 0, 0]], "(000) 000-0000"),
            ([[1, 1, 1, 1, 1, 1, 1, 1, 1, 1]], "(111) 111-1111"),
            ([[9, 8, 7, 6, 5, 4, 3, 2, 1, 0]], "(987) 654-3210"),
            ([[5, 5, 5, 1, 2, 3, 4, 5, 6, 7]], "(555) 123-4567"),
            ([[0, 1, 0, 2, 0, 3, 0, 4, 0, 5]], "(010) 203-0405"),
        ],
        "solver": create_phone_number,
        "source_url": SOURCE + "525f50e3b73515a91a000175",
    },
    {
        "title": "Подсчёт битов",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Подсчёт битов».\n\n"
            "Функция `count_bits(number)` получает неотрицательное целое число "
            "и считает, сколько единиц содержится в его двоичной записи.\n\n"
            "## Что нужно сделать\n\n"
            "Переведите число в двоичную систему и верните количество битов, "
            "равных 1. Число 0 не содержит единичных битов. Встроенная функция "
            '`bin()` возвращает строку с префиксом `0b`, например '
            '`bin(10) == "0b1010"`.\n\n'
            "## Пример\n\n"
            "```python\n"
            "count_bits(1234)\n"
            "# 5\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- ноль и степени двойки;\n"
            "- числа с несколькими единичными битами;\n"
            "- многозначные числа;\n"
            "- возврат целого числа, а не вывод в консоль."
        ),
        "input_format": "`number` — неотрицательное целое число.",
        "output_format": (
            "Целое число — количество единичных битов в двоичной записи."
        ),
        "entry_point": "count_bits",
        "starter_code": "def count_bits(number):\n    # ваш код\n    pass\n",
        "sample_call": "count_bits(1234)",
        "cases": [
            ([1234], 5),
            ([0], 0),
            ([4], 1),
            ([7], 3),
            ([9], 2),
            ([10], 2),
        ],
        "solver": count_bits,
        "source_url": SOURCE + "526571aae218b8ee490006f4",
    },
    {
        "title": "Разность массивов",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Разность массивов».\n\n"
            "Функция `array_diff(a, b)` получает два списка целых чисел. Нужно "
            "вернуть копию списка `a`, из которой удалены все элементы, "
            "присутствующие в `b`.\n\n"
            "## Что нужно сделать\n\n"
            "Если значение встречается в `b`, удалите из `a` все его вхождения, "
            "а не только первое. Порядок оставшихся элементов сохраните. Если "
            "в `b` нет элементов из `a`, верните все элементы `a`. Пустые "
            "списки допустимы.\n\n"
            "## Пример\n\n"
            "```python\n"
            "array_diff([1, 2, 2], [1])\n"
            "# [2, 2]\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- удаление всех вхождений, а не только первого;\n"
            "- сохранение порядка и дубликатов, которых нет в `b`;\n"
            "- пустые списки и отрицательные числа;\n"
            "- возврат нового списка, а не вывод в консоль."
        ),
        "input_format": (
            "`a` и `b` — списки целых чисел; любой из них может быть пустым."
        ),
        "output_format": (
            "Новый список целых чисел — элементы `a`, которых нет в `b`, "
            "в исходном порядке."
        ),
        "entry_point": "array_diff",
        "starter_code": "def array_diff(a, b):\n    # ваш код\n    pass\n",
        "sample_call": "array_diff([1, 2, 2], [1])",
        "cases": [
            ([[1, 2, 2], [1]], [2, 2]),
            ([[1, 2], [1]], [2]),
            ([[1, 2, 2], [2]], [1]),
            ([[-1, 0, 1, 2], [-1, 2]], [0, 1]),
            ([[], []], []),
            ([[1, 2, 3, 3, 4], [3, 4]], [1, 2]),
        ],
        "solver": array_diff,
        "source_url": SOURCE + "523f5d21c841566fde000009",
    },
    {
        "title": "Кодировщик дубликатов",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Кодировщик дубликатов».\n\n"
            "Функция `duplicate_encode(word)` преобразует строку в строку из "
            "круглых скобок. Для каждой позиции верните `(`, если "
            "соответствующий символ встречается в строке ровно один раз, и `)`, "
            "если он встречается больше одного раза.\n\n"
            "## Что нужно сделать\n\n"
            "Сравнение идёт без учёта регистра: `A` и `a` — один и тот же "
            "символ. Длина строки и порядок символов сохраняются. Пробелы, "
            "цифры и знаки пунктуации учитываются наравне с буквами.\n\n"
            "## Пример\n\n"
            "```python\n"
            'duplicate_encode("Success")\n'
            '# ")())())"\n'
            "```\n\n"
            "## Что проверяется\n\n"
            "- одиночные и повторяющиеся символы;\n"
            "- игнорирование регистра;\n"
            "- пробелы и специальные символы;\n"
            "- точная длина результата;\n"
            "- возврат строки, а не вывод в консоль."
        ),
        "input_format": (
            "`word` — строка; регистр букв не важен при подсчёте повторов."
        ),
        "output_format": (
            "Строка из символов `(` и `)` той же длины, что и `word`."
        ),
        "entry_point": "duplicate_encode",
        "starter_code": "def duplicate_encode(word):\n    # ваш код\n    pass\n",
        "sample_call": 'duplicate_encode("Success")',
        "cases": [
            (["Success"], ")())())"),
            (["din"], "((("),
            (["recede"], "()()()"),
            (["(( @"], "))(("),
            (["Hello"], "(())("),
            (["abca"], ")(()"),
        ],
        "solver": duplicate_encode,
        "source_url": SOURCE + "54b42f9314d9229fd6000d9c",
    },
    {
        "title": "Прогулка на десять минут",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Прогулка на десять минут».\n\n"
            "Функция `is_valid_walk(walk)` получает список направлений: `n` — "
            "север, `s` — юг, `e` — восток, `w` — запад. Верните `True`, если "
            "прогулка занимает ровно 10 минут и заканчивается в точке старта, "
            "иначе `False`.\n\n"
            "## Что нужно сделать\n\n"
            "Прогулка корректна при одновременном выполнении двух условий:\n"
            "- в списке ровно 10 элементов;\n"
            "- шагов на север столько же, сколько на юг, а шагов на восток — "
            "столько же, сколько на запад.\n\n"
            "Порядок шагов не важен. Пустой список некорректен.\n\n"
            "## Пример\n\n"
            "```python\n"
            'is_valid_walk(["n", "s", "n", "s", "n", "s", "n", "s", "n", "s"])\n'
            "# True\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- ровно 10 шагов;\n"
            "- возврат в исходную точку;\n"
            "- слишком короткие и слишком длинные прогулки;\n"
            "- пустой список и дисбаланс направлений;\n"
            "- возврат `True`/`False`, а не вывод в консоль."
        ),
        "input_format": (
            "`walk` — список строк из символов `n`, `s`, `e`, `w`; список "
            "может быть пустым."
        ),
        "output_format": "Логическое значение `True` или `False`.",
        "entry_point": "is_valid_walk",
        "starter_code": "def is_valid_walk(walk):\n    # ваш код\n    pass\n",
        "sample_call": (
            'is_valid_walk(["n", "s", "n", "s", "n", "s", "n", "s", "n", "s"])'
        ),
        "cases": [
            (
                [["n", "s", "n", "s", "n", "s", "n", "s", "n", "s"]],
                True,
            ),
            (
                [["w", "e", "w", "e", "w", "e", "w", "e", "w", "e"]],
                True,
            ),
            ([["w"]], False),
            ([[]], False),
            (
                [["n", "n", "n", "s", "n", "s", "n", "s", "n", "s"]],
                False,
            ),
            (
                [["n", "s", "n", "s", "n", "s", "n", "s", "n", "s", "n", "s"]],
                False,
            ),
        ],
        "solver": is_valid_walk,
        "source_url": SOURCE + "54da539698b8a2ad76000228",
    },
    {
        "title": "Подсчёт дубликатов",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Подсчёт дубликатов».\n\n"
            "Функция `duplicate_count(text)` считает, сколько различных "
            "символов встречается в строке два раза или больше.\n\n"
            "## Что нужно сделать\n\n"
            "Регистр не важен: `a` и `A` считаются одним символом. Каждый "
            "повторяющийся символ учитывается ровно один раз, сколько бы раз "
            "он ни встретился. Если повторяющихся символов нет, верните 0; "
            "пустая строка также даёт 0.\n\n"
            "## Пример\n\n"
            "```python\n"
            'duplicate_count("aabBcde")\n'
            "# 2\n"
            "```\n\n"
            "В строке дважды встречаются `a` (с учётом `A`) и `b` (с учётом "
            "`B`), поэтому ответ 2.\n\n"
            "## Что проверяется\n\n"
            "- буквы и цифры;\n"
            "- игнорирование регистра;\n"
            "- символы, встречающиеся больше двух раз;\n"
            "- строка без повторов и пустая строка;\n"
            "- возврат целого числа, а не вывод в консоль."
        ),
        "input_format": "`text` — строка; буквы сравниваются без учёта регистра.",
        "output_format": (
            "Целое число — количество различных символов, встретившихся "
            "больше одного раза."
        ),
        "entry_point": "duplicate_count",
        "starter_code": "def duplicate_count(text):\n    # ваш код\n    pass\n",
        "sample_call": 'duplicate_count("aabBcde")',
        "cases": [
            (["aabBcde"], 2),
            (["abcde"], 0),
            (["aabbcde"], 2),
            (["Indivisibilities"], 2),
            (["aA11"], 2),
            (["112233"], 3),
        ],
        "solver": duplicate_count,
        "source_url": SOURCE + "54bf1c2cd5b56cc47f0007a1",
    },
    {
        "title": "Настойчивый жук",
        "statement": (
            "По мотивам ката CodeWars 6 kyu «Настойчивый жук».\n\n"
            "Функция `persistence(number)` получает неотрицательное целое "
            "число и возвращает количество умножений его цифр, необходимых, "
            "чтобы получить однозначное число.\n\n"
            "## Что нужно сделать\n\n"
            "На каждом шаге перемножьте все цифры текущего числа. Повторяйте, "
            "пока результат не станет меньше 10. Верните число выполненных "
            "умножений. Если число уже однозначное, верните 0.\n\n"
            "Например, для 39: `3 * 9 = 27`, затем `2 * 7 = 14`, затем "
            "`1 * 4 = 4`. Получилось три умножения.\n\n"
            "## Пример\n\n"
            "```python\n"
            "persistence(39)\n"
            "# 3\n\n"
            "persistence(999)\n"
            "# 4\n"
            "```\n\n"
            "## Что проверяется\n\n"
            "- однозначные числа, включая 0;\n"
            "- числа с нулём внутри;\n"
            "- многократные умножения и очень большое число;\n"
            "- возврат целого числа, а не вывод в консоль."
        ),
        "input_format": "`number` — неотрицательное целое число.",
        "output_format": "Целое число — количество шагов умножения цифр.",
        "entry_point": "persistence",
        "starter_code": "def persistence(number):\n    # ваш код\n    pass\n",
        "sample_call": "persistence(39)",
        "cases": [
            ([39], 3),
            ([4], 0),
            ([25], 2),
            ([999], 4),
            ([10], 1),
            ([277777788888899], 11),
        ],
        "solver": persistence,
        "source_url": SOURCE + "55bf01e5a717a0d57e0000ec",
    },
]


def build_tasks() -> tuple[list[dict[str, Any]], dict[str, Callable[[str], str]]]:
    tasks: list[dict[str, Any]] = []
    solvers: dict[str, Callable[[str], str]] = {}
    for offset, spec in enumerate(SPECS):
        number = FIRST_NUMBER + offset
        task_id = f"{BLOCK}-{number:02d}"
        entry_point = spec["entry_point"]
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
            "source_url": spec["source_url"],
            "course": "CodeWars",
            "lesson": LESSON,
        }
        tasks.append(task)
        solvers[task_id] = (
            lambda raw, solver=spec["solver"]: canonical(
                solver(*json.loads(raw))
            )
        )
    if len(tasks) != 8:
        raise ValueError("expected 8 tasks")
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
