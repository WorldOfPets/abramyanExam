"""Build and validate the offline Kaggle-Learn-style task pack.

The generated ``tasks_kaggle.json`` contains only statements, samples and
expected outputs.  Reference solutions stay in this development script.

Run from the repository root::

    uv run --with pandas python app/content/build_kaggle_pack.py

Students receive the raw input as a file-like object named ``dataset``
(``io.StringIO``).  CSV tasks are solved with ``pd.read_csv(dataset)``; the
reference solvers below use ``pd.read_csv(io.StringIO(raw))``.
"""

from __future__ import annotations

import io
import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd

OUT = Path(__file__).with_name("tasks_kaggle.json")

BLOCKS = {
    "kg-python": "Python",
    "kg-pandas": "Pandas",
    "kg-cleaning": "Data Cleaning",
    "kg-grouping": "Grouping",
    "kg-ml": "ML Basics",
}

TASK_KEYS = (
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
    "time_limit_seconds",
    "budget_seconds",
)
TEST_KEYS = ("input", "output")
TIME_LIMIT_SECONDS = 8
BUDGET_SECONDS = 30


def csv_text(header: str, rows: list[str]) -> str:
    """Build a small CSV document without quoting or newlines in fields."""
    return "\n".join([header, *rows])


# ---------------------------------------------------------------------------
# Reference solvers
# ---------------------------------------------------------------------------


def solve_python_squares(raw: str) -> str:
    text = io.StringIO(raw).read()
    return str(sum(int(token) ** 2 for token in text.split()))


def solve_python_vowels(raw: str) -> str:
    text = io.StringIO(raw).read().strip().lower()
    return str(sum(ch in "aeiou" for ch in text))


def solve_python_names(raw: str) -> str:
    text = io.StringIO(raw).read()
    names = sorted({part.strip() for part in text.split(",") if part.strip()})
    return "\n".join(names)


def solve_python_best_student(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return str(df.loc[df["score"].idxmax(), "name"])


def solve_pandas_shape(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    rows, cols = df.shape
    return f"{rows} {cols}"


def solve_pandas_mean(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return f"{df['score'].mean():.2f}"


def solve_pandas_unique(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return str(int(df["city"].nunique()))


def solve_pandas_max_row(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return str(df.loc[df["price"].idxmax(), "product"])


def solve_cleaning_missing(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return str(int(df.isna().sum().sum()))


def solve_cleaning_fill(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    total = df["price"].fillna(0).sum()
    return str(round(float(total)))


def solve_cleaning_dropna(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return str(df.dropna().shape[0])


def solve_cleaning_replace(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    status = df["status"].replace({"new": "active"})
    return str(int((status == "active").sum()))


def solve_grouping_mean(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    means = df.groupby("department")["salary"].mean().sort_index()
    return "\n".join(f"{name}:{value:.2f}" for name, value in means.items())


def solve_grouping_counts(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    counts = df["city"].value_counts().rename_axis("city").reset_index(name="count")
    counts = counts.sort_values(["count", "city"], ascending=[False, True])
    return "\n".join(
        f"{city}:{int(count)}" for city, count in zip(counts["city"], counts["count"])
    )


def solve_grouping_count(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    counts = df.groupby("customer").size().sort_index()
    return "\n".join(f"{name}:{int(count)}" for name, count in counts.items())


def solve_grouping_max(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    maxima = df.groupby("store")["price"].max().sort_index()
    return "\n".join(f"{store}:{int(price)}" for store, price in maxima.items())


def solve_ml_majority(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    split = int(len(df) * 0.8)
    train = df.iloc[:split]
    test = df.iloc[split:]
    majority = int(train["label"].value_counts().idxmax())
    accuracy = float((test["label"] == majority).mean())
    return f"{majority} {accuracy:.2f}"


def solve_ml_rmse(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    mean_y = df["y"].mean()
    rmse = float((((df["y"] - mean_y) ** 2).mean()) ** 0.5)
    return f"{rmse:.2f}"


def solve_ml_mean_prediction(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    prediction = df.iloc[:-1]["y"].mean()
    return f"{prediction:.2f}"


def solve_ml_slope(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    slope = df["x"].cov(df["y"]) / df["x"].var()
    return f"{slope:.2f}"


# ---------------------------------------------------------------------------
# Task construction
# ---------------------------------------------------------------------------

SPECS: list[dict] = []
SOLVERS: dict[str, Callable[[str], str]] = {}


def add_task(
    block: str,
    number: int,
    title: str,
    statement: str,
    input_format: str,
    output_format: str,
    sample: str,
    cases: list[str],
    solver: Callable[[str], str],
) -> None:
    task_id = f"{block}-{number:02d}"
    if len(cases) != 5:
        raise ValueError(f"{task_id}: expected exactly 5 tests, got {len(cases)}")
    if len(set(cases)) != len(cases):
        raise ValueError(f"{task_id}: duplicate test inputs")
    if sample in cases:
        raise ValueError(f"{task_id}: sample input must not repeat a test input")

    tests = [
        {"input": case.strip("\n"), "output": solver(case).strip("\n")}
        for case in cases
    ]
    spec = {
        "id": task_id,
        "block": block,
        "block_title": BLOCKS[block],
        "number": number,
        "code": f"KG{len(SPECS) + 1}",
        "title": title,
        "statement": statement.strip(),
        "input_format": input_format.strip(),
        "output_format": output_format.strip(),
        "sample_input": sample.strip("\n"),
        "sample_output": solver(sample).strip("\n"),
        "tests": tests,
        "time_limit_seconds": TIME_LIMIT_SECONDS,
        "budget_seconds": BUDGET_SECONDS,
    }
    SPECS.append(spec)
    SOLVERS[task_id] = solver


def build_python() -> None:
    add_task(
        "kg-python",
        1,
        "Сумма квадратов",
        "В строке записаны целые числа через пробел. Найдите сумму квадратов "
        "этих чисел. Числа могут быть отрицательными, но квадрат всегда "
        "неотрицателен.",
        "Одна строка с целыми числами через пробел. Строка доступна программе "
        "как файловый объект `dataset`.",
        "Одно целое число — сумма квадратов.",
        "1 2 3",
        [
            "4 5 6",
            "0 0 0 0 0",
            "-2 3 -4",
            "10 1 2 3 4",
            "6 6 6 6 6 6",
        ],
        solve_python_squares,
    )
    add_task(
        "kg-python",
        2,
        "Гласные буквы",
        "Дана строка из латинских слов. Посчитайте, сколько в ней гласных "
        "букв a, e, i, o, u. Регистр не важен; согласные, пробелы и знаки "
        "препинания не считаются.",
        "Одна строка текста. Строка доступна программе как файловый объект "
        "`dataset`.",
        "Одно целое число — количество гласных.",
        "Pandas makes data analysis simple",
        [
            "Data science is fun",
            "PYTHON",
            "Hello World",
            "The quick brown fox",
            "Aeiou",
        ],
        solve_python_vowels,
    )
    add_task(
        "kg-python",
        3,
        "Уникальные имена",
        "Дана строка с именами, разделёнными запятыми. Оставьте только "
        "уникальные имена, удалите лишние пробелы и выведите их в алфавитном "
        "порядке — каждое имя на новой строке.",
        "Одна строка с именами через запятую. Строка доступна программе как "
        "файловый объект `dataset`.",
        "Уникальные имена в алфавитном порядке, по одному на строке.",
        "ivan, anna, ivan, maria, anna",
        [
            "olga, petr, olga, sveta, petr, olga",
            "max, alex, max",
            "nina, nina, nina",
            "tom, jerry, tom, jerry, anna, anna",
            "zed, bob, carl, bob, carl, zed, anna",
        ],
        solve_python_names,
    )
    add_task(
        "kg-python",
        4,
        "Лучший студент",
        "В CSV-таблице хранятся имена студентов и их баллы. Найдите студента "
        "с максимальным баллом и выведите только его имя. Известно, что "
        "максимальный балл встречается ровно один раз.",
        "CSV-таблица с заголовком `name,score`; доступна программе как "
        "файловый объект `dataset`.",
        "Одно имя — студент с наибольшим баллом.",
        csv_text(
            "name,score",
            ["anna,78", "ivan,91", "maria,85", "petr,67", "olga,88", "timur,74"],
        ),
        [
            csv_text(
                "name,score",
                ["alex,70", "dina,92", "oleg,81", "vera,65", "pavel,88"],
            ),
            csv_text(
                "name,score",
                [
                    "marina,61",
                    "igor,77",
                    "sveta,83",
                    "timur,95",
                    "olga,72",
                    "nikita,68",
                ],
            ),
            csv_text(
                "name,score",
                [
                    "anna,55",
                    "boris,64",
                    "vera,73",
                    "gleb,82",
                    "dina,91",
                    "egor,60",
                    "zoya,77",
                ],
            ),
            csv_text(
                "name,score",
                ["oleg,100", "pavel,90", "marina,80", "igor,70", "sveta,60"],
            ),
            csv_text(
                "name,score",
                ["timur,66", "anna,74", "boris,82", "vera,90", "gleb,98", "dina,71"],
            ),
        ],
        solve_python_best_student,
    )


def build_pandas() -> None:
    add_task(
        "kg-pandas",
        1,
        "Размер таблицы",
        "Загрузите таблицу и выведите два числа: количество строк и количество "
        "столбцов, разделённые одним пробелом. Используйте форму таблицы, а не "
        "подсчёт заголовков вручную.",
        "CSV-таблица с заголовком; доступна программе как файловый объект "
        "`dataset`.",
        "Два целых числа через пробел — сначала число строк, затем число "
        "столбцов.",
        csv_text(
            "city,population,area",
            [
                "Moscow,13,2511",
                "Kazan,1,425",
                "Omsk,1,573",
                "Samara,1,541",
                "Perm,1,799",
                "Ufa,1,707",
            ],
        ),
        [
            csv_text(
                "product,price",
                ["pen,120", "pencil,30", "notebook,75", "eraser,25", "ruler,60"],
            ),
            csv_text(
                "id,name,score,grade",
                [
                    "1,anna,78,A",
                    "2,boris,65,B",
                    "3,vera,91,A",
                    "4,gleb,54,C",
                    "5,dina,88,B",
                    "6,egor,72,C",
                    "7,zoya,83,B",
                ],
            ),
            csv_text(
                "city,area,population",
                [
                    "Moscow,2511,13",
                    "Kazan,425,1",
                    "Omsk,573,1",
                    "Samara,541,1",
                    "Perm,799,1",
                    "Ufa,707,1",
                ],
            ),
            csv_text(
                "name,score",
                [
                    "alex,70",
                    "dina,92",
                    "oleg,81",
                    "vera,65",
                    "pavel,88",
                    "marina,76",
                    "igor,59",
                    "sveta,84",
                ],
            ),
            csv_text(
                "id,city,amount,status,rating",
                [
                    "1,Moscow,120,new,4",
                    "2,Kazan,80,active,5",
                    "3,Omsk,55,done,3",
                    "4,Samara,90,new,4",
                    "5,Perm,60,active,5",
                    "6,Ufa,75,new,4",
                    "7,Tula,45,done,2",
                    "8,Sochi,110,active,5",
                    "9,Orel,65,new,3",
                ],
            ),
        ],
        solve_pandas_shape,
    )
    add_task(
        "kg-pandas",
        2,
        "Среднее значение",
        "В таблице есть числовой столбец `score`. Найдите среднее "
        "арифметическое его значений и выведите результат с двумя знаками "
        "после запятой.",
        "CSV-таблица с заголовком `name,score`; доступна программе как "
        "файловый объект `dataset`.",
        "Одно число с двумя знаками после запятой — среднее значение столбца "
        "`score`.",
        csv_text(
            "name,score",
            ["anna,70", "ivan,80", "maria,90", "petr,60", "olga,70", "timur,90"],
        ),
        [
            csv_text(
                "name,score",
                ["alex,10", "dina,20", "oleg,30", "vera,40", "pavel,50"],
            ),
            csv_text(
                "name,score",
                [
                    "marina,18",
                    "igor,21",
                    "sveta,24",
                    "timur,27",
                    "olga,30",
                    "nikita,33",
                ],
            ),
            csv_text(
                "name,score",
                [
                    "anna,4",
                    "boris,5",
                    "vera,3",
                    "gleb,5",
                    "dina,4",
                    "egor,5",
                    "zoya,3",
                ],
            ),
            csv_text(
                "name,score",
                [
                    "oleg,100",
                    "pavel,90",
                    "marina,80",
                    "igor,70",
                    "sveta,60",
                    "timur,50",
                    "anna,40",
                    "boris,30",
                ],
            ),
            csv_text(
                "name,score",
                [
                    "vera,12",
                    "gleb,15",
                    "dina,18",
                    "egor,21",
                    "zoya,24",
                    "anna,27",
                    "boris,30",
                    "marina,33",
                    "igor,36",
                ],
            ),
        ],
        solve_pandas_mean,
    )
    add_task(
        "kg-pandas",
        3,
        "Уникальные значения",
        "В таблице есть столбец `city`. Посчитайте, сколько в нём различных "
        "значений, и выведите это число.",
        "CSV-таблица с заголовком `order_id,city`; доступна программе как "
        "файловый объект `dataset`.",
        "Одно целое число — количество уникальных названий городов.",
        csv_text(
            "order_id,city",
            [
                "1,Moscow",
                "2,Kazan",
                "3,Moscow",
                "4,Omsk",
                "5,Kazan",
                "6,Moscow",
                "7,Omsk",
                "8,Ufa",
            ],
        ),
        [
            csv_text(
                "order_id,city",
                ["1,Moscow", "2,Kazan", "3,Moscow", "4,Omsk", "5,Kazan", "6,Moscow"],
            ),
            csv_text(
                "order_id,city",
                ["1,Moscow", "2,Kazan", "3,Moscow", "4,Omsk", "5,Moscow"],
            ),
            csv_text(
                "order_id,city",
                [
                    "1,Moscow",
                    "2,Kazan",
                    "3,Omsk",
                    "4,Moscow",
                    "5,Kazan",
                    "6,Omsk",
                    "7,Ufa",
                    "8,Perm",
                    "9,Ufa",
                ],
            ),
            csv_text(
                "order_id,city",
                [
                    "1,Moscow",
                    "2,Kazan",
                    "3,Moscow",
                    "4,Omsk",
                    "5,Kazan",
                    "6,Moscow",
                    "7,Omsk",
                ],
            ),
            csv_text(
                "order_id,city",
                [
                    "1,Moscow",
                    "2,Kazan",
                    "3,Omsk",
                    "4,Moscow",
                    "5,Ufa",
                    "6,Perm",
                    "7,Kazan",
                    "8,Omsk",
                    "9,Moscow",
                    "10,Ufa",
                ],
            ),
        ],
        solve_pandas_unique,
    )
    add_task(
        "kg-pandas",
        4,
        "Максимум в столбце",
        "В таблице записаны товары и их цены. Найдите строку с наибольшим "
        "значением в столбце `price` и выведите название товара из этой "
        "строки. Известно, что максимальная цена встречается ровно один раз.",
        "CSV-таблица с заголовком `product,price`; доступна программе как "
        "файловый объект `dataset`.",
        "Одно название товара с максимальной ценой.",
        csv_text(
            "product,price",
            [
                "pen,120",
                "notebook,250",
                "pencil,30",
                "ruler,90",
                "eraser,45",
                "marker,150",
            ],
        ),
        [
            csv_text(
                "product,price",
                ["pen,80", "pencil,25", "notebook,140", "eraser,35", "ruler,60"],
            ),
            csv_text(
                "product,price",
                [
                    "table,300",
                    "chair,180",
                    "lamp,90",
                    "shelf,220",
                    "desk,260",
                    "mirror,150",
                ],
            ),
            csv_text(
                "product,price",
                [
                    "phone,500",
                    "laptop,900",
                    "tablet,400",
                    "watch,250",
                    "camera,700",
                    "printer,300",
                    "speaker,350",
                ],
            ),
            csv_text(
                "product,price",
                ["mug,15", "plate,20", "bowl,25", "cup,18", "glass,12"],
            ),
            csv_text(
                "product,price",
                [
                    "coat,200",
                    "jacket,250",
                    "shirt,80",
                    "jeans,120",
                    "shoes,180",
                    "hat,60",
                ],
            ),
        ],
        solve_pandas_max_row,
    )


def build_cleaning() -> None:
    add_task(
        "kg-cleaning",
        1,
        "Пропущенные ячейки",
        "В таблице часть ячеек пуста; при чтении pandas считает их пропусками "
        "(NaN). Посчитайте общее количество пропущенных ячеек во всех "
        "столбцах и выведите одно число.",
        "CSV-таблица с заголовком `name,age,city`. Пустая ячейка записана как "
        "отсутствие текста между запятыми; таблица доступна как файловый "
        "объект `dataset`.",
        "Одно целое число — суммарное количество пропусков в таблице.",
        csv_text(
            "name,age,city",
            [
                "Anna,23,Moscow",
                "Boris,,Kazan",
                "Vera,31,",
                "Petr,45,Samara",
                "Olga,,Omsk",
                "Igor,29,",
            ],
        ),
        [
            csv_text(
                "name,age,city",
                [
                    "Anna,23,Moscow",
                    "Boris,,Kazan",
                    "Vera,31,Samara",
                    "Petr,45,Omsk",
                    "Olga,29,Ufa",
                    "Igor,35,Perm",
                ],
            ),
            csv_text(
                "name,age,city",
                [
                    "Dina,22,Moscow",
                    "Egor,,Kazan",
                    "Zoya,27,",
                    "Gleb,31,Samara",
                    "Inna,24,Omsk",
                    "Kirill,,Ufa",
                    "Lena,29,Perm",
                ],
            ),
            csv_text(
                "name,age,city",
                [
                    "Max,19,Moscow",
                    "Nina,21,Kazan",
                    "Oleg,,Omsk",
                    "Polina,26,",
                    "Rita,23,Samara",
                    "Semyon,30,Ufa",
                    "Tanya,,Perm",
                    "Ulyana,28,Tula",
                ],
            ),
            csv_text(
                "name,age,city",
                [
                    "Vera,33,Moscow",
                    "Ivan,,Kazan",
                    "Maria,25,",
                    "Petr,41,Samara",
                    "Olga,37,Omsk",
                    "Igor,29,Ufa",
                ],
            ),
            csv_text(
                "name,age,city",
                [
                    "Anna,23,Moscow",
                    "Boris,,Kazan",
                    "Vera,31,",
                    "Petr,45,Samara",
                    "Olga,,Omsk",
                    "Igor,29,",
                    "Dina,26,Ufa",
                    "Egor,34,Perm",
                    "Zoya,,Tula",
                ],
            ),
        ],
        solve_cleaning_missing,
    )
    add_task(
        "kg-cleaning",
        2,
        "Заполнение нулями",
        "В столбце `price` есть пропуски. Замените их нулями и выведите сумму "
        "всех значений столбца после замены. Ответ — целое число.",
        "CSV-таблица с заголовком `product,price`. Пустая цена записана как "
        "отсутствие текста после запятой; таблица доступна как файловый "
        "объект `dataset`.",
        "Одно целое число — сумма цен после заполнения пропусков нулями.",
        csv_text(
            "product,price",
            [
                "pen,120",
                "notebook,",
                "pencil,30",
                "eraser,",
                "ruler,75",
                "marker,55",
            ],
        ),
        [
            csv_text(
                "product,price",
                ["pen,50", "pencil,", "notebook,25", "eraser,40", "ruler,", "marker,35"],
            ),
            csv_text(
                "product,price",
                ["mug,10", "plate,", "bowl,30", "cup,", "glass,50"],
            ),
            csv_text(
                "product,price",
                [
                    "table,100",
                    "chair,200",
                    "lamp,",
                    "shelf,50",
                    "desk,",
                    "mirror,150",
                    "vase,25",
                ],
            ),
            csv_text(
                "product,price",
                ["coat,60", "hat,", "scarf,45", "gloves,", "boots,80", "belt,20"],
            ),
            csv_text(
                "product,price",
                [
                    "phone,15",
                    "cable,25",
                    "case,35",
                    "charger,",
                    "stand,45",
                    "holder,55",
                    "pad,",
                    "pen,65",
                ],
            ),
        ],
        solve_cleaning_fill,
    )
    add_task(
        "kg-cleaning",
        3,
        "Удаление неполных строк",
        "Удалите из таблицы все строки, в которых есть хотя бы одна пустая "
        "ячейка, и выведите количество оставшихся строк.",
        "CSV-таблица с заголовком `name,age,city`. Пустая ячейка записана как "
        "отсутствие текста между запятыми; таблица доступна как файловый "
        "объект `dataset`.",
        "Одно целое число — количество строк после удаления неполных.",
        csv_text(
            "name,age,city",
            [
                "Anna,23,Moscow",
                "Boris,,Kazan",
                "Vera,31,Samara",
                "Petr,45,Omsk",
                "Olga,29,",
                "Igor,35,Perm",
                "Dina,27,Ufa",
            ],
        ),
        [
            csv_text(
                "name,age,city",
                [
                    "Anna,23,Moscow",
                    "Boris,28,Kazan",
                    "Vera,31,Samara",
                    "Petr,,Omsk",
                    "Olga,29,Ufa",
                    "Igor,35,Perm",
                ],
            ),
            csv_text(
                "name,age,city",
                [
                    "Dina,22,Moscow",
                    "Egor,,Kazan",
                    "Zoya,27,",
                    "Gleb,31,Samara",
                    "Inna,24,Omsk",
                    "Kirill,,Ufa",
                    "Lena,29,Perm",
                ],
            ),
            csv_text(
                "name,age,city",
                [
                    "Max,19,Moscow",
                    "Nina,21,Kazan",
                    "Oleg,,Omsk",
                    "Polina,26,Samara",
                    "Rita,23,",
                    "Semyon,30,Ufa",
                    "Tanya,32,Perm",
                    "Ulyana,28,Tula",
                ],
            ),
            csv_text(
                "name,age,city",
                [
                    "Vera,33,Moscow",
                    "Ivan,,Kazan",
                    "Maria,25,",
                    "Petr,41,Samara",
                    "Olga,37,Omsk",
                    "Igor,29,Ufa",
                ],
            ),
            csv_text(
                "name,age,city",
                [
                    "Anna,23,Moscow",
                    "Boris,,Kazan",
                    "Vera,31,",
                    "Petr,45,Samara",
                    "Olga,,Omsk",
                    "Igor,29,Ufa",
                    "Dina,26,",
                    "Egor,34,Perm",
                    "Zoya,27,Tula",
                ],
            ),
        ],
        solve_cleaning_dropna,
    )
    add_task(
        "kg-cleaning",
        4,
        "Замена категории",
        "В столбце `status` замените все значения `new` на `active`. После "
        "замены посчитайте, сколько раз встречается значение `active`, и "
        "выведите это число.",
        "CSV-таблица с заголовком `id,status`; доступна программе как "
        "файловый объект `dataset`.",
        "Одно целое число — количество строк со значением `active` после "
        "замены.",
        csv_text(
            "id,status",
            [
                "1,new",
                "2,active",
                "3,done",
                "4,new",
                "5,active",
                "6,new",
            ],
        ),
        [
            csv_text(
                "id,status",
                ["1,new", "2,new", "3,done", "4,active", "5,new", "6,paused"],
            ),
            csv_text(
                "id,status",
                [
                    "1,active",
                    "2,new",
                    "3,new",
                    "4,active",
                    "5,done",
                    "6,new",
                    "7,paused",
                ],
            ),
            csv_text(
                "id,status",
                [
                    "1,new",
                    "2,active",
                    "3,done",
                    "4,new",
                    "5,paused",
                    "6,new",
                    "7,active",
                    "8,done",
                    "9,new",
                ],
            ),
            csv_text(
                "id,status",
                ["1,done", "2,new", "3,new", "4,done", "5,new"],
            ),
            csv_text(
                "id,status",
                [
                    "1,active",
                    "2,active",
                    "3,new",
                    "4,done",
                    "5,new",
                    "6,paused",
                    "7,active",
                    "8,new",
                ],
            ),
        ],
        solve_cleaning_replace,
    )


def build_grouping() -> None:
    add_task(
        "kg-grouping",
        1,
        "Среднее по группам",
        "Сгруппируйте строки по столбцу `department` и найдите среднее "
        "значение `salary` в каждой группе. Выведите группы в алфавитном "
        "порядке, по одной на строку, в формате `department:mean`, где среднее "
        "округлено до двух знаков после запятой.",
        "CSV-таблица с заголовком `department,salary`; доступна программе как "
        "файловый объект `dataset`.",
        "Строки вида `department:mean` в алфавитном порядке отделов.",
        csv_text(
            "department,salary",
            [
                "it,100",
                "hr,80",
                "it,120",
                "sales,90",
                "hr,100",
                "sales,110",
                "it,110",
            ],
        ),
        [
            csv_text(
                "department,salary",
                ["it,100", "hr,80", "it,120", "hr,90", "sales,70", "sales,110"],
            ),
            csv_text(
                "department,salary",
                ["it,90", "hr,70", "it,110", "sales,80", "hr,90", "sales,100", "it,101"],
            ),
            csv_text(
                "department,salary",
                [
                    "sales,60",
                    "it,80",
                    "hr,50",
                    "sales,71",
                    "it,90",
                    "hr,70",
                    "sales,80",
                    "it,101",
                ],
            ),
            csv_text(
                "department,salary",
                [
                    "hr,40",
                    "sales,50",
                    "it,60",
                    "hr,61",
                    "sales,70",
                    "it,80",
                    "hr,81",
                    "sales,91",
                    "it,100",
                ],
            ),
            csv_text(
                "department,salary",
                [
                    "it,10",
                    "hr,25",
                    "sales,30",
                    "it,45",
                    "hr,55",
                    "sales,60",
                    "it,70",
                    "hr,85",
                    "sales,90",
                    "it,100",
                ],
            ),
        ],
        solve_grouping_mean,
    )
    add_task(
        "kg-grouping",
        2,
        "Частоты значений",
        "Посчитайте, сколько раз встречается каждое значение в столбце "
        "`city`. Выведите строки в формате `city:count`, сначала с большим "
        "количеством, а при равенстве — в алфавитном порядке названий.",
        "CSV-таблица с заголовком `order_id,city`; доступна программе как "
        "файловый объект `dataset`.",
        "Строки вида `city:count`, отсортированные по убыванию count, затем по "
        "названию города.",
        csv_text(
            "order_id,city",
            [
                "1,Moscow",
                "2,Kazan",
                "3,Moscow",
                "4,Omsk",
                "5,Moscow",
                "6,Kazan",
                "7,Omsk",
                "8,Omsk",
            ],
        ),
        [
            csv_text(
                "order_id,city",
                ["1,Moscow", "2,Kazan", "3,Moscow", "4,Omsk", "5,Kazan", "6,Moscow"],
            ),
            csv_text(
                "order_id,city",
                ["1,Kazan", "2,Omsk", "3,Kazan", "4,Ufa", "5,Omsk", "6,Kazan", "7,Ufa"],
            ),
            csv_text(
                "order_id,city",
                [
                    "1,Sochi",
                    "2,Perm",
                    "3,Sochi",
                    "4,Tula",
                    "5,Perm",
                    "6,Sochi",
                    "7,Tula",
                    "8,Perm",
                ],
            ),
            csv_text(
                "order_id,city",
                [
                    "1,Moscow",
                    "2,Kazan",
                    "3,Omsk",
                    "4,Moscow",
                    "5,Ufa",
                    "6,Kazan",
                    "7,Omsk",
                    "8,Moscow",
                    "9,Ufa",
                ],
            ),
            csv_text(
                "order_id,city",
                [
                    "1,Omsk",
                    "2,Ufa",
                    "3,Omsk",
                    "4,Kazan",
                    "5,Ufa",
                    "6,Perm",
                    "7,Omsk",
                    "8,Ufa",
                    "9,Perm",
                    "10,Kazan",
                ],
            ),
        ],
        solve_grouping_counts,
    )
    add_task(
        "kg-grouping",
        3,
        "Количество по группам",
        "Сгруппируйте строки по столбцу `customer` и посчитайте количество "
        "строк в каждой группе. Выведите группы в алфавитном порядке в "
        "формате `customer:count`.",
        "CSV-таблица с заголовком `customer,amount`; доступна программе как "
        "файловый объект `dataset`.",
        "Строки вида `customer:count` в алфавитном порядке клиентов.",
        csv_text(
            "customer,amount",
            [
                "anna,100",
                "boris,200",
                "anna,150",
                "vera,90",
                "boris,120",
                "anna,80",
                "boris,70",
            ],
        ),
        [
            csv_text(
                "customer,amount",
                ["anna,100", "boris,200", "anna,150", "vera,90", "boris,120", "anna,80"],
            ),
            csv_text(
                "customer,amount",
                ["dina,50", "alex,70", "dina,90", "olga,60", "alex,80", "dina,40", "olga,30"],
            ),
            csv_text(
                "customer,amount",
                [
                    "pavel,10",
                    "marina,20",
                    "pavel,30",
                    "igor,40",
                    "marina,50",
                    "pavel,60",
                    "igor,70",
                    "marina,80",
                ],
            ),
            csv_text(
                "customer,amount",
                [
                    "vera,11",
                    "timur,22",
                    "vera,33",
                    "olga,44",
                    "timur,55",
                    "vera,66",
                    "olga,77",
                    "timur,88",
                    "olga,99",
                ],
            ),
            csv_text(
                "customer,amount",
                [
                    "anna,5",
                    "boris,15",
                    "vera,25",
                    "anna,35",
                    "boris,45",
                    "vera,55",
                    "anna,65",
                    "boris,75",
                    "vera,85",
                    "anna,95",
                ],
            ),
        ],
        solve_grouping_count,
    )
    add_task(
        "kg-grouping",
        4,
        "Максимум по группам",
        "Для каждого значения в столбце `store` найдите максимальное значение "
        "в столбце `price`. Выведите результаты в алфавитном порядке магазинов "
        "в формате `store:price`.",
        "CSV-таблица с заголовком `store,price`; доступна программе как "
        "файловый объект `dataset`.",
        "Строки вида `store:price` в алфавитном порядке магазинов.",
        csv_text(
            "store,price",
            [
                "center,120",
                "north,90",
                "center,150",
                "south,110",
                "north,130",
                "south,95",
                "center,140",
            ],
        ),
        [
            csv_text(
                "store,price",
                ["north,90", "south,110", "north,95", "south,120", "north,100", "south,105"],
            ),
            csv_text(
                "store,price",
                [
                    "east,200",
                    "west,150",
                    "east,180",
                    "west,170",
                    "east,210",
                    "west,160",
                    "east,190",
                ],
            ),
            csv_text(
                "store,price",
                [
                    "center,50",
                    "north,60",
                    "center,70",
                    "south,80",
                    "north,90",
                    "south,100",
                    "center,110",
                    "south,120",
                ],
            ),
            csv_text(
                "store,price",
                [
                    "north,10",
                    "south,20",
                    "east,30",
                    "north,40",
                    "south,50",
                    "east,60",
                    "north,70",
                    "south,80",
                    "east,90",
                ],
            ),
            csv_text(
                "store,price",
                [
                    "center,5",
                    "north,15",
                    "south,25",
                    "center,35",
                    "north,45",
                    "south,55",
                    "center,65",
                    "north,75",
                    "south,85",
                    "center,95",
                ],
            ),
        ],
        solve_grouping_max,
    )


def build_ml() -> None:
    add_task(
        "kg-ml",
        1,
        "Мажоритарный класс",
        "Последние 20% строк таблицы используются как тест, а первые 80% — "
        "как обучающая часть. Определите мажоритарный (самый частый) класс в "
        "обучающей части и примените его ко всем тестовым строкам. Выведите "
        "класс и accuracy через пробел; accuracy округлите до двух знаков "
        "после запятой. Классы записаны числами 0 и 1, число строк кратно 5.",
        "CSV-таблица с заголовком `x,label`; доступна программе как файловый "
        "объект `dataset`.",
        "Класс и accuracy через пробел, accuracy — с двумя знаками после "
        "запятой.",
        csv_text(
            "x,label",
            [
                "1,0",
                "2,0",
                "3,1",
                "4,0",
                "5,0",
                "6,1",
                "7,0",
                "8,1",
                "9,0",
                "10,1",
            ],
        ),
        [
            csv_text(
                "x,label",
                [
                    "1,1",
                    "2,1",
                    "3,0",
                    "4,1",
                    "5,1",
                    "6,0",
                    "7,0",
                    "8,1",
                    "9,0",
                    "10,1",
                ],
            ),
            csv_text(
                "x,label",
                [
                    "1,0",
                    "2,0",
                    "3,1",
                    "4,0",
                    "5,1",
                    "6,0",
                    "7,0",
                    "8,1",
                    "9,1",
                    "10,0",
                ],
            ),
            csv_text(
                "x,label",
                [
                    "1,1",
                    "2,0",
                    "3,1",
                    "4,1",
                    "5,1",
                    "6,0",
                    "7,1",
                    "8,1",
                    "9,0",
                    "10,0",
                ],
            ),
            csv_text(
                "x,label",
                [
                    "1,0",
                    "2,1",
                    "3,0",
                    "4,0",
                    "5,1",
                    "6,1",
                    "7,0",
                    "8,0",
                    "9,0",
                    "10,0",
                ],
            ),
            csv_text(
                "x,label",
                [
                    "1,1",
                    "2,1",
                    "3,1",
                    "4,0",
                    "5,1",
                    "6,0",
                    "7,1",
                    "8,0",
                    "9,1",
                    "10,1",
                ],
            ),
        ],
        solve_ml_majority,
    )
    add_task(
        "kg-ml",
        2,
        "RMSE среднего",
        "Базовая модель предсказывает для каждой строки среднее значение "
        "столбца `y`, вычисленное по всей таблице. Найдите RMSE (корень из "
        "среднего квадрата ошибки) и выведите его с двумя знаками после "
        "запятой.",
        "CSV-таблица с заголовком `y`; доступна программе как файловый объект "
        "`dataset`.",
        "Одно число с двумя знаками после запятой — RMSE базовой модели.",
        csv_text("y", ["10", "12", "14", "16", "18", "20"]),
        [
            csv_text("y", ["5", "7", "9", "11", "13"]),
            csv_text("y", ["10", "10", "10", "10", "10", "10"]),
            csv_text("y", ["2", "4", "4", "4", "5", "9"]),
            csv_text("y", ["100", "90", "80", "70", "60"]),
            csv_text("y", ["1", "2", "4", "8", "16", "32"]),
        ],
        solve_ml_rmse,
    )
    add_task(
        "kg-ml",
        3,
        "Среднее как прогноз",
        "Последняя строка таблицы — тестовая, остальные строки — обучающая "
        "часть. Обучающая модель всегда предсказывает среднее значение `y` по "
        "обучающей части. Выведите это предсказание с двумя знаками после "
        "запятой.",
        "CSV-таблица с заголовком `x,y`; доступна программе как файловый "
        "объект `dataset`.",
        "Одно число с двумя знаками после запятой — предсказание для последней "
        "строки.",
        csv_text(
            "x,y",
            ["1,10", "2,12", "3,14", "4,16", "5,18", "6,20"],
        ),
        [
            csv_text("x,y", ["1,5", "2,7", "3,9", "4,11", "5,20"]),
            csv_text("x,y", ["1,10", "2,12", "3,14", "4,16", "5,18", "6,25"]),
            csv_text(
                "x,y",
                ["1,5", "2,8", "3,11", "4,14", "5,17", "6,20", "7,30"],
            ),
            csv_text(
                "x,y",
                [
                    "1,2",
                    "2,4",
                    "3,6",
                    "4,8",
                    "5,10",
                    "6,12",
                    "7,14",
                    "8,40",
                ],
            ),
            csv_text(
                "x,y",
                [
                    "1,10",
                    "2,20",
                    "3,30",
                    "4,40",
                    "5,50",
                    "6,60",
                    "7,70",
                    "8,80",
                    "9,200",
                ],
            ),
        ],
        solve_ml_mean_prediction,
    )
    add_task(
        "kg-ml",
        4,
        "Наклон регрессии",
        "Оцените наклон линейной регрессии `y` на `x` по формуле "
        "cov(x, y) / var(x). Используйте выборочные ковариацию и дисперсию "
        "pandas. Выведите наклон с двумя знаками после запятой.",
        "CSV-таблица с заголовком `x,y`; доступна программе как файловый "
        "объект `dataset`.",
        "Одно число с двумя знаками после запятой — наклон прямой.",
        csv_text("x,y", ["1,3", "2,5", "3,7", "4,9", "5,11"]),
        [
            csv_text("x,y", ["1,2", "2,4", "3,5", "4,7", "5,8"]),
            csv_text("x,y", ["1,10", "2,8", "3,6", "4,4", "5,2"]),
            csv_text("x,y", ["2,5", "4,9", "6,13", "8,17", "10,21"]),
            csv_text(
                "x,y",
                ["1,1", "2,3", "3,2", "4,5", "5,4", "6,7", "7,6"],
            ),
            csv_text(
                "x,y",
                ["1,4", "2,6", "3,7", "4,9", "5,10", "6,12"],
            ),
        ],
        solve_ml_slope,
    )


# ---------------------------------------------------------------------------
# Validation and output
# ---------------------------------------------------------------------------


def validate_specs() -> None:
    if len(SPECS) != 20:
        raise AssertionError(f"expected 20 tasks, got {len(SPECS)}")
    if list(BLOCKS) != [spec["block"] for spec in SPECS[::4]]:
        raise AssertionError("tasks are not grouped in the required block order")

    for block, title in BLOCKS.items():
        block_specs = [spec for spec in SPECS if spec["block"] == block]
        if len(block_specs) != 4:
            raise AssertionError(f"{block}: expected 4 tasks, got {len(block_specs)}")
        if [spec["number"] for spec in block_specs] != [1, 2, 3, 4]:
            raise AssertionError(f"{block}: task numbers must be 1..4")
        if any(spec["block_title"] != title for spec in block_specs):
            raise AssertionError(f"{block}: wrong block_title")

    for index, spec in enumerate(SPECS, start=1):
        task_id = spec["id"]
        if tuple(spec) != TASK_KEYS:
            raise AssertionError(f"{task_id}: unexpected keys {tuple(spec)}")
        if spec["code"] != f"KG{index}":
            raise AssertionError(f"{task_id}: wrong code {spec['code']}")
        if spec["time_limit_seconds"] != TIME_LIMIT_SECONDS:
            raise AssertionError(f"{task_id}: wrong time limit")
        if spec["budget_seconds"] != BUDGET_SECONDS:
            raise AssertionError(f"{task_id}: wrong budget")
        if not spec["sample_input"].isascii():
            raise AssertionError(f"{task_id}: sample input must be ASCII")
        if spec["sample_output"] != SOLVERS[task_id](spec["sample_input"]).strip("\n"):
            raise AssertionError(f"{task_id}: sample output mismatch")
        if len(spec["tests"]) != 5:
            raise AssertionError(f"{task_id}: expected 5 tests")
        seen: set[str] = set()
        for case in spec["tests"]:
            if tuple(case) != TEST_KEYS:
                raise AssertionError(f"{task_id}: unexpected test keys {tuple(case)}")
            if not case["input"].isascii():
                raise AssertionError(f"{task_id}: test input must be ASCII")
            if case["input"] in seen:
                raise AssertionError(f"{task_id}: duplicate test input")
            seen.add(case["input"])
            expected = SOLVERS[task_id](case["input"]).strip("\n")
            if case["output"] != expected:
                raise AssertionError(
                    f"{task_id}: output mismatch for {case['input']!r}: "
                    f"{case['output']!r} != {expected!r}"
                )
            if not expected:
                raise AssertionError(f"{task_id}: empty expected output")


def validate_file() -> None:
    data = json.loads(OUT.read_text(encoding="utf-8"))
    if not isinstance(data, list) or len(data) != 20:
        raise AssertionError("generated JSON must contain exactly 20 tasks")
    if any("exam" in spec for spec in data):
        raise AssertionError("generated JSON must not contain an exam key")

    for index, spec in enumerate(data, start=1):
        task_id = spec["id"]
        if tuple(spec) != TASK_KEYS:
            raise AssertionError(f"{task_id}: key order/content changed in JSON")
        if spec["code"] != f"KG{index}":
            raise AssertionError(f"{task_id}: bad code in JSON")
        if len(spec["tests"]) != 5:
            raise AssertionError(f"{task_id}: bad test count in JSON")
        if spec["sample_output"] != SOLVERS[task_id](spec["sample_input"]).strip("\n"):
            raise AssertionError(f"{task_id}: sample output mismatch after reload")
        for case in spec["tests"]:
            if case["output"] != SOLVERS[task_id](case["input"]).strip("\n"):
                raise AssertionError(f"{task_id}: output mismatch after reload")


def print_summary() -> None:
    print(f"wrote {OUT}")
    print(f"tasks: {len(SPECS)}")
    for block, title in BLOCKS.items():
        count = sum(1 for spec in SPECS if spec["block"] == block)
        print(f"  {block} ({title}): {count}")
    print(f"tests: {sum(len(spec['tests']) for spec in SPECS)}")
    print("all samples and tests validated")


def main() -> None:
    build_python()
    build_pandas()
    build_cleaning()
    build_grouping()
    build_ml()
    validate_specs()
    OUT.write_text(
        json.dumps(SPECS, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    validate_file()
    print_summary()


if __name__ == "__main__":
    main()
