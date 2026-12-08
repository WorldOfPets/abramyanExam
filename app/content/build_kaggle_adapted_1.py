"""Build and validate the offline Kaggle-Learn-style task pack (adaptation 1).

Task ideas are inspired by the exercise notebooks of five Kaggle Learn courses
(Apache-2.0).  All statements, datasets and reference solutions here are
original adaptations: the generated JSON contains only task text, samples and
expected outputs.

The generated file is ``tasks_kaggle_adapted_1.json``.  Students receive the
raw input as a file-like object named ``dataset`` (an ``io.StringIO``).  CSV
tasks are solved with ``pd.read_csv(dataset)``; the reference solvers below use
``pd.read_csv(io.StringIO(raw))``.

Run from the repository root::

    uv run python app/content/build_kaggle_adapted_1.py
"""

from __future__ import annotations

import io
import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd

OUT = Path(__file__).with_name("tasks_kaggle_adapted_1.json")

BLOCKS = {
    "kl-pandas": {
        "title": "Pandas",
        "code": "KL-PD",
        "course": "Pandas",
        "source_url": "https://www.kaggle.com/learn/pandas",
        "lessons": ["ex0", "ex1", "ex2", "ex3", "ex4"],
    },
    "kl-cleaning": {
        "title": "Data Cleaning",
        "code": "KL-CL",
        "course": "Data Cleaning",
        "source_url": "https://www.kaggle.com/learn/data-cleaning",
        "lessons": ["ex1", "ex2", "ex3", "ex4", "ex5"],
    },
    "kl-viz": {
        "title": "Data Visualization",
        "code": "KL-VZ",
        "course": "Data Visualization",
        "source_url": "https://www.kaggle.com/learn/data-visualization",
        "lessons": ["ex2", "ex3", "ex4", "ex5", "ex6"],
    },
    "kl-ml": {
        "title": "Intro to Machine Learning",
        "code": "KL-ML",
        "course": "Intro to Machine Learning",
        "source_url": "https://www.kaggle.com/learn/intro-to-machine-learning",
        "lessons": ["ex2", "ex3", "ex4", "ex5", "ex6"],
    },
    "kl-ml-intermediate": {
        "title": "Intermediate Machine Learning",
        "code": "KL-MLI",
        "course": "Intermediate Machine Learning",
        "source_url": "https://www.kaggle.com/learn/intermediate-machine-learning",
        "lessons": ["ex1", "ex2", "ex3", "ex5", "ex7"],
    },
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
    "source_url",
    "course",
    "lesson",
)
TEST_KEYS = ("input", "output")
TESTS_PER_TASK = 6

SPECS: list[dict] = []
SOLVERS: dict[str, Callable[[str], str]] = {}


def csv_text(header: str, rows: list[str]) -> str:
    """Build a small CSV document; fields never contain commas or newlines."""
    return "\n".join([header, *rows])


# ---------------------------------------------------------------------------
# Reference solvers
# ---------------------------------------------------------------------------


def solve_pandas_shape(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return f"{df.shape[0]} {df.shape[1]}"


def solve_pandas_filter(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return str(int((df["points"] >= 90).sum()))


def solve_pandas_median(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return f"{df['price'].median():.2f}"


def solve_pandas_group_mean(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    means = df.groupby("country", sort=True)["points"].mean()
    best = means.idxmax()
    return f"{best} {means.loc[best]:.2f}"


def solve_pandas_region(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    counts = df["region"].fillna("Unknown").value_counts()
    return f"{counts.index[0]} {int(counts.iloc[0])}"


def solve_cleaning_missing_pct(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    share = int(df.isna().sum().sum()) / df.size * 100
    return f"{share:.2f}"


def solve_cleaning_minmax(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    low = df["goal"].min()
    high = df["goal"].max()
    scaled = (df["goal"] - low) / (high - low)
    return " ".join(f"{value:.2f}" for value in scaled)


def solve_cleaning_days(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    days = pd.to_datetime(df["date"], format="%m/%d/%Y").dt.day
    return " ".join(str(int(day)) for day in days)


def solve_cleaning_country(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    normalized = df["country"].astype(str).str.strip().str.lower()
    aliases = {"usa", "u.s.a.", "usofa", "us"}
    return str(int(normalized.isin(aliases).sum()))


def solve_cleaning_dropna(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    complete_rows = int(df.dropna().shape[0])
    dropped_columns = int(df.shape[1] - df.dropna(axis=1).shape[1])
    return f"{complete_rows} {dropped_columns}"


def solve_viz_totals(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    totals = df.groupby("museum")["visitors"].sum()
    best = totals.idxmax()
    return f"{best} {int(totals.loc[best])}"


def solve_viz_platform(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    racing = df[df["genre"] == "racing"]
    means = racing.groupby("platform")["score"].mean()
    best = means.idxmax()
    return f"{best} {means.loc[best]:.2f}"


def solve_viz_heatmap(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    means = df.groupby(["genre", "platform"])["score"].mean()
    best = means.idxmax()
    return f"{best[0]} {best[1]} {means.loc[best]:.2f}"


def solve_viz_corr(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return f"{df['sugar'].corr(df['win']):.2f}"


def solve_viz_group_diff(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    means = df.groupby("diagnosis")["area"].mean()
    return f"{means['M'] - means['B']:.2f}"


def solve_ml_overview(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return f"{len(df)} {df['price'].mean():.2f}"


def solve_ml_mean_mae(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    prediction = df["price"].mean()
    mae = (df["price"] - prediction).abs().mean()
    return f"{mae:.2f}"


def solve_ml_holdout_rmse(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    split = int(len(df) * 0.7)
    train = df.iloc[:split]
    valid = df.iloc[split:]
    prediction = train["price"].mean()
    rmse = ((valid["price"] - prediction) ** 2).mean() ** 0.5
    return f"{rmse:.2f}"


def solve_ml_majority(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    counts = df["label"].value_counts()
    accuracy = counts.iloc[0] / len(df)
    return f"{accuracy:.2f}"


def solve_ml_neighborhood_mae(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    prediction = df.groupby("neighborhood")["price"].transform("mean")
    mae = (df["price"] - prediction).abs().mean()
    return f"{mae:.2f}"


def solve_mli_missing_axes(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    columns = int(df.isna().any().sum())
    rows = int(df.isna().any(axis=1).sum())
    return f"{columns} {rows}"


def solve_mli_impute_mean(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    missing = int(df["area"].isna().sum())
    mean_area = df["area"].mean()
    return f"{missing} {mean_area:.2f}"


def solve_mli_ordinal(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    categories = sorted(df["city"].unique())
    mapping = {name: index for index, name in enumerate(categories)}
    codes = df["city"].map(mapping)
    return " ".join(str(int(code)) for code in codes)


def solve_mli_folds(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    mean_mae = df["mae"].mean()
    best_fold = df.loc[df["mae"].idxmin(), "fold"]
    return f"{mean_mae:.2f} {int(best_fold)}"


def solve_mli_correlation(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    features = [column for column in df.columns if column not in {"id", "price"}]
    correlations = df[features].corrwith(df["price"]).abs()
    return str(correlations.idxmax())


# ---------------------------------------------------------------------------
# Task construction
# ---------------------------------------------------------------------------


def add_task(
    block: str,
    title: str,
    statement: str,
    input_format: str,
    output_format: str,
    cases: list[str],
    solver: Callable[[str], str],
    lesson: str,
) -> None:
    meta = BLOCKS[block]
    number = sum(1 for spec in SPECS if spec["block"] == block) + 1
    task_id = f"{block}-{number:02d}"

    if len(cases) != TESTS_PER_TASK:
        raise ValueError(f"{task_id}: expected {TESTS_PER_TASK} cases, got {len(cases)}")
    if len(set(cases)) != len(cases):
        raise ValueError(f"{task_id}: duplicate case inputs")
    if lesson not in meta["lessons"]:
        raise ValueError(f"{task_id}: unexpected lesson {lesson}")

    tests = [
        {
            "input": case.strip("\n"),
            "output": solver(case).strip("\n"),
        }
        for case in cases
    ]
    spec = {
        "id": task_id,
        "block": block,
        "block_title": meta["title"],
        "number": number,
        "code": f"{meta['code']}-{number}",
        "title": title,
        "statement": statement.strip(),
        "input_format": input_format.strip(),
        "output_format": output_format.strip(),
        "sample_input": tests[0]["input"],
        "sample_output": tests[0]["output"],
        "tests": tests,
        "source_url": meta["source_url"],
        "course": meta["course"],
        "lesson": lesson,
    }
    SPECS.append(spec)
    SOLVERS[task_id] = solver


READ_CSV = "`dataset` — файловый объект; читайте таблицу через `pd.read_csv(dataset)`."


def build_pandas() -> None:
    add_task(
        "kl-pandas",
        "Размер таблицы",
        "По мотивам Kaggle Learn: Pandas.\n\n"
        "Загрузите CSV-таблицу и выведите её размер: сначала количество строк, "
        "затем количество столбцов. Заголовок строкой данных не считается.",
        f"CSV-таблица с заголовком. {READ_CSV}",
        "Два целых числа через пробел: число строк и число столбцов.",
        [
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
            csv_text(
                "city,area,population",
                ["Moscow,2511,13", "Kazan,425,1", "Omsk,573,1", "Samara,541,1"],
            ),
        ],
        solve_pandas_shape,
        "ex0",
    )
    add_task(
        "kl-pandas",
        "Фильтр по очкам",
        "По мотивам Kaggle Learn: Pandas.\n\n"
        "В таблице вин указаны страна и оценка `points`. Посчитайте, сколько "
        "вин получили не меньше 90 баллов. Используйте фильтрацию строк.",
        f"CSV-таблица с заголовком `name,country,points`. {READ_CSV}",
        "Одно целое число — количество вин с оценкой не меньше 90.",
        [
            csv_text(
                "name,country,points",
                [
                    "Riesling,Germany,88",
                    "Chianti,Italy,95",
                    "Rioja,Spain,91",
                    "Merlot,France,89",
                    "Barolo,Italy,96",
                    "Malbec,Argentina,90",
                ],
            ),
            csv_text(
                "name,country,points",
                [
                    "Sauvignon,France,85",
                    "Tempranillo,Spain,90",
                    "Nebbiolo,Italy,91",
                    "Syrah,France,89",
                    "Zinfandel,USA,95",
                ],
            ),
            csv_text(
                "name,country,points",
                [
                    "Pinot,France,92",
                    "Riesling,Germany,88",
                    "Sangiovese,Italy,94",
                    "Grenache,Spain,90",
                    "Merlot,France,87",
                    "Barolo,Italy,96",
                    "Shiraz,Australia,91",
                ],
            ),
            csv_text(
                "name,country,points",
                [
                    "Chenin,France,89",
                    "Malbec,Argentina,90",
                    "Carmenere,Chile,88",
                    "Tannat,Uruguay,91",
                ],
            ),
            csv_text(
                "name,country,points",
                [
                    "Riesling,Germany,95",
                    "Chianti,Italy,90",
                    "Rioja,Spain,85",
                    "Merlot,France,92",
                    "Barolo,Italy,88",
                    "Malbec,Argentina,97",
                    "Shiraz,Australia,91",
                    "Zinfandel,USA,89",
                ],
            ),
            csv_text(
                "name,country,points",
                [
                    "Sauvignon,France,90",
                    "Tempranillo,Spain,90",
                    "Nebbiolo,Italy,89",
                    "Syrah,France,91",
                    "Zinfandel,USA,92",
                    "Pinot,France,88",
                ],
            ),
        ],
        solve_pandas_filter,
        "ex1",
    )
    add_task(
        "kl-pandas",
        "Медиана цены",
        "По мотивам Kaggle Learn: Pandas.\n\n"
        "В таблице указаны цены вин. Найдите медиану столбца `price` и выведите "
        "её с двумя знаками после запятой. Если строк чётное число, медиана — "
        "среднее двух центральных значений.",
        f"CSV-таблица с заголовком `name,price`; все цены заданы числами. {READ_CSV}",
        "Одно число с двумя знаками после запятой — медиана цен.",
        [
            csv_text(
                "name,price",
                [
                    "Riesling,235",
                    "Chianti,110",
                    "Rioja,90",
                    "Merlot,80",
                    "Barolo,60",
                    "Malbec,45",
                ],
            ),
            csv_text(
                "name,price",
                ["Sauvignon,20", "Tempranillo,25", "Nebbiolo,30", "Syrah,35", "Zinfandel,40"],
            ),
            csv_text(
                "name,price",
                [
                    "Pinot,12",
                    "Riesling,18",
                    "Sangiovese,22",
                    "Grenache,27",
                    "Merlot,31",
                    "Barolo,44",
                    "Shiraz,50",
                ],
            ),
            csv_text(
                "name,price",
                ["Chenin,100", "Malbec,80", "Carmenere,60", "Tannat,40"],
            ),
            csv_text(
                "name,price",
                ["Riesling,15", "Chianti,15", "Rioja,20", "Merlot,25", "Barolo,30"],
            ),
            csv_text(
                "name,price",
                [
                    "Sauvignon,55",
                    "Tempranillo,45",
                    "Nebbiolo,35",
                    "Syrah,25",
                    "Zinfandel,15",
                    "Pinot,5",
                ],
            ),
        ],
        solve_pandas_median,
        "ex2",
    )
    add_task(
        "kl-pandas",
        "Лучшая страна по среднему баллу",
        "По мотивам Kaggle Learn: Pandas.\n\n"
        "В таблице есть страна и оценка дегустатора. Сгруппируйте строки по "
        "`country`, найдите средний `points` в каждой группе и выведите страну "
        "с наибольшим средним, а затем само среднее с двумя знаками. Средние "
        "значения не совпадают.",
        f"CSV-таблица с заголовком `taster,country,points`. {READ_CSV}",
        "Строка из двух частей через пробел: страна и средний балл "
        "(два знака после запятой).",
        [
            csv_text(
                "taster,country,points",
                [
                    "Anna,France,90",
                    "Boris,France,88",
                    "Vera,Italy,92",
                    "Gleb,Italy,94",
                    "Dina,Italy,91",
                    "Egor,Spain,89",
                    "Zoya,Spain,87",
                    "Igor,USA,90",
                ],
            ),
            csv_text(
                "taster,country,points",
                [
                    "Anna,USA,88",
                    "Boris,USA,90",
                    "Vera,France,91",
                    "Gleb,Italy,85",
                    "Dina,Italy,87",
                    "Egor,Spain,93",
                    "Zoya,Spain,95",
                ],
            ),
            csv_text(
                "taster,country,points",
                [
                    "Anna,Germany,90",
                    "Boris,Germany,92",
                    "Vera,Germany,94",
                    "Gleb,France,95",
                    "Dina,France,91",
                    "Egor,Italy,88",
                    "Zoya,Spain,89",
                    "Igor,Spain,91",
                    "Kirill,Portugal,96",
                ],
            ),
            csv_text(
                "taster,country,points",
                [
                    "Anna,USA,80",
                    "Boris,USA,82",
                    "Vera,USA,84",
                    "Gleb,Italy,85",
                    "Dina,Italy,87",
                    "Egor,France,88",
                    "Zoya,France,90",
                    "Igor,Spain,91",
                ],
            ),
            csv_text(
                "taster,country,points",
                [
                    "Anna,Japan,95",
                    "Boris,Japan,93",
                    "Vera,Korea,90",
                    "Gleb,Korea,92",
                    "Dina,Korea,94",
                    "Egor,China,96",
                    "Zoya,India,91",
                    "Igor,India,89",
                ],
            ),
            csv_text(
                "taster,country,points",
                [
                    "Anna,Brazil,87",
                    "Boris,Brazil,89",
                    "Vera,Brazil,91",
                    "Gleb,Argentina,90",
                    "Dina,Argentina,92",
                    "Egor,Chile,94",
                    "Zoya,Chile,93",
                    "Igor,Chile,95",
                    "Kirill,Peru,88",
                ],
            ),
        ],
        solve_pandas_group_mean,
        "ex3",
    )
    add_task(
        "kl-pandas",
        "Самый частый регион",
        "По мотивам Kaggle Learn: Pandas.\n\n"
        "В столбце `region` часть ячеек пустая. Замените пропуски строкой "
        "`Unknown`, посчитайте частоты значений и выведите самое частое "
        "значение и его количество через пробел. Самый частый регион "
        "единственный.",
        f"CSV-таблица с заголовком `id,region`; пустая ячейка region означает "
        f"пропуск. {READ_CSV}",
        "Строка из двух частей через пробел: значение region и число его "
        "вхождений.",
        [
            csv_text(
                "id,region",
                ["1,Napa", "2,", "3,Sonoma", "4,Napa", "5,", "6,Napa", "7,Sonoma"],
            ),
            csv_text(
                "id,region",
                [
                    "1,Napa",
                    "2,Napa",
                    "3,Napa",
                    "4,Sonoma",
                    "5,",
                    "6,Sonoma",
                    "7,",
                    "8,Napa",
                ],
            ),
            csv_text(
                "id,region",
                ["1,Bordeaux", "2,Bordeaux", "3,Bordeaux", "4,Bordeaux", "5,Sonoma", "6,"],
            ),
            csv_text(
                "id,region",
                ["1,Tuscany", "2,Tuscany", "3,Tuscany", "4,Napa", "5,"],
            ),
            csv_text(
                "id,region",
                [
                    "1,Sonoma",
                    "2,Napa",
                    "3,Sonoma",
                    "4,Napa",
                    "5,Sonoma",
                    "6,Napa",
                    "7,Sonoma",
                    "8,Sonoma",
                    "9,",
                ],
            ),
            csv_text(
                "id,region",
                ["1,Bordeaux", "2,Bordeaux", "3,Bordeaux", "4,Napa", "5,Napa", "6,"],
            ),
        ],
        solve_pandas_region,
        "ex4",
    )


def build_cleaning() -> None:
    add_task(
        "kl-cleaning",
        "Доля пропущенных ячеек",
        "По мотивам Kaggle Learn: Data Cleaning.\n\n"
        "В таблице часть ячеек пустая; при чтении они становятся пропусками. "
        "Посчитайте долю пропусков от всех ячеек таблицы и выведите процент с "
        "двумя знаками. Формула: `missing / (rows * columns) * 100`.",
        f"CSV-таблица с заголовком; пустая ячейка означает пропуск. {READ_CSV}",
        "Одно число с двумя знаками после запятой — процент пропущенных ячеек.",
        [
            csv_text(
                "id,name,city,score",
                [
                    "1,Anna,Moscow,80",
                    "2,,Kazan,75",
                    "3,Vera,,90",
                    "4,Petr,Omsk,",
                    "5,Olga,,85",
                    "6,Igor,Perm,70",
                ],
            ),
            csv_text(
                "id,city,zip",
                ["1,Moscow,101000", "2,,420000", "3,Kazan,", "4,Omsk,644000", "5,,"],
            ),
            csv_text(
                "id,name,age,city,score",
                [
                    "1,Anna,23,Moscow,80",
                    "2,Boris,,Kazan,75",
                    "3,Vera,31,,90",
                    "4,Petr,45,Omsk,",
                    "5,Olga,,Ufa,85",
                    "6,Igor,35,Perm,70",
                    "7,Dina,27,,88",
                ],
            ),
            csv_text(
                "id,name,city,score",
                ["1,Anna,Moscow,80", "2,Boris,,75", "3,Vera,Samara,", "4,Petr,Omsk,70"],
            ),
            csv_text(
                "id,city,zip",
                [
                    "1,Moscow,101000",
                    "2,,420000",
                    "3,Kazan,",
                    "4,Omsk,644000",
                    "5,,",
                    "6,Perm,614000",
                    "7,,450000",
                    "8,Ufa,",
                ],
            ),
            csv_text(
                "id,name,age,score",
                [
                    "1,Anna,23,80",
                    "2,Boris,,75",
                    "3,Vera,31,",
                    "4,Petr,45,70",
                    "5,Olga,,",
                    "6,Igor,35,65",
                    "7,Dina,27,",
                ],
            ),
        ],
        solve_cleaning_missing_pct,
        "ex1",
    )
    add_task(
        "kl-cleaning",
        "Минимакс-масштабирование",
        "По мотивам Kaggle Learn: Data Cleaning.\n\n"
        "Столбец `goal` содержит суммы сборов. Выполните минимакс-"
        "масштабирование по формуле `(x - min) / (max - min)`. Выведите "
        "масштабированные значения в исходном порядке строк через пробел, "
        "каждое с двумя знаками после запятой. Минимум и максимум не совпадают.",
        f"CSV-таблица с заголовком `campaign,goal`; goal — числа. {READ_CSV}",
        "Столько чисел, сколько строк, через пробел; каждое с двумя знаками.",
        [
            csv_text(
                "campaign,goal",
                ["Alpha,100", "Beta,150", "Gamma,200", "Delta,250", "Epsilon,300"],
            ),
            csv_text("campaign,goal", ["One,10", "Two,30", "Three,20", "Four,50"]),
            csv_text(
                "campaign,goal",
                ["A,5", "B,15", "C,25", "D,35", "E,45", "F,55"],
            ),
            csv_text("campaign,goal", ["Spring,40", "Summer,20", "Autumn,60", "Winter,80"]),
            csv_text("campaign,goal", ["Small,12", "Medium,18", "Large,24"]),
            csv_text("campaign,goal", ["North,7", "South,14", "East,21", "West,28"]),
        ],
        solve_cleaning_minmax,
        "ex2",
    )
    add_task(
        "kl-cleaning",
        "День месяца из даты",
        "По мотивам Kaggle Learn: Data Cleaning.\n\n"
        "В столбце `date` даты записаны в формате `MM/DD/YYYY`. Преобразуйте "
        "их в даты и выведите день месяца для каждой строки в исходном порядке "
        "через пробел.",
        f"CSV-таблица с заголовком `event,date`; даты в формате MM/DD/YYYY. {READ_CSV}",
        "Столько целых чисел, сколько строк, через пробел — дни месяца.",
        [
            csv_text(
                "event,date",
                [
                    "Quake A,01/15/2010",
                    "Quake B,02/03/2011",
                    "Quake C,12/31/2012",
                    "Quake D,07/04/2013",
                    "Quake E,11/09/2014",
                ],
            ),
            csv_text(
                "event,date",
                [
                    "Event 1,03/21/1999",
                    "Event 2,06/30/2001",
                    "Event 3,09/01/2005",
                    "Event 4,12/15/2010",
                ],
            ),
            csv_text(
                "event,date",
                [
                    "A,01/01/2000",
                    "B,01/02/2000",
                    "C,01/03/2000",
                    "D,01/04/2000",
                    "E,01/05/2000",
                    "F,01/06/2000",
                ],
            ),
            csv_text(
                "event,date",
                [
                    "A,04/10/1980",
                    "B,05/20/1985",
                    "C,06/30/1990",
                    "D,07/11/1995",
                    "E,08/22/2000",
                ],
            ),
            csv_text(
                "event,date",
                [
                    "A,02/28/2016",
                    "B,02/29/2016",
                    "C,03/01/2017",
                    "D,04/15/2018",
                    "E,05/31/2019",
                    "F,06/10/2020",
                ],
            ),
            csv_text(
                "event,date",
                [
                    "A,09/09/2009",
                    "B,10/10/2010",
                    "C,11/11/2011",
                    "D,12/12/2012",
                ],
            ),
        ],
        solve_cleaning_days,
        "ex3",
    )
    add_task(
        "kl-cleaning",
        "Единый формат страны",
        "По мотивам Kaggle Learn: Data Cleaning.\n\n"
        "В столбце `country` страны записаны в разных вариантах. Удалите "
        "пробелы по краям и приведите текст к нижнему регистру. Значения "
        "`usa`, `u.s.a.`, `usofa` и `us` считайте одной страной `usa`. "
        "Посчитайте, сколько строк после этого относятся к `usa`.",
        f"CSV-таблица с заголовком `id,country`; регистр и пробелы могут "
        f"отличаться. {READ_CSV}",
        "Одно целое число — количество строк, где получилось `usa`.",
        [
            csv_text(
                "id,country",
                ["1, USA ", "2,usa", "3,U.S.A.", "4,Canada", "5,usofa", "6,usa "],
            ),
            csv_text(
                "id,country",
                ["1,usa", "2,US", "3,Canada", "4,usofa", "5,Mexico"],
            ),
            csv_text(
                "id,country",
                ["1,U.S.A.", "2,Usa", "3,canada", "4, usa ", "5,us", "6,USOFA", "7,Mexico"],
            ),
            csv_text(
                "id,country",
                ["1,usa", "2,canada", "3,mexico", "4,brazil"],
            ),
            csv_text(
                "id,country",
                [
                    "1, USA ",
                    "2,Usa",
                    "3,u.s.a.",
                    "4,US",
                    "5,usofa",
                    "6,Canada",
                    "7,canada ",
                    "8,Mexico",
                ],
            ),
            csv_text(
                "id,country",
                ["1,usa", "2,u.s.a.", "3,usofa", "4,Canada", "5,USA ", "6,Mexico"],
            ),
        ],
        solve_cleaning_country,
        "ex5",
    )
    add_task(
        "kl-cleaning",
        "Удаление неполных строк и столбцов",
        "По мотивам Kaggle Learn: Data Cleaning.\n\n"
        "Удалите строки, в которых есть хотя бы один пропуск. Отдельно "
        "посчитайте, сколько столбцов исходной таблицы содержат хотя бы один "
        "пропуск. Выведите два числа: сколько строк осталось после удаления "
        "неполных строк и сколько столбцов было бы удалено при удалении всех "
        "столбцов с пропусками.",
        f"CSV-таблица с заголовком; пустая ячейка означает пропуск. {READ_CSV}",
        "Два целых числа через пробел: осталось строк, было бы удалено "
        "столбцов.",
        [
            csv_text(
                "id,city,zip,note",
                [
                    "1,Moscow,101000,ok",
                    "2,Kazan,,420000",
                    "3,Vera,630000,ok",
                    "4,Petr,,644000",
                    "5,Olga,614000,",
                    "6,Igor,450000,ok",
                    "7,Dina,420000,",
                ],
            ),
            csv_text(
                "id,name,score",
                [
                    "1,Anna,80",
                    "2,,75",
                    "3,Vera,90",
                    "4,Petr,",
                    "5,,85",
                    "6,Igor,",
                ],
            ),
            csv_text(
                "id,city,zip,note",
                [
                    "1,Moscow,101000,ok",
                    "2,Kazan,420000,ok",
                    "3,,630000,ok",
                    "4,Omsk,644000,",
                    "5,Perm,614000,ok",
                    "6,Ufa,450000,ok",
                    "7,Tula,,ok",
                    "8,Sochi,354000,",
                ],
            ),
            csv_text(
                "id,name,score",
                [
                    "1,Anna,80",
                    "2,Boris,75",
                    "3,,90",
                    "4,Petr,",
                    "5,Olga,85",
                ],
            ),
            csv_text(
                "id,city,zip,note,score",
                [
                    "1,Moscow,101000,ok,80",
                    "2,Kazan,,ok,75",
                    "3,Vera,630000,ok,90",
                    "4,Petr,,ok,70",
                    "5,Olga,614000,,85",
                    "6,Igor,450000,ok,65",
                    "7,Dina,420000,ok,88",
                ],
            ),
            csv_text(
                "id,city,zip,note",
                [
                    "1,Moscow,101000,ok",
                    "2,Kazan,420000,ok",
                    "3,Vera,630000,ok",
                    "4,Petr,644000,",
                    "5,Olga,614000,ok",
                    "6,Igor,450000,ok",
                    "7,Dina,,ok",
                    "8,Egor,420000,ok",
                    "9,Zoya,354000,",
                ],
            ),
        ],
        solve_cleaning_dropna,
        "ex1",
    )


def build_viz() -> None:
    add_task(
        "kl-viz",
        "Суммарная посещаемость",
        "По мотивам Kaggle Learn: Data Visualization.\n\n"
        "В таблице ежемесячная посещаемость музеев. Для каждого музея сложите "
        "посещаемость за все месяцы и найдите музей с максимальной суммой. "
        "Выведите название музея и сумму через пробел. Суммы не совпадают.",
        f"CSV-таблица с заголовком `month,museum,visitors`. {READ_CSV}",
        "Строка из двух частей через пробел: музей и суммарная посещаемость.",
        [
            csv_text(
                "month,museum,visitors",
                [
                    "Jan,History,120",
                    "Feb,History,150",
                    "Mar,History,180",
                    "Jan,Science,200",
                    "Feb,Science,190",
                    "Mar,Science,210",
                    "Jan,Art,90",
                    "Feb,Art,100",
                    "Mar,Art,110",
                ],
            ),
            csv_text(
                "month,museum,visitors",
                [
                    "Jan,History,100",
                    "Feb,History,120",
                    "Mar,History,140",
                    "Jan,Science,90",
                    "Feb,Science,110",
                    "Mar,Science,130",
                    "Jan,Art,150",
                    "Feb,Art,160",
                    "Mar,Art,170",
                ],
            ),
            csv_text(
                "month,museum,visitors",
                [
                    "Jan,Space,50",
                    "Feb,Space,60",
                    "Mar,Space,70",
                    "Jan,History,80",
                    "Feb,History,90",
                    "Mar,History,100",
                    "Jan,Science,120",
                    "Feb,Science,110",
                    "Mar,Science,100",
                ],
            ),
            csv_text(
                "month,museum,visitors",
                [
                    "Jan,History,200",
                    "Feb,History,250",
                    "Mar,History,300",
                    "Jan,Science,220",
                    "Feb,Science,240",
                    "Mar,Science,260",
                ],
            ),
            csv_text(
                "month,museum,visitors",
                [
                    "Jan,Art,300",
                    "Feb,Art,280",
                    "Mar,Art,260",
                    "Jan,History,250",
                    "Feb,History,270",
                    "Mar,History,290",
                    "Jan,Science,200",
                    "Feb,Science,210",
                    "Mar,Science,220",
                ],
            ),
            csv_text(
                "month,museum,visitors",
                [
                    "Jan,Space,400",
                    "Feb,Space,420",
                    "Mar,Space,440",
                    "Jan,Science,390",
                    "Feb,Science,410",
                    "Mar,Science,430",
                ],
            ),
        ],
        solve_viz_totals,
        "ex2",
    )
    add_task(
        "kl-viz",
        "Средний балл жанра по платформам",
        "По мотивам Kaggle Learn: Data Visualization.\n\n"
        "В таблице оценки игр по платформам и жанрам. Оставьте только строки "
        "жанра `racing`, сгруппируйте их по `platform` и найдите среднюю "
        "оценку. Выведите платформу с максимальным средним и это среднее с "
        "двумя знаками. Средние значения не совпадают.",
        f"CSV-таблица с заголовком `title,platform,genre,score`. {READ_CSV}",
        "Строка из двух частей через пробел: платформа и средний балл "
        "(два знака после запятой).",
        [
            csv_text(
                "title,platform,genre,score",
                [
                    "Mario Kart,Wii,racing,8.9",
                    "Gran Turismo,PlayStation,racing,9.2",
                    "Forza,Xbox,racing,9.0",
                    "Zelda,Wii,adventure,9.5",
                    "Halo,Xbox,shooter,9.3",
                    "Uncharted,PlayStation,adventure,9.1",
                ],
            ),
            csv_text(
                "title,platform,genre,score",
                [
                    "Speed Run,PC,racing,8.0",
                    "Speed Run 2,PC,racing,8.4",
                    "Track Day,Switch,racing,9.0",
                    "Track Day 2,Switch,racing,9.4",
                    "City Racer,Xbox,racing,8.8",
                    "Adventure,PC,adventure,9.1",
                    "Shooter,Xbox,shooter,8.7",
                ],
            ),
            csv_text(
                "title,platform,genre,score",
                [
                    "Kart,Wii,racing,9.3",
                    "GT,PlayStation,racing,8.5",
                    "GT2,PlayStation,racing,9.1",
                    "Forza,Xbox,racing,8.9",
                    "Forza2,Xbox,racing,9.5",
                    "Zelda,Wii,adventure,9.0",
                    "Halo,Xbox,shooter,8.8",
                    "Puzzle,PC,puzzle,8.4",
                ],
            ),
            csv_text(
                "title,platform,genre,score",
                [
                    "A,PC,racing,9.0",
                    "B,Switch,racing,9.6",
                    "C,Switch,adventure,8.0",
                    "D,PC,shooter,8.5",
                    "E,Xbox,puzzle,7.5",
                ],
            ),
            csv_text(
                "title,platform,genre,score",
                [
                    "R1,PlayStation,racing,8.7",
                    "R2,PlayStation,racing,9.3",
                    "R3,Xbox,racing,9.4",
                    "R4,Switch,racing,8.9",
                    "R5,PC,racing,8.1",
                    "A,PC,adventure,9.1",
                    "B,Switch,puzzle,8.7",
                    "C,Xbox,shooter,8.5",
                    "D,PlayStation,sports,8.3",
                ],
            ),
            csv_text(
                "title,platform,genre,score",
                [
                    "A,Wii,racing,9.8",
                    "B,PlayStation,racing,9.0",
                    "C,Xbox,racing,9.4",
                    "D,PC,adventure,8.8",
                    "E,Switch,puzzle,8.6",
                    "F,Wii,shooter,8.2",
                ],
            ),
        ],
        solve_viz_platform,
        "ex3",
    )
    add_task(
        "kl-viz",
        "Лучшая пара жанр-платформа",
        "По мотивам Kaggle Learn: Data Visualization.\n\n"
        "В таблице оценки игр по платформам и жанрам. Для каждой пары "
        "`genre` + `platform` найдите среднюю оценку. Выведите жанр, платформу "
        "и среднее с двумя знаками через пробел для пары с максимальным "
        "средним. Максимум единственный.",
        f"CSV-таблица с заголовком `title,platform,genre,score`. {READ_CSV}",
        "Строка из трёх частей через пробел: жанр, платформа и средний балл "
        "(два знака после запятой).",
        [
            csv_text(
                "title,platform,genre,score",
                [
                    "Racing 1,Wii,racing,8.9",
                    "Racing 2,Wii,racing,9.3",
                    "Racing 3,Xbox,racing,9.4",
                    "RPG 1,Switch,rpg,9.6",
                    "RPG 2,PC,rpg,9.0",
                    "Shooter 1,PC,shooter,9.2",
                    "Shooter 2,Xbox,shooter,8.8",
                    "Puzzle 1,Switch,puzzle,8.5",
                    "Puzzle 2,PC,puzzle,8.0",
                ],
            ),
            csv_text(
                "title,platform,genre,score",
                [
                    "Sports 1,PlayStation,sports,8.5",
                    "Sports 2,PlayStation,sports,8.9",
                    "Sports 3,Xbox,sports,8.9",
                    "Racing 1,PC,racing,9.1",
                    "Racing 2,PC,racing,9.5",
                    "Racing 3,Switch,racing,9.5",
                    "RPG 1,PC,rpg,9.0",
                    "RPG 2,Switch,rpg,8.7",
                    "Puzzle 1,Wii,puzzle,8.2",
                    "Puzzle 2,Xbox,puzzle,8.0",
                ],
            ),
            csv_text(
                "title,platform,genre,score",
                [
                    "Adventure 1,PC,adventure,9.0",
                    "Adventure 2,Switch,adventure,9.4",
                    "Shooter 1,PlayStation,shooter,8.8",
                    "Shooter 2,PlayStation,shooter,9.2",
                    "Shooter 3,Xbox,shooter,9.1",
                    "Strategy 1,PC,strategy,9.6",
                    "Strategy 2,PC,strategy,9.0",
                    "Strategy 3,Switch,strategy,8.9",
                    "Sports 1,Wii,sports,8.4",
                    "Puzzle 1,PC,puzzle,9.2",
                ],
            ),
            csv_text(
                "title,platform,genre,score",
                [
                    "Racing 1,Xbox,racing,9.8",
                    "Racing 2,Xbox,racing,9.2",
                    "Racing 3,Wii,racing,8.8",
                    "RPG 1,PlayStation,rpg,9.0",
                    "RPG 2,PC,rpg,9.1",
                    "Shooter 1,Switch,shooter,8.7",
                    "Shooter 2,PC,shooter,8.9",
                    "Puzzle 1,Wii,puzzle,8.5",
                    "Puzzle 2,Xbox,puzzle,8.3",
                ],
            ),
            csv_text(
                "title,platform,genre,score",
                [
                    "Adventure 1,PC,adventure,8.6",
                    "Adventure 2,Xbox,adventure,9.2",
                    "Sports 1,Switch,sports,9.5",
                    "Sports 2,Switch,sports,9.1",
                    "Sports 3,Wii,sports,8.7",
                    "Strategy 1,PlayStation,strategy,9.4",
                    "Strategy 2,PC,strategy,9.0",
                    "Puzzle 1,Xbox,puzzle,8.8",
                    "Puzzle 2,Switch,puzzle,8.4",
                    "Shooter 1,PC,shooter,9.1",
                ],
            ),
            csv_text(
                "title,platform,genre,score",
                [
                    "RPG 1,PC,rpg,9.7",
                    "RPG 2,PC,rpg,9.3",
                    "RPG 3,Xbox,rpg,9.2",
                    "Racing 1,Switch,racing,9.0",
                    "Racing 2,PlayStation,racing,9.3",
                    "Shooter 1,Wii,shooter,8.8",
                    "Shooter 2,Xbox,shooter,8.9",
                    "Puzzle 1,PC,puzzle,9.1",
                    "Puzzle 2,Switch,puzzle,8.6",
                    "Sports 1,PlayStation,sports,8.5",
                    "Sports 2,Xbox,sports,8.7",
                ],
            ),
        ],
        solve_viz_heatmap,
        "ex3",
    )
    add_task(
        "kl-viz",
        "Корреляция сахара и популярности",
        "По мотивам Kaggle Learn: Data Visualization.\n\n"
        "В таблице есть доля сахара (`sugar`) и популярность (`win`). Найдите "
        "коэффициент корреляции Пирсона между этими столбцами и выведите его "
        "с двумя знаками после запятой.",
        f"CSV-таблица с заголовком `name,sugar,win`; значения числовые. {READ_CSV}",
        "Одно число с двумя знаками после запятой — корреляция Пирсона.",
        [
            csv_text(
                "name,sugar,win",
                [
                    "A,0.20,48",
                    "B,0.35,55",
                    "C,0.50,59",
                    "D,0.65,72",
                    "E,0.80,78",
                ],
            ),
            csv_text(
                "name,sugar,win",
                [
                    "A,0.10,80",
                    "B,0.30,73",
                    "C,0.50,69",
                    "D,0.70,60",
                    "E,0.90,56",
                ],
            ),
            csv_text(
                "name,sugar,win",
                [
                    "A,0.1,50",
                    "B,0.2,55",
                    "C,0.3,53",
                    "D,0.4,62",
                    "E,0.5,60",
                    "F,0.6,68",
                ],
            ),
            csv_text(
                "name,sugar,win",
                [
                    "A,0.1,70",
                    "B,0.2,66",
                    "C,0.3,68",
                    "D,0.4,63",
                    "E,0.5,65",
                    "F,0.6,60",
                ],
            ),
            csv_text(
                "name,sugar,win",
                [
                    "A,0.15,40",
                    "B,0.25,48",
                    "C,0.35,44",
                    "D,0.45,56",
                    "E,0.55,52",
                    "F,0.65,64",
                    "G,0.75,60",
                ],
            ),
            csv_text(
                "name,sugar,win",
                [
                    "A,0.2,75",
                    "B,0.4,70",
                    "C,0.6,72",
                    "D,0.8,64",
                    "E,0.9,60",
                ],
            ),
        ],
        solve_viz_corr,
        "ex4",
    )
    add_task(
        "kl-viz",
        "Разница средних площадей",
        "По мотивам Kaggle Learn: Data Visualization.\n\n"
        "В таблице опухоли отмечены как `B` (доброкачественная) или `M` "
        "(злокачественная), а в столбце `area` записана средняя площадь. "
        "Найдите среднее `area` отдельно для `M` и для `B`. Выведите "
        "`mean_M - mean_B` с двумя знаками после запятой.",
        f"CSV-таблица с заголовком `diagnosis,area`; diagnosis равен B или M. {READ_CSV}",
        "Одно число с двумя знаками после запятой — разница средних.",
        [
            csv_text(
                "diagnosis,area",
                ["B,120", "B,140", "B,160", "M,210", "M,230", "M,250"],
            ),
            csv_text(
                "diagnosis,area",
                [
                    "B,100",
                    "B,110",
                    "B,120",
                    "B,130",
                    "M,180",
                    "M,190",
                    "M,200",
                    "M,210",
                ],
            ),
            csv_text(
                "diagnosis,area",
                ["B,90", "B,100", "B,110", "M,140", "M,150", "M,160"],
            ),
            csv_text(
                "diagnosis,area",
                [
                    "B,80",
                    "B,85",
                    "B,90",
                    "B,95",
                    "B,100",
                    "M,120",
                    "M,125",
                    "M,130",
                    "M,135",
                    "M,140",
                ],
            ),
            csv_text(
                "diagnosis,area",
                [
                    "B,200",
                    "B,220",
                    "B,240",
                    "M,260",
                    "M,280",
                    "M,300",
                    "M,320",
                    "M,340",
                ],
            ),
            csv_text(
                "diagnosis,area",
                ["B,50", "B,60", "B,70", "M,75", "M,85", "M,95"],
            ),
        ],
        solve_viz_group_diff,
        "ex5",
    )


def build_ml() -> None:
    add_task(
        "kl-ml",
        "Обзор таблицы",
        "По мотивам Kaggle Learn: Intro to Machine Learning.\n\n"
        "В таблице объявления о продаже домов. Выведите количество строк и "
        "среднюю цену `price` с двумя знаками после запятой.",
        f"CSV-таблица с заголовком `id,area,year,price`. {READ_CSV}",
        "Два числа через пробел: количество строк и средняя цена "
        "(два знака после запятой).",
        [
            csv_text(
                "id,area,year,price",
                [
                    "1,1200,1990,200000",
                    "2,1500,1995,240000",
                    "3,1800,2000,280000",
                    "4,2100,2005,320000",
                    "5,2400,2010,360000",
                    "6,2700,2015,400000",
                ],
            ),
            csv_text(
                "id,area,year,price",
                [
                    "1,800,1980,150000",
                    "2,900,1985,170000",
                    "3,1000,1990,190000",
                    "4,1100,1995,210000",
                    "5,1200,2000,230000",
                ],
            ),
            csv_text(
                "id,area,year,price",
                [
                    "1,1000,1980,120000",
                    "2,1100,1985,140000",
                    "3,1200,1990,160000",
                    "4,1300,1995,180000",
                    "5,1400,2000,200000",
                    "6,1500,2005,220000",
                    "7,1600,2010,240000",
                ],
            ),
            csv_text(
                "id,area,year,price",
                [
                    "1,900,1985,90000",
                    "2,1000,1990,110000",
                    "3,1100,1995,130000",
                    "4,1200,2000,150000",
                ],
            ),
            csv_text(
                "id,area,year,price",
                [
                    "1,700,1980,100000",
                    "2,800,1985,120000",
                    "3,900,1990,140000",
                    "4,1000,1995,160000",
                    "5,1100,2000,180000",
                    "6,1200,2005,200000",
                    "7,1300,2010,220000",
                    "8,1400,2015,240000",
                ],
            ),
            csv_text(
                "id,area,year,price",
                [
                    "1,600,1990,75000",
                    "2,800,2000,100000",
                    "3,1000,2010,125000",
                ],
            ),
        ],
        solve_ml_overview,
        "ex2",
    )
    add_task(
        "kl-ml",
        "Прогноз средним значением",
        "По мотивам Kaggle Learn: Intro to Machine Learning.\n\n"
        "В таблице только цены. Постройте простейший прогноз: для каждой "
        "строки предсказывайте среднее значение `price` по всей таблице. "
        "Посчитайте среднюю абсолютную ошибку (MAE) и выведите её с двумя "
        "знаками после запятой.",
        f"CSV-таблица с заголовком `id,price`. {READ_CSV}",
        "Одно число с двумя знаками после запятой — MAE прогноза.",
        [
            csv_text("id,price", ["1,100", "2,200", "3,300", "4,400", "5,500"]),
            csv_text("id,price", ["1,50", "2,70", "3,90", "4,110"]),
            csv_text("id,price", ["1,10", "2,20", "3,20", "4,20", "5,70"]),
            csv_text("id,price", ["1,5", "2,15", "3,25", "4,35", "5,45", "6,55"]),
            csv_text(
                "id,price",
                ["1,100", "2,120", "3,140", "4,160", "5,180", "6,200", "7,220"],
            ),
            csv_text("id,price", ["1,7", "2,14", "3,21", "4,28"]),
        ],
        solve_ml_mean_mae,
        "ex3",
    )
    add_task(
        "kl-ml",
        "Ошибка на отложенной выборке",
        "По мотивам Kaggle Learn: Intro to Machine Learning.\n\n"
        "В таблице цены. Разделите строки по порядку: первые `int(0.7 * n)` "
        "строк — обучающая часть (округление вниз), остальные — проверочная. "
        "Прогноз для каждой проверочной строки — среднее `price` по обучающей "
        "части. Посчитайте RMSE на проверочной части: корень из среднего "
        "квадрата ошибки. Выведите RMSE с двумя знаками после запятой.",
        f"CSV-таблица с заголовком `id,price`; порядок строк фиксирован. {READ_CSV}",
        "Одно число с двумя знаками после запятой — RMSE на проверочной части.",
        [
            csv_text(
                "id,price",
                [
                    "1,100",
                    "2,120",
                    "3,140",
                    "4,160",
                    "5,180",
                    "6,200",
                    "7,220",
                    "8,240",
                    "9,260",
                    "10,280",
                ],
            ),
            csv_text(
                "id,price",
                [
                    "1,100",
                    "2,110",
                    "3,120",
                    "4,130",
                    "5,140",
                    "6,150",
                    "7,160",
                    "8,170",
                    "9,180",
                    "10,190",
                    "11,200",
                    "12,210",
                ],
            ),
            csv_text(
                "id,price",
                ["1,80", "2,90", "3,100", "4,110", "5,120", "6,130", "7,140", "8,150"],
            ),
            csv_text(
                "id,price",
                [
                    "1,50",
                    "2,60",
                    "3,70",
                    "4,80",
                    "5,90",
                    "6,100",
                    "7,110",
                    "8,120",
                    "9,130",
                ],
            ),
            csv_text(
                "id,price",
                ["1,200", "2,220", "3,240", "4,260", "5,280", "6,300", "7,320"],
            ),
            csv_text(
                "id,price",
                [
                    "1,10",
                    "2,20",
                    "3,30",
                    "4,40",
                    "5,50",
                    "6,60",
                    "7,70",
                    "8,80",
                    "9,90",
                    "10,100",
                    "11,110",
                ],
            ),
        ],
        solve_ml_holdout_rmse,
        "ex4",
    )
    add_task(
        "kl-ml",
        "Точность мажоритарного класса",
        "По мотивам Kaggle Learn: Intro to Machine Learning.\n\n"
        "В таблице сигналы и бинарные метки `label` (0 или 1). Постройте "
        "мажоритарный классификатор: он всегда предсказывает метку, которая "
        "чаще встречается в таблице. Посчитайте долю правильных ответов "
        "(accuracy) и выведите её с двумя знаками, от 0 до 1.",
        f"CSV-таблица с заголовком `id,signal,label`; label равен 0 или 1. {READ_CSV}",
        "Одно число от 0 до 1 с двумя знаками после запятой — accuracy.",
        [
            csv_text(
                "id,signal,label",
                [
                    "1,0.12,1",
                    "2,0.08,0",
                    "3,0.15,1",
                    "4,0.11,1",
                    "5,0.05,0",
                    "6,0.13,1",
                    "7,0.07,0",
                    "8,0.14,1",
                    "9,0.06,0",
                    "10,0.16,1",
                ],
            ),
            csv_text(
                "id,signal,label",
                ["1,0.10,0", "2,0.20,0", "3,0.30,1", "4,0.40,0", "5,0.50,1"],
            ),
            csv_text(
                "id,signal,label",
                [
                    "1,0.11,1",
                    "2,0.12,1",
                    "3,0.13,1",
                    "4,0.14,1",
                    "5,0.15,0",
                    "6,0.16,0",
                    "7,0.17,0",
                    "8,0.18,1",
                    "9,0.19,0",
                ],
            ),
            csv_text(
                "id,signal,label",
                [
                    "1,0.10,0",
                    "2,0.20,0",
                    "3,0.30,1",
                    "4,0.40,0",
                    "5,0.50,1",
                    "6,0.60,0",
                    "7,0.70,0",
                    "8,0.80,0",
                ],
            ),
            csv_text(
                "id,signal,label",
                [
                    "1,0.11,1",
                    "2,0.12,0",
                    "3,0.13,1",
                    "4,0.14,1",
                    "5,0.15,1",
                    "6,0.16,0",
                    "7,0.17,1",
                    "8,0.18,1",
                    "9,0.19,0",
                    "10,0.20,1",
                ],
            ),
            csv_text(
                "id,signal,label",
                ["1,0.10,0", "2,0.20,1", "3,0.30,0", "4,0.40,1", "5,0.50,0", "6,0.60,0"],
            ),
        ],
        solve_ml_majority,
        "ex5",
    )
    add_task(
        "kl-ml",
        "Средняя цена по району",
        "По мотивам Kaggle Learn: Intro to Machine Learning.\n\n"
        "В таблице дома, их районы и цены. Для каждого дома прогноз — средняя "
        "цена домов в его районе (по всей таблице). Посчитайте MAE такого "
        "прогноза и выведите её с двумя знаками после запятой.",
        f"CSV-таблица с заголовком `id,neighborhood,price`. {READ_CSV}",
        "Одно число с двумя знаками после запятой — MAE прогноза по районам.",
        [
            csv_text(
                "id,neighborhood,price",
                [
                    "1,North,100",
                    "2,North,120",
                    "3,South,200",
                    "4,South,220",
                    "5,East,300",
                    "6,East,320",
                ],
            ),
            csv_text(
                "id,neighborhood,price",
                [
                    "1,North,150",
                    "2,North,170",
                    "3,North,190",
                    "4,South,220",
                    "5,South,240",
                    "6,East,300",
                    "7,East,320",
                    "8,East,340",
                ],
            ),
            csv_text(
                "id,neighborhood,price",
                [
                    "1,West,90",
                    "2,West,110",
                    "3,Central,150",
                    "4,Central,170",
                    "5,East,210",
                    "6,East,230",
                ],
            ),
            csv_text(
                "id,neighborhood,price",
                [
                    "1,North,100",
                    "2,North,130",
                    "3,North,160",
                    "4,South,200",
                    "5,South,230",
                    "6,South,260",
                    "7,East,300",
                    "8,East,330",
                    "9,East,360",
                ],
            ),
            csv_text(
                "id,neighborhood,price",
                [
                    "1,A,50",
                    "2,A,70",
                    "3,B,100",
                    "4,B,120",
                    "5,B,140",
                    "6,C,180",
                    "7,C,200",
                    "8,C,220",
                ],
            ),
            csv_text(
                "id,neighborhood,price",
                [
                    "1,North,400",
                    "2,North,420",
                    "3,North,440",
                    "4,North,460",
                    "5,South,500",
                    "6,South,520",
                    "7,South,540",
                    "8,East,600",
                    "9,East,620",
                    "10,East,640",
                ],
            ),
        ],
        solve_ml_neighborhood_mae,
        "ex6",
    )


def build_ml_intermediate() -> None:
    add_task(
        "kl-ml-intermediate",
        "Пропуски по строкам и столбцам",
        "По мотивам Kaggle Learn: Intermediate Machine Learning.\n\n"
        "В таблице есть пропуски. Посчитайте, сколько столбцов содержат хотя "
        "бы один пропуск и сколько строк содержат хотя бы один пропуск. "
        "Выведите сначала число столбцов, затем число строк через пробел.",
        f"CSV-таблица с заголовком `id,area,year,price`; пустая ячейка означает "
        f"пропуск. {READ_CSV}",
        "Два целых числа через пробел: столбцов с пропусками и строк с "
        "пропусками.",
        [
            csv_text(
                "id,area,year,price",
                [
                    "1,1200,1990,200000",
                    "2,,1995,240000",
                    "3,1800,2000,280000",
                    "4,2100,,320000",
                    "5,,2010,360000",
                    "6,2400,2015,",
                ],
            ),
            csv_text(
                "id,area,year,price",
                [
                    "1,1000,1980,150000",
                    "2,1100,1985,160000",
                    "3,,1990,170000",
                    "4,1300,,180000",
                    "5,1400,2000,190000",
                    "6,,2005,200000",
                    "7,1600,2010,",
                    "8,1700,2015,210000",
                ],
            ),
            csv_text(
                "id,area,year,price",
                [
                    "1,,1990,100000",
                    "2,1200,1995,120000",
                    "3,1300,,140000",
                    "4,1400,2005,160000",
                    "5,1500,2010,180000",
                ],
            ),
            csv_text(
                "id,area,year,price",
                [
                    "1,900,1980,90000",
                    "2,1000,1985,100000",
                    "3,1100,1990,110000",
                    "4,1200,1995,120000",
                    "5,1300,2000,130000",
                    "6,1400,2005,140000",
                    "7,1500,2010,150000",
                ],
            ),
            csv_text(
                "id,area,year,price",
                [
                    "1,700,,80000",
                    "2,800,1990,90000",
                    "3,,1995,100000",
                    "4,1000,2000,110000",
                    "5,1100,,120000",
                    "6,1200,2010,",
                ],
            ),
            csv_text(
                "id,area,year,price",
                [
                    "1,1300,1980,130000",
                    "2,1400,1985,140000",
                    "3,1500,1990,150000",
                    "4,1600,1995,160000",
                    "5,1700,2000,170000",
                    "6,1800,2005,180000",
                    "7,1900,2010,190000",
                    "8,,2015,200000",
                ],
            ),
        ],
        solve_mli_missing_axes,
        "ex2",
    )
    add_task(
        "kl-ml-intermediate",
        "Заполнение средним",
        "По мотивам Kaggle Learn: Intermediate Machine Learning.\n\n"
        "В столбце `area` есть пропуски. Посчитайте их количество. Заполните "
        "пропуски средним значением `area`, вычисленным по непустым ячейкам. "
        "Выведите количество пропусков и это среднее с двумя знаками через "
        "пробел.",
        f"CSV-таблица с заголовком `id,area,price`; пустая area означает "
        f"пропуск. {READ_CSV}",
        "Два числа через пробел: количество пропусков и среднее area "
        "(два знака после запятой).",
        [
            csv_text(
                "id,area,price",
                [
                    "1,100,200000",
                    "2,120,220000",
                    "3,,240000",
                    "4,140,260000",
                    "5,160,280000",
                    "6,,300000",
                ],
            ),
            csv_text(
                "id,area,price",
                [
                    "1,80,150000",
                    "2,,160000",
                    "3,100,170000",
                    "4,120,180000",
                    "5,,190000",
                ],
            ),
            csv_text(
                "id,area,price",
                [
                    "1,50,100000",
                    "2,60,110000",
                    "3,70,120000",
                    "4,,130000",
                    "5,90,140000",
                    "6,100,150000",
                    "7,,160000",
                ],
            ),
            csv_text(
                "id,area,price",
                ["1,200,300000", "2,220,320000", "3,240,340000", "4,260,360000"],
            ),
            csv_text(
                "id,area,price",
                [
                    "1,30,90000",
                    "2,,100000",
                    "3,50,110000",
                    "4,60,120000",
                    "5,,130000",
                    "6,80,140000",
                    "7,90,150000",
                    "8,,160000",
                ],
            ),
            csv_text(
                "id,area,price",
                [
                    "1,150,250000",
                    "2,170,270000",
                    "3,190,290000",
                    "4,,310000",
                    "5,230,330000",
                    "6,250,350000",
                ],
            ),
        ],
        solve_mli_impute_mean,
        "ex2",
    )
    add_task(
        "kl-ml-intermediate",
        "Порядковое кодирование",
        "По мотивам Kaggle Learn: Intermediate Machine Learning.\n\n"
        "В столбце `city` категории. Отсортируйте уникальные названия по "
        "алфавиту и присвойте им номера с 0 по порядку. Замените каждое "
        "название его номером и выведите номера для всех строк в исходном "
        "порядке через пробел.",
        f"CSV-таблица с заголовком `id,city,price`. {READ_CSV}",
        "Столько целых чисел, сколько строк, через пробел — коды городов.",
        [
            csv_text(
                "id,city,price",
                ["1,Moscow,200000", "2,Kazan,150000", "3,Moscow,220000", "4,Omsk,180000"],
            ),
            csv_text(
                "id,city,price",
                [
                    "1,Samara,180000",
                    "2,Kazan,160000",
                    "3,Samara,190000",
                    "4,Ufa,170000",
                    "5,Kazan,155000",
                    "6,Omsk,165000",
                ],
            ),
            csv_text(
                "id,city,price",
                [
                    "1,Tula,140000",
                    "2,Moscow,210000",
                    "3,Tula,145000",
                    "4,Orel,130000",
                    "5,Moscow,215000",
                ],
            ),
            csv_text(
                "id,city,price",
                [
                    "1,Perm,170000",
                    "2,Kazan,160000",
                    "3,Perm,175000",
                    "4,Ufa,180000",
                    "5,Orel,150000",
                    "6,Kazan,165000",
                    "7,Ufa,185000",
                ],
            ),
            csv_text(
                "id,city,price",
                ["1,Sochi,250000", "2,Sochi,255000", "3,Moscow,230000"],
            ),
            csv_text(
                "id,city,price",
                [
                    "1,Omsk,160000",
                    "2,Tula,150000",
                    "3,Omsk,165000",
                    "4,Kazan,155000",
                    "5,Ufa,175000",
                    "6,Tula,152000",
                    "7,Kazan,158000",
                    "8,Ufa,180000",
                ],
            ),
        ],
        solve_mli_ordinal,
        "ex3",
    )
    add_task(
        "kl-ml-intermediate",
        "Среднее по фолдам",
        "По мотивам Kaggle Learn: Intermediate Machine Learning.\n\n"
        "В таблице результаты кросс-валидации: номер фолда и MAE на нём. "
        "Найдите среднее MAE по всем фолдам и номер фолда с минимальным MAE. "
        "Выведите среднее с двумя знаками, затем номер фолда, через пробел.",
        f"CSV-таблица с заголовком `fold,mae`. {READ_CSV}",
        "Два числа через пробел: среднее MAE (два знака) и номер лучшего "
        "фолда.",
        [
            csv_text("fold,mae", ["1,120", "2,110", "3,100"]),
            csv_text("fold,mae", ["1,90", "2,95", "3,85", "4,100", "5,92"]),
            csv_text("fold,mae", ["1,80", "2,70", "3,75", "4,65"]),
            csv_text("fold,mae", ["1,200", "2,210", "3,190"]),
            csv_text("fold,mae", ["1,150", "2,145", "3,160", "4,140", "5,155"]),
            csv_text("fold,mae", ["1,100", "2,120", "3,110", "4,90"]),
        ],
        solve_mli_folds,
        "ex5",
    )
    add_task(
        "kl-ml-intermediate",
        "Признак с сильной корреляцией",
        "По мотивам Kaggle Learn: Intermediate Machine Learning.\n\n"
        "В таблице цена дома и несколько признаков. Для каждого признака, "
        "кроме `id` и `price`, посчитайте коэффициент корреляции Пирсона с "
        "`price`. Найдите признак с наибольшим модулем корреляции и выведите "
        "его имя. Такой признак может быть источником утечки данных.",
        f"CSV-таблица с заголовком из столбцов `id`, `area`, `age`, одного "
        f"ценового признака и `price`; имя ценового признака указано в "
        f"заголовке. {READ_CSV}",
        "Одно имя столбца — признак с максимальным модулем корреляции с price.",
        [
            csv_text(
                "id,area,age,neighborhood_price,price",
                [
                    "1,1200,30,80,240",
                    "2,1300,25,90,268",
                    "3,1100,40,100,302",
                    "4,1500,20,110,330",
                    "5,1400,35,120,362",
                    "6,1600,15,130,390",
                ],
            ),
            csv_text(
                "id,area,age,local_price_index,price",
                [
                    "1,900,50,60,180",
                    "2,1000,45,70,212",
                    "3,1200,35,80,238",
                    "4,1100,40,90,272",
                    "5,1400,25,100,300",
                    "6,1300,30,110,332",
                    "7,1500,20,120,360",
                ],
            ),
            csv_text(
                "id,area,age,district_price,price",
                [
                    "1,800,60,50,150",
                    "2,950,55,60,182",
                    "3,1050,45,70,208",
                    "4,1250,40,80,242",
                    "5,1150,50,90,270",
                    "6,1350,30,100,300",
                    "7,1450,25,110,332",
                ],
            ),
            csv_text(
                "id,area,age,zip_median_price,price",
                [
                    "1,2000,10,150,450",
                    "2,1800,15,140,422",
                    "3,2200,5,160,480",
                    "4,1900,12,155,465",
                    "5,2100,8,145,435",
                    "6,2300,3,165,495",
                ],
            ),
            csv_text(
                "id,area,age,block_price,price",
                [
                    "1,600,40,40,120",
                    "2,700,35,50,158",
                    "3,650,45,60,182",
                    "4,800,25,70,208",
                    "5,750,30,80,242",
                    "6,900,20,90,270",
                    "7,850,22,100,300",
                ],
            ),
            csv_text(
                "id,area,age,area_price_index,price",
                [
                    "1,1000,20,100,300",
                    "2,1100,18,110,332",
                    "3,900,25,120,362",
                    "4,1300,15,130,390",
                    "5,1200,22,140,422",
                    "6,1400,10,150,450",
                    "7,1500,8,160,480",
                    "8,1350,12,170,510",
                ],
            ),
        ],
        solve_mli_correlation,
        "ex7",
    )


# ---------------------------------------------------------------------------
# Validation and output
# ---------------------------------------------------------------------------


def validate_specs() -> None:
    if len(SPECS) != 25:
        raise AssertionError(f"expected 25 tasks, got {len(SPECS)}")

    block_order: list[str] = []
    for spec in SPECS:
        if not block_order or block_order[-1] != spec["block"]:
            block_order.append(spec["block"])
    if block_order != list(BLOCKS):
        raise AssertionError(f"unexpected block order: {block_order}")

    for block, meta in BLOCKS.items():
        block_specs = [spec for spec in SPECS if spec["block"] == block]
        if len(block_specs) != 5:
            raise AssertionError(f"{block}: expected 5 tasks, got {len(block_specs)}")
        if [spec["number"] for spec in block_specs] != [1, 2, 3, 4, 5]:
            raise AssertionError(f"{block}: task numbers must be 1..5")
        if [spec["code"] for spec in block_specs] != [
            f"{meta['code']}-{number}" for number in range(1, 6)
        ]:
            raise AssertionError(f"{block}: wrong task codes")
        if any(spec["block_title"] != meta["title"] for spec in block_specs):
            raise AssertionError(f"{block}: wrong block_title")
        if any(spec["course"] != meta["course"] for spec in block_specs):
            raise AssertionError(f"{block}: wrong course")
        if any(spec["source_url"] != meta["source_url"] for spec in block_specs):
            raise AssertionError(f"{block}: wrong source_url")

    for spec in SPECS:
        task_id = spec["id"]
        if tuple(spec) != TASK_KEYS:
            raise AssertionError(f"{task_id}: unexpected keys {tuple(spec)}")
        if spec["id"] != f"{spec['block']}-{spec['number']:02d}":
            raise AssertionError(f"{task_id}: id does not match block/number")
        if not spec["statement"].startswith(
            f"По мотивам Kaggle Learn: {spec['course']}."
        ):
            raise AssertionError(f"{task_id}: bad statement prefix")
        if spec["sample_input"] != spec["tests"][0]["input"]:
            raise AssertionError(f"{task_id}: sample input differs from first test")
        if spec["sample_output"] != spec["tests"][0]["output"]:
            raise AssertionError(f"{task_id}: sample output differs from first test")
        if not spec["sample_input"] or not spec["sample_output"]:
            raise AssertionError(f"{task_id}: empty sample")
        if spec["sample_output"] != SOLVERS[task_id](spec["sample_input"]).strip("\n"):
            raise AssertionError(f"{task_id}: sample output mismatch")
        if len(spec["tests"]) != TESTS_PER_TASK:
            raise AssertionError(f"{task_id}: expected {TESTS_PER_TASK} tests")
        seen: set[str] = set()
        for case in spec["tests"]:
            if tuple(case) != TEST_KEYS:
                raise AssertionError(f"{task_id}: unexpected test keys {tuple(case)}")
            if not case["input"] or not case["output"]:
                raise AssertionError(f"{task_id}: empty test input or output")
            if not case["input"].isascii():
                raise AssertionError(f"{task_id}: test input must be ASCII")
            if not case["output"].isascii():
                raise AssertionError(f"{task_id}: test output must be ASCII")
            if case["input"] in seen:
                raise AssertionError(f"{task_id}: duplicate test input")
            seen.add(case["input"])
            expected = SOLVERS[task_id](case["input"]).strip("\n")
            if case["output"] != expected:
                raise AssertionError(
                    f"{task_id}: output mismatch for {case['input']!r}: "
                    f"{case['output']!r} != {expected!r}"
                )


def validate_file() -> None:
    data = json.loads(OUT.read_text(encoding="utf-8"))
    if not isinstance(data, list) or len(data) != 25:
        raise AssertionError("generated JSON must contain exactly 25 tasks")
    if any("exam" in spec for spec in data):
        raise AssertionError("generated JSON must not contain an exam key")

    for spec in data:
        task_id = spec["id"]
        if tuple(spec) != TASK_KEYS:
            raise AssertionError(f"{task_id}: key order/content changed in JSON")
        if spec["sample_input"] != spec["tests"][0]["input"]:
            raise AssertionError(f"{task_id}: sample input changed after reload")
        if spec["sample_output"] != spec["tests"][0]["output"]:
            raise AssertionError(f"{task_id}: sample output changed after reload")
        if spec["sample_output"] != SOLVERS[task_id](spec["sample_input"]).strip("\n"):
            raise AssertionError(f"{task_id}: sample output mismatch after reload")
        for case in spec["tests"]:
            if case["output"] != SOLVERS[task_id](case["input"]).strip("\n"):
                raise AssertionError(f"{task_id}: output mismatch after reload")


def print_summary() -> None:
    print(f"wrote {OUT}")
    print(f"tasks: {len(SPECS)}")
    for block, meta in BLOCKS.items():
        count = sum(1 for spec in SPECS if spec["block"] == block)
        print(f"  {block} ({meta['title']}): {count}")
    print(f"tests: {sum(len(spec['tests']) for spec in SPECS)}")
    print("all samples and tests validated")


def main() -> None:
    build_pandas()
    build_cleaning()
    build_viz()
    build_ml()
    build_ml_intermediate()
    validate_specs()
    OUT.write_text(
        json.dumps(SPECS, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    validate_file()
    print_summary()


if __name__ == "__main__":
    main()
