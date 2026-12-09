"""Build the extra 5 kyu CodeWars-style task pack.

Every task is a real CodeWars kata adaptation: the student writes a function
that returns a value, and hidden tests call that function with different
arguments. The runner compares the canonical JSON representation of the
returned value.

Run:
    uv run python app/content/build_codewars_5kyu.py
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable
from typing import Any

BLOCK = "cw-5kyu"
BLOCK_TITLE = "5 kyu"
CODE = "CW5"
LESSON = "5 kyu"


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


def pig_it(text: str) -> str:
    words = []
    for word in text.split(" "):
        if word.isalpha():
            words.append(word[1:] + word[0] + "ay")
        else:
            words.append(word)
    return " ".join(words)


def move_zeros(array: list[Any]) -> list[Any]:
    non_zeros = [
        item for item in array if item != 0 or isinstance(item, bool)
    ]
    return non_zeros + [0] * (len(array) - len(non_zeros))


def valid_parentheses(text: str) -> bool:
    depth = 0
    for char in text:
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def domain_name(url: str) -> str:
    without_scheme = re.sub(r"^https?://", "", url.strip())
    host = re.split(r"[/?#]", without_scheme)[0]
    host = host.split(":")[0]
    parts = host.split(".")
    if parts and parts[0].lower() == "www":
        parts = parts[1:]
    return parts[0] if parts else ""


def rot13(text: str) -> str:
    result = []
    for char in text:
        if "a" <= char <= "z":
            result.append(chr((ord(char) - ord("a") + 13) % 26 + ord("a")))
        elif "A" <= char <= "Z":
            result.append(chr((ord(char) - ord("A") + 13) % 26 + ord("A")))
        else:
            result.append(char)
    return "".join(result)


def dir_reduc(directions: list[str]) -> list[str]:
    opposites = {
        "NORTH": "SOUTH",
        "SOUTH": "NORTH",
        "EAST": "WEST",
        "WEST": "EAST",
    }
    stack: list[str] = []
    for direction in directions:
        if stack and stack[-1] == opposites.get(direction):
            stack.pop()
        else:
            stack.append(direction)
    return stack


def first_non_repeating_letter(text: str) -> str:
    counts = Counter(text.lower())
    for char in text:
        if counts[char.lower()] == 1:
            return char
    return ""


def generate_hashtag(text: str) -> str | bool:
    words = text.split()
    if not words:
        return False
    result = "#" + "".join(word.capitalize() for word in words)
    return result if len(result) <= 140 else False


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------


SPECS: list[dict[str, Any]] = [
    {
        "title": "Простая поросячья латынь",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Simple Pig Latin».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text` с английскими словами, разделёнными пробелами. "
            "Преобразуйте каждое слово: перенесите его первую букву в конец и "
            "добавьте `ay`. Слова, состоящие только из знаков препинания, и сами "
            "знаки препинания не меняйте. Пробелы между словами сохраните.\n\n"
            "## Пример\n\n"
            '`pig_it("Pig latin is cool")` → `"igPay atinlay siay oolcay"`\n\n'
            "## Что проверяется\n\n"
            "Функция должна вернуть новую строку и ничего не печатать. "
            "Проверяются слова в разном регистре, знаки препинания, несколько "
            "пробелов и пустая строка."
        ),
        "input_format": (
            "`text` — строка со словами и знаками препинания, разделёнными "
            "пробелами; может быть пустой."
        ),
        "output_format": "Строка с преобразованными словами.",
        "entry_point": "pig_it",
        "starter_code": (
            "def pig_it(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'pig_it("Pig latin is cool")',
        "cases": [
            (["Pig latin is cool"], "igPay atinlay siay oolcay"),
            (["This is my string"], "hisTay siay ymay tringsay"),
            (["Hello world !"], "elloHay orldway !"),
            ([""], ""),
            (["O tempora o mores !"], "Oay emporatay oay oresmay !"),
            (
                ["Quis custodiet ipsos custodes ?"],
                "uisQay ustodietcay psosiay ustodescay ?",
            ),
        ],
        "solver": pig_it,
        "source_url": "https://www.codewars.com/kata/520b6df803417c0091007e62",
    },
    {
        "title": "Нули в конец",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Moving Zeros To The End».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список `array`. Переместите все нули в конец, сохранив порядок "
            "остальных элементов. Нулями считаются только числа, равные нулю "
            "(`0` и `0.0`); `False` и `None` нулями не считаются. Верните новый "
            "список, не изменяя исходный.\n\n"
            "## Пример\n\n"
            "`move_zeros([1, 2, 0, 1, 0, 1, 0, 3, 0, 1])` → "
            "`[1, 2, 1, 1, 3, 1, 0, 0, 0, 0]`\n\n"
            "## Что проверяется\n\n"
            "Проверяются пустой список, список только из нулей, а также "
            "значения `False` и строки, которые не должны считаться нулями."
        ),
        "input_format": (
            "`array` — список чисел, строк и других значений; может быть пустым."
        ),
        "output_format": (
            "Новый список той же длины, в котором все нули стоят в конце."
        ),
        "entry_point": "move_zeros",
        "starter_code": (
            "def move_zeros(array):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": "move_zeros([1, 2, 0, 1, 0, 1, 0, 3, 0, 1])",
        "cases": [
            ([[1, 2, 0, 1, 0, 1, 0, 3, 0, 1]], [1, 2, 1, 1, 3, 1, 0, 0, 0, 0]),
            ([[]], []),
            ([[0]], [0]),
            ([[0, 0, 0]], [0, 0, 0]),
            (
                [[False, 1, 0, 1, 2, 0, 1, 3, "a"]],
                [False, 1, 1, 2, 1, 3, "a", 0, 0],
            ),
            (
                [[9, 0.0, 0, 9, 1, 2, 0, 1, 0, 1, 0.0, 3]],
                [9, 9, 1, 2, 1, 1, 3, 0, 0, 0, 0, 0],
            ),
        ],
        "solver": move_zeros,
        "source_url": "https://www.codewars.com/kata/52597aa56021e91c93000cb0",
    },
    {
        "title": "Правильные скобки",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Valid Parentheses».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text`, содержащая круглые скобки и, возможно, другие "
            "символы. Определите, правильно ли расставлены скобки: каждой "
            "открывающей должна соответствовать закрывающая в правильном "
            "порядке. Символы, кроме `(` и `)`, игнорируйте. Строка без скобок, "
            "в том числе пустая, считается правильной.\n\n"
            "## Пример\n\n"
            '`valid_parentheses("()")` → `True`\n\n'
            "## Что проверяется\n\n"
            "Функция должна вернуть логическое значение. Проверяются строка без "
            "скобок, лишняя закрывающая или открывающая скобка, вложенные пары "
            "и текст с посторонними символами."
        ),
        "input_format": (
            "`text` — строка с круглыми скобками и произвольными символами."
        ),
        "output_format": (
            "`True`, если скобки расставлены правильно, иначе `False`."
        ),
        "entry_point": "valid_parentheses",
        "starter_code": (
            "def valid_parentheses(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'valid_parentheses("()")',
        "cases": [
            (["()"], True),
            ([")(()))"], False),
            (["("], False),
            (["(())((()())())"], True),
            ([" "], True),
            (["hi(hi)()"], True),
        ],
        "solver": valid_parentheses,
        "source_url": "https://www.codewars.com/kata/52774a314c2333f0a7000688",
    },
    {
        "title": "Доменное имя из URL",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Extract the domain name from a "
            "URL».\n\n"
            "## Что нужно сделать\n\n"
            "Дан URL `url`. Удалите схему (`http://` или `https://`), приставку "
            "`www.`, путь, параметры и якорь, затем верните первый сегмент имени "
            "хоста до первой точки. Если схемы или `www.` нет, обработайте "
            "строку как есть.\n\n"
            "## Пример\n\n"
            '`domain_name("http://github.com/carbonfive/raygun")` → `"github"`\n\n'
            "## Что проверяется\n\n"
            "Проверяются URL с `http` и `https`, с `www.` и без него, адреса с "
            "путём и домены верхнего уровня вроде `.co.jp`."
        ),
        "input_format": "`url` — строка с URL или доменным именем.",
        "output_format": "Строка — основной сегмент домена без `www.`.",
        "entry_point": "domain_name",
        "starter_code": (
            "def domain_name(url):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'domain_name("http://github.com/carbonfive/raygun")',
        "cases": [
            (["http://github.com/carbonfive/raygun"], "github"),
            (["http://www.zombie-bites.com"], "zombie-bites"),
            (["https://www.cnet.com"], "cnet"),
            (["http://google.co.jp"], "google"),
            (["www.xakep.ru"], "xakep"),
            (["https://youtube.com"], "youtube"),
        ],
        "solver": domain_name,
        "source_url": "https://www.codewars.com/kata/514a9dd36136bbc967000d60",
    },
    {
        "title": "ROT13",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Rot13».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text`. Примените шифр ROT13: каждую латинскую букву "
            "замените на букву, стоящую через 13 позиций по кругу. Заглавные "
            "буквы остаются заглавными, строчные — строчными, остальные символы "
            "не меняются.\n\n"
            "## Пример\n\n"
            '`rot13("test")` → `"grfg"`\n\n'
            "## Что проверяется\n\n"
            "Проверяются оба регистра, цифры, знаки препинания и весь латинский "
            "алфавит. Функция возвращает новую строку и ничего не печатает."
        ),
        "input_format": "`text` — строка с латинскими буквами и другими символами.",
        "output_format": "Строка той же длины после шифрования ROT13.",
        "entry_point": "rot13",
        "starter_code": (
            "def rot13(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'rot13("test")',
        "cases": [
            (["test"], "grfg"),
            (["Test"], "Grfg"),
            (["Codewars"], "Pbqrjnef"),
            (["Hello, World!"], "Uryyb, Jbeyq!"),
            (["12345 !?"], "12345 !?"),
            (
                ["abcdefghijklmnopqrstuvwxyz"],
                "nopqrstuvwxyzabcdefghijklm",
            ),
        ],
        "solver": rot13,
        "source_url": "https://www.codewars.com/kata/530b04305583050003c00005",
    },
    {
        "title": "Сокращение направлений",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «Directions Reduction».\n\n"
            "## Что нужно сделать\n\n"
            "Дан список направлений `directions`, где каждое направление — "
            "`NORTH`, `SOUTH`, `EAST` или `WEST`. Если два соседних направления "
            "противоположны, они взаимно уничтожаются. Повторяйте это, пока "
            "возможно, и верните оставшиеся направления в исходном порядке.\n\n"
            "## Пример\n\n"
            '`dir_reduc(["NORTH", "SOUTH", "SOUTH", "EAST", "WEST", '
            '"NORTH", "WEST"])` → `["WEST"]`\n\n'
            "## Что проверяется\n\n"
            "Проверяются список из одного направления, полное взаимное "
            "уничтожение, цепочки сокращений и случаи, когда соседние "
            "направления не противоположны."
        ),
        "input_format": (
            "`directions` — список строк из множества `NORTH`, `SOUTH`, `EAST`, "
            "`WEST`; может быть пустым."
        ),
        "output_format": "Список оставшихся направлений в исходном порядке.",
        "entry_point": "dir_reduc",
        "starter_code": (
            "def dir_reduc(directions):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": (
            'dir_reduc(["NORTH", "SOUTH", "SOUTH", "EAST", "WEST", '
            '"NORTH", "WEST"])'
        ),
        "cases": [
            (
                [["NORTH", "SOUTH", "SOUTH", "EAST", "WEST", "NORTH", "WEST"]],
                ["WEST"],
            ),
            ([["NORTH", "SOUTH", "EAST", "WEST"]], []),
            (
                [["NORTH", "EAST", "WEST", "SOUTH", "WEST", "WEST"]],
                ["WEST", "WEST"],
            ),
            (
                [["NORTH", "WEST", "SOUTH", "EAST"]],
                ["NORTH", "WEST", "SOUTH", "EAST"],
            ),
            ([["SOUTH"]], ["SOUTH"]),
            ([["NORTH", "NORTH", "EAST"]], ["NORTH", "NORTH", "EAST"]),
        ],
        "solver": dir_reduc,
        "source_url": "https://www.codewars.com/kata/550f22f4d758534c1100025a",
    },
    {
        "title": "Первый неповторяющийся символ",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «First non-repeating character».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text`. Верните первый символ, который встречается в "
            "строке ровно один раз. Регистр при подсчёте не важен, но вернуть "
            "нужно символ в исходном регистре. Если такого символа нет, верните "
            "пустую строку.\n\n"
            "## Пример\n\n"
            '`first_non_repeating_letter("stress")` → `"t"`\n\n'
            "## Что проверяется\n\n"
            "Проверяются строки с разным регистром, повторяющиеся символы, "
            "строка из одного символа и строка без неповторяющихся символов. "
            "Функция возвращает значение и ничего не печатает."
        ),
        "input_format": "`text` — строка; может быть пустой.",
        "output_format": "Один символ в исходном регистре или пустая строка.",
        "entry_point": "first_non_repeating_letter",
        "starter_code": (
            "def first_non_repeating_letter(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'first_non_repeating_letter("stress")',
        "cases": [
            (["stress"], "t"),
            (["sTreSS"], "T"),
            (["a"], "a"),
            (["moonmen"], "e"),
            (["abba"], ""),
            (["Aa"], ""),
        ],
        "solver": first_non_repeating_letter,
        "source_url": "https://www.codewars.com/kata/52f2fd6abd5770513e000003",
    },
    {
        "title": "Генератор хэштегов",
        "statement": (
            "По мотивам ката CodeWars 5 kyu «The Hashtag Generator».\n\n"
            "## Что нужно сделать\n\n"
            "Дана строка `text` со словами, разделёнными пробелами. Соберите из "
            "неё хэштег: удалите лишние пробелы, каждое слово приведите к виду "
            "«первая буква заглавная, остальные строчные», склейте слова без "
            "пробелов и добавьте в начало `#`. Если слов нет или длина "
            "результата больше 140 символов, верните `False`.\n\n"
            "## Пример\n\n"
            '`generate_hashtag(" Hello there thanks for trying my Kata")` → '
            '`"#HelloThereThanksForTryingMyKata"`\n\n'
            "## Что проверяется\n\n"
            "Проверяются лишние пробелы, разный регистр слов, одно слово, "
            "строка только из пробелов и превышение лимита в 140 символов."
        ),
        "input_format": (
            "`text` — строка со словами, разделёнными пробелами; может быть "
            "пустой."
        ),
        "output_format": (
            "Строка-хэштег, начинающаяся с `#`, или `False`, если хэштег "
            "построить нельзя."
        ),
        "entry_point": "generate_hashtag",
        "starter_code": (
            "def generate_hashtag(text):\n"
            "    # ваш код\n"
            "    pass\n"
        ),
        "sample_call": 'generate_hashtag(" Hello there thanks for trying my Kata")',
        "cases": [
            (
                [" Hello there thanks for trying my Kata"],
                "#HelloThereThanksForTryingMyKata",
            ),
            (["    Hello     World   "], "#HelloWorld"),
            (["codewars"], "#Codewars"),
            (["   "], False),
            (["Do We have A Hashtag"], "#DoWeHaveAHashtag"),
            (["a" * 140], False),
        ],
        "solver": generate_hashtag,
        "source_url": "https://www.codewars.com/kata/52449b062fb80683ec000024",
    },
]


def build_tasks() -> tuple[list[dict[str, Any]], dict[str, Callable[[str], str]]]:
    tasks: list[dict[str, Any]] = []
    solvers: dict[str, Callable[[str], str]] = {}
    for number, spec in enumerate(SPECS, start=3):
        block = BLOCK
        tests = []
        for args, expected in spec["cases"]:
            actual = spec["solver"](*args)
            if actual != expected:
                raise ValueError(
                    f"{block}-{number:02d}: expected {expected!r}, got {actual!r}"
                )
            tests.append(
                {"input": raw_args(args), "output": canonical(expected)}
            )
        if len(tests) != 6:
            raise ValueError(f"{block}-{number:02d}: expected 6 tests")
        if len({test["input"] for test in tests}) != 6:
            raise ValueError(f"{block}-{number:02d}: duplicate test arguments")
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
            "source_url": spec["source_url"],
            "course": "CodeWars",
            "lesson": LESSON,
        }
        tasks.append(task)
        solvers[task["id"]] = (
            lambda raw, solver=spec["solver"]: canonical(solver(*json.loads(raw)))
        )
    return tasks, solvers


def main() -> None:
    tasks, solvers = build_tasks()
    if len(tasks) != 8:
        raise ValueError(f"expected 8 tasks, got {len(tasks)}")
    if len({task["id"] for task in tasks}) != 8:
        raise ValueError("duplicate task ids")
    if [task["number"] for task in tasks] != list(range(3, 11)):
        raise ValueError("task numbers must be 3..10")
    total = 0
    seen_inputs: set[str] = set()
    for task in tasks:
        if len(task["tests"]) != 6:
            raise ValueError(f"{task['id']}: expected 6 tests")
        inputs = [case["input"] for case in task["tests"]]
        if len(set(inputs)) != 6:
            raise ValueError(f"{task['id']}: duplicate inputs")
        for case in task["tests"]:
            if case["input"] in seen_inputs:
                raise ValueError(
                    f"{task['id']}: test input repeats another task"
                )
            seen_inputs.add(case["input"])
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
    print(f"unique argument lists: {len(seen_inputs)}")
    print("validation: OK")


if __name__ == "__main__":
    main()
