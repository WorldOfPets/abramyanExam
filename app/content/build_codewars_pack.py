"""Build and validate the offline CodeWars-style task pack.

The reference solvers live only in this development script. The generated
``tasks_codewars.json`` follows the public task schema used by ``tasks.json``
and contains no solutions.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path

OUT = Path(__file__).with_name("tasks_codewars.json")

SECTIONS = [
    ("cw-fund", "Fundamentals"),
    ("cw-strings", "Strings"),
    ("cw-arrays", "Arrays"),
    ("cw-algo", "Algorithms"),
    ("cw-math", "Math"),
]

TASK_KEYS = {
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
}
TEST_KEYS = {"input", "output"}

Solver = Callable[[str], str]


def as_ints(raw: str) -> list[int]:
    return [int(value) for value in raw.split()]


def solve_fund_sum_positive(raw: str) -> str:
    return str(sum(value for value in as_ints(raw) if value > 0))


def solve_fund_even(raw: str) -> str:
    return "True" if as_ints(raw)[0] % 2 == 0 else "False"


def solve_fund_reverse(raw: str) -> str:
    return raw[::-1]


def solve_fund_remove_spaces(raw: str) -> str:
    return raw.replace(" ", "")


def solve_strings_vowels(raw: str) -> str:
    return str(sum(letter in "aeiou" for letter in raw.lower()))


def solve_strings_isogram(raw: str) -> str:
    letters = [letter for letter in raw.lower() if letter.isalpha()]
    return "True" if len(set(letters)) == len(letters) else "False"


def solve_strings_initials(raw: str) -> str:
    return ".".join(part[0].upper() for part in raw.split())


def solve_strings_camel(raw: str) -> str:
    parts = re.split(r"[-_]", raw.strip())
    return parts[0].lower() + "".join(part[:1].upper() + part[1:].lower() for part in parts[1:])


def solve_arrays_min(raw: str) -> str:
    return str(min(as_ints(raw)))


def solve_arrays_two_smallest(raw: str) -> str:
    return str(sum(sorted(as_ints(raw))[:2]))


def solve_arrays_frequencies(raw: str) -> str:
    counts = Counter(raw.split())
    return "\n".join(f"{word}:{counts[word]}" for word in sorted(counts))


def solve_arrays_difference(raw: str) -> str:
    first, second = raw.splitlines()
    removed = set(second.split())
    return " ".join(value for value in first.split() if value not in removed)


def solve_algo_digital_root(raw: str) -> str:
    number = as_ints(raw)[0]
    while number >= 10:
        number = sum(int(digit) for digit in str(number))
    return str(number)


def solve_algo_pangram(raw: str) -> str:
    alphabet = set("abcdefghijklmnopqrstuvwxyz")
    letters = {letter for letter in raw.lower() if letter in alphabet}
    return "True" if letters == alphabet else "False"


def solve_algo_reverse_long_words(raw: str) -> str:
    return " ".join(word[::-1] if len(word) >= 5 else word for word in raw.split())


def solve_algo_multiples(raw: str) -> str:
    limit = as_ints(raw)[0]
    return str(sum(value for value in range(limit) if value % 3 == 0 or value % 5 == 0))


def solve_math_fibonacci(raw: str) -> str:
    n = as_ints(raw)[0]
    previous, current = 0, 1
    for _ in range(n):
        previous, current = current, previous + current
    return str(previous)


def solve_math_prime(raw: str) -> str:
    n = as_ints(raw)[0]
    if n < 2:
        return "False"
    if n % 2 == 0:
        return "True" if n == 2 else "False"
    divisor = 3
    while divisor * divisor <= n:
        if n % divisor == 0:
            return "False"
        divisor += 2
    return "True"


def solve_math_gcd_lcm(raw: str) -> str:
    a, b = as_ints(raw)[:2]
    gcd = math.gcd(a, b)
    return f"{gcd} {a // gcd * b}"


def solve_math_set_bits(raw: str) -> str:
    return str(as_ints(raw)[0].bit_count())


def task(
    title: str,
    statement: str,
    input_format: str,
    output_format: str,
    cases: list[str],
    solver: Solver,
) -> dict:
    return {
        "title": title,
        "statement": statement,
        "input_format": input_format,
        "output_format": output_format,
        "cases": cases,
        "solver": solver,
    }


FUNDAMENTALS = [
    task(
        "Сумма положительных чисел",
        "На вход подаётся строка с целыми числами. Сложите только положительные числа, "
        "а отрицательные значения и нули пропустите.",
        "Одна строка целых чисел, разделённых пробелами.",
        "Одно целое число — сумма всех положительных значений.",
        [
            "1 -4 7 0 3",
            "5",
            "-1 -2 -3",
            "10 20 30",
            "-5 5",
            "0 0 0",
        ],
        solve_fund_sum_positive,
    ),
    task(
        "Чётность числа",
        "Определите, является ли целое число чётным. Число 0 считается чётным.",
        "Одно целое число n.",
        "True, если число чётное, иначе False.",
        ["4", "7", "0", "-2", "-3", "1"],
        solve_fund_even,
    ),
    task(
        "Обратный порядок",
        "Прочитайте строку и выведите её символы в обратном порядке. "
        "Пробелы и знаки тоже меняют свои позиции.",
        "Одна строка, возможно содержащая пробелы.",
        "Та же строка, записанная задом наперёд.",
        ["Codewars", "hello world", "abc", "a", "12345", "Python"],
        solve_fund_reverse,
    ),
    task(
        "Без пробелов",
        "Удалите из строки все обычные пробелы. Остальные символы сохраните "
        "в прежнем порядке.",
        "Одна строка, возможно содержащая пробелы.",
        "Строка без символов пробела.",
        [
            "a b c d",
            "hello world",
            "no-spaces-here",
            "  lead and trail  ",
            "1 2 3",
            "много   пробелов",
        ],
        solve_fund_remove_spaces,
    ),
]

STRINGS = [
    task(
        "Гласные буквы",
        "Посчитайте, сколько раз в строке встречаются гласные латинские буквы "
        "a, e, i, o, u. Заглавные и строчные буквы считаются одинаковыми, "
        "буква y гласной не является.",
        "Одна строка.",
        "Одно целое число — количество гласных букв.",
        [
            "Codewars",
            "Hello World",
            "rhythms",
            "AEIOU",
            "Python",
            "The quick brown fox",
        ],
        solve_strings_vowels,
    ),
    task(
        "Изограмма",
        "Слово называется изограммой, если в нём нет повторяющихся букв "
        "(регистр не важен). Выведите True или False.",
        "Одно слово из латинских букв.",
        "True, если слово является изограммой, иначе False.",
        [
            "Dermatoglyphics",
            "aba",
            "moOse",
            "isogram",
            "a",
            "background",
        ],
        solve_strings_isogram,
    ),
    task(
        "Инициалы",
        "Даны имя и фамилия, разделённые пробелом. Составьте инициалы: первая "
        "буква имени, точка, первая буква фамилии. Сокращение записывается "
        "без точки в конце, например S.H.",
        "Одна строка: имя и фамилия через пробел.",
        "Инициалы в формате И.Ф без завершающей точки.",
        [
            "Sam Harris",
            "Patrick Feeney",
            "Ada Lovelace",
            "Grace Hopper",
            "Alan Turing",
            "Edsger Dijkstra",
        ],
        solve_strings_initials,
    ),
    task(
        "CamelCase",
        "Дана строка из слов, разделённых дефисами или подчёркиваниями. "
        "Преобразуйте её в camelCase: первое слово записывается строчными "
        "буквами, каждое следующее начинается с заглавной, разделители исчезают.",
        "Одна строка со словами, разделёнными символами - или _.",
        "Строка в camelCase без разделителей.",
        [
            "the-stealth-warrior",
            "The_Stealth_Warrior",
            "hello-world",
            "a_b-c",
            "one",
            "foo_bar-baz",
        ],
        solve_strings_camel,
    ),
]

ARRAYS = [
    task(
        "Минимальное число",
        "Найдите наименьшее число в списке.",
        "Одна строка целых чисел, разделённых пробелами.",
        "Одно целое число — минимум списка.",
        [
            "34 15 88 2 7",
            "5 3 9 1",
            "-7 -2 -9",
            "42",
            "0 -1 1",
            "100 50 75",
        ],
        solve_arrays_min,
    ),
    task(
        "Сумма двух минимумов",
        "Дан список целых чисел, в котором не меньше двух элементов. Найдите "
        "сумму двух наименьших чисел; каждое число учитывается столько раз, "
        "сколько оно встречается.",
        "Одна строка целых чисел, разделённых пробелами.",
        "Одно целое число — сумма двух минимальных элементов.",
        [
            "19 5 42 77 2 8",
            "10 20 30",
            "1 1 1 1",
            "-5 3 0 10",
            "7 7",
            "100 4 1 4",
        ],
        solve_arrays_two_smallest,
    ),
    task(
        "Частоты элементов",
        "Подсчитайте, сколько раз встречается каждое слово, и выведите "
        "результат по одному слову на строку в формате слово:количество. "
        "Строки расположите в лексикографическом порядке по слову.",
        "Одна строка слов, разделённых пробелами.",
        "Несколько строк вида слово:количество, отсортированных по слову.",
        [
            "apple banana apple cherry banana apple",
            "a b a",
            "one",
            "x y z",
            "b a b a c",
            "z z y y x",
        ],
        solve_arrays_frequencies,
    ),
    task(
        "Разность списков",
        "Даны два списка. Удалите из первого все значения, которые встречаются "
        "во втором. Исходный порядок оставшихся элементов сохраните.",
        "Две строки: первый и второй списки, элементы разделены пробелами.",
        "Одна строка — оставшиеся элементы первого списка через пробел.",
        [
            "1 2 2 3 4 5\n2 5",
            "10 20 30 40\n20",
            "5 5 5 6\n5",
            "1 2 3\n9",
            "a b c a\nb",
            "-1 0 1 -1\n0",
        ],
        solve_arrays_difference,
    ),
]

ALGORITHMS = [
    task(
        "Цифровой корень",
        "Цифровой корень числа получается повторным сложением его цифр, пока "
        "не останется одна цифра. Найдите цифровой корень неотрицательного "
        "целого числа.",
        "Одно целое число n (n ≥ 0).",
        "Одна цифра — цифровой корень числа.",
        ["942", "0", "9", "10", "999", "12345"],
        solve_algo_digital_root,
    ),
    task(
        "Панграмма",
        "Панграмма содержит все 26 букв латинского алфавита хотя бы по одному "
        "разу. Проверьте строку без учёта регистра; остальные символы не важны.",
        "Одна строка.",
        "True, если это панграмма, иначе False.",
        [
            "the quick brown fox jumps over the lazy dog",
            "abcdefghijklmnopqrstuvwxyz",
            "the quick brown fox",
            "pack my box with five dozen liquor jugs",
            "hello world",
            "sphinx of black quartz judge my vow",
        ],
        solve_algo_pangram,
    ),
    task(
        "Длинные слова наоборот",
        "Разделите строку на слова по пробелам. Каждое слово длиной 5 и больше "
        "переверните, короткие оставьте без изменений. Соберите предложение "
        "обратно через один пробел.",
        "Одна строка слов, разделённых пробелами.",
        "Строка с перевёрнутыми длинными словами.",
        [
            "This is a test sentence with words",
            "Welcome to the jungle",
            "abcde fgh ijklm no",
            "one two three four",
            "Python code",
            "hello world",
        ],
        solve_algo_reverse_long_words,
    ),
    task(
        "Кратные 3 или 5",
        "Найдите сумму всех натуральных чисел, которые меньше n и делятся на 3 "
        "или на 5. Число, кратное и 3, и 5, учитывается только один раз.",
        "Одно целое число n (n ≥ 0).",
        "Одно целое число — искомая сумма.",
        ["10", "0", "1", "5", "15", "20"],
        solve_algo_multiples,
    ),
]

MATH = [
    task(
        "Число Фибоначчи",
        "Последовательность Фибоначчи начинается так: 0, 1, 1, 2, 3, 5, 8, ... "
        "Каждый следующий член равен сумме двух предыдущих. Найдите n-й член, "
        "считая F(0) = 0.",
        "Одно целое число n (n ≥ 0).",
        "Одно целое число F(n).",
        ["7", "0", "1", "2", "10", "20"],
        solve_math_fibonacci,
    ),
    task(
        "Простое число",
        "Простое число больше 1 и делится только на 1 и на себя. Проверьте, "
        "является ли заданное число простым.",
        "Одно целое число n (n ≥ 2).",
        "True, если число простое, иначе False.",
        ["29", "2", "3", "4", "17", "100"],
        solve_math_prime,
    ),
    task(
        "НОД и НОК",
        "Для двух положительных целых чисел найдите наибольший общий делитель "
        "и наименьшее общее кратное.",
        "Два целых числа через пробел.",
        "Два числа через пробел: сначала НОД, затем НОК.",
        ["12 18", "7 13", "5 5", "24 36", "1 100", "14 21"],
        solve_math_gcd_lcm,
    ),
    task(
        "Единицы в двоичной записи",
        "Переведите неотрицательное целое число в двоичную систему и посчитайте, "
        "сколько в записи единиц.",
        "Одно целое число n (n ≥ 0).",
        "Одно целое число — количество единичных битов.",
        ["13", "0", "1", "255", "1024", "999"],
        solve_math_set_bits,
    ),
]

SECTION_TASKS = [
    ("cw-fund", "Fundamentals", FUNDAMENTALS),
    ("cw-strings", "Strings", STRINGS),
    ("cw-arrays", "Arrays", ARRAYS),
    ("cw-algo", "Algorithms", ALGORITHMS),
    ("cw-math", "Math", MATH),
]


def build_tasks() -> tuple[list[dict], dict[str, Solver]]:
    tasks: list[dict] = []
    solvers: dict[str, Solver] = {}
    code_number = 0

    for block, block_title, specs in SECTION_TASKS:
        if len(specs) != 4:
            raise ValueError(f"{block}: expected 4 tasks, got {len(specs)}")
        for number, spec in enumerate(specs, start=1):
            task_id = f"{block}-{number:02d}"
            cases = spec["cases"]
            if len(cases) != 6:
                raise ValueError(f"{task_id}: expected 6 test inputs, got {len(cases)}")
            tests = [
                {"input": case, "output": spec["solver"](case)}
                for case in cases
            ]
            code_number += 1
            tasks.append(
                {
                    "id": task_id,
                    "block": block,
                    "block_title": block_title,
                    "number": number,
                    "code": f"CW{code_number}",
                    "title": spec["title"],
                    "statement": spec["statement"],
                    "input_format": spec["input_format"],
                    "output_format": spec["output_format"],
                    "sample_input": cases[0],
                    "sample_output": tests[0]["output"],
                    "tests": tests,
                }
            )
            solvers[task_id] = spec["solver"]

    return tasks, solvers


def validate(tasks: list[dict], solvers: dict[str, Solver]) -> None:
    if len(tasks) != 20:
        raise AssertionError(f"expected 20 tasks, got {len(tasks)}")

    expected_ids = [
        f"{block}-{number:02d}"
        for block, _, specs in SECTION_TASKS
        for number in range(1, len(specs) + 1)
    ]
    expected_codes = [f"CW{number}" for number in range(1, 21)]
    if [task["id"] for task in tasks] != expected_ids:
        raise AssertionError("task ids are not in the required order")
    if [task["code"] for task in tasks] != expected_codes:
        raise AssertionError("task codes are not CW1..CW20")

    block_titles = dict(SECTIONS)
    block_counts = Counter()
    for position, item in enumerate(tasks, start=1):
        task_id = item["id"]
        if set(item) != TASK_KEYS:
            raise AssertionError(f"{task_id}: unexpected task keys {sorted(set(item) ^ TASK_KEYS)}")
        if item["block"] not in block_titles:
            raise AssertionError(f"{task_id}: unknown block {item['block']!r}")
        if item["block_title"] != block_titles[item["block"]]:
            raise AssertionError(f"{task_id}: block_title does not match block")
        if item["code"] != f"CW{position}":
            raise AssertionError(f"{task_id}: code is not sequential")

        block_counts[item["block"]] += 1
        number = int(task_id.rsplit("-", 1)[1])
        if item["number"] != number:
            raise AssertionError(f"{task_id}: number must be {number}")

        for field in (
            "title",
            "statement",
            "input_format",
            "output_format",
            "sample_input",
            "sample_output",
        ):
            if not isinstance(item[field], str) or not item[field].strip():
                raise AssertionError(f"{task_id}: empty field {field}")

        tests = item["tests"]
        if len(tests) != 6:
            raise AssertionError(f"{task_id}: expected 6 tests, got {len(tests)}")
        if item["sample_input"] != tests[0]["input"]:
            raise AssertionError(f"{task_id}: sample_input is not the first test input")
        if item["sample_output"] != tests[0]["output"]:
            raise AssertionError(f"{task_id}: sample_output is not the first test output")

        solver = solvers[task_id]
        for index, test in enumerate(tests, start=1):
            if set(test) != TEST_KEYS:
                raise AssertionError(f"{task_id} test {index}: unexpected test keys")
            if not test["input"].strip():
                raise AssertionError(f"{task_id} test {index}: input is empty")
            actual = solver(test["input"])
            if actual != test["output"]:
                raise AssertionError(
                    f"{task_id} test {index}: solver returned {actual!r}, "
                    f"expected {test['output']!r}"
                )

    for block, _ in SECTIONS:
        if block_counts[block] != 4:
            raise AssertionError(f"{block}: expected 4 tasks, got {block_counts[block]}")


def main() -> None:
    tasks, solvers = build_tasks()
    validate(tasks, solvers)

    OUT.write_text(
        json.dumps(tasks, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    loaded = json.loads(OUT.read_text(encoding="utf-8"))
    validate(loaded, solvers)
    if loaded != tasks:
        raise AssertionError("written JSON does not round-trip to the generated tasks")

    print(
        f"wrote {OUT} "
        f"({len(tasks)} tasks, {sum(len(item['tests']) for item in tasks)} tests)"
    )
    for block, title in SECTIONS:
        count = sum(1 for item in tasks if item["block"] == block)
        print(f"  {block} / {title}: {count}")
    print("validation: OK")


if __name__ == "__main__":
    main()
