"""Build and validate an offline Kaggle-Learn-style task pack (batch 3).

The generated ``tasks_kaggle_adapted_3.json`` contains only statements,
samples and expected outputs.  Reference solutions stay in this development
script and use nothing beyond pandas and the Python standard library.

Run from the repository root::

    uv run python app/content/build_kaggle_adapted_3.py
"""

from __future__ import annotations

import io
import json
import math
import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pandas as pd

OUT = Path(__file__).with_name("tasks_kaggle_adapted_3.json")

COURSES = {
    "kl-feature": (
        "Feature Engineering",
        "https://www.kaggle.com/learn/feature-engineering",
    ),
    "kl-explain": (
        "Machine Learning Explainability",
        "https://www.kaggle.com/learn/machine-learning-explainability",
    ),
    "kl-nlp": (
        "Natural Language Processing",
        "https://www.kaggle.com/learn/natural-language-processing",
    ),
    "kl-cv": (
        "Computer Vision",
        "https://www.kaggle.com/learn/computer-vision",
    ),
    "kl-dl": (
        "Intro to Deep Learning",
        "https://www.kaggle.com/learn/intro-to-deep-learning",
    ),
}

CODE_PREFIX = {
    "kl-feature": "KL-FE",
    "kl-explain": "KL-EX",
    "kl-nlp": "KL-NLP",
    "kl-cv": "KL-CV",
    "kl-dl": "KL-DL",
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


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def csv_text(header: str, rows: list[str]) -> str:
    return "\n".join([header, *rows])


def matrix_text(rows: list[list[int]]) -> str:
    return "\n".join(" ".join(str(value) for value in row) for row in rows)


def fmt(value: float, digits: int = 2) -> str:
    """Format a number, avoiding a misleading negative zero."""
    value = float(value)
    if abs(value) < 0.5 * 10 ** (-digits):
        value = 0.0
    return f"{value:.{digits}f}"


def frame(raw: str) -> pd.DataFrame:
    return pd.read_csv(io.StringIO(raw))


# ---------------------------------------------------------------------------
# Feature Engineering solvers
# ---------------------------------------------------------------------------


def solve_fe_price_per_m2(raw: str) -> str:
    df = frame(raw)
    return "\n".join(fmt(value) for value in df["price"] / df["area"])


def solve_fe_age_bins(raw: str) -> str:
    age = frame(raw)["age"].astype(int)
    counts = [
        int((age < 18).sum()),
        int(((age >= 18) & (age < 35)).sum()),
        int(((age >= 35) & (age < 55)).sum()),
        int((age >= 55).sum()),
    ]
    return " ".join(str(value) for value in counts)


def solve_fe_category_counts(raw: str) -> str:
    counts = frame(raw)["color"].value_counts()
    pairs = sorted(counts.items(), key=lambda item: (-int(item[1]), str(item[0])))
    return "\n".join(f"{name} {int(count)}" for name, count in pairs)


def solve_fe_target_encoding(raw: str) -> str:
    df = frame(raw)
    means = df.groupby("city")["target"].mean().sort_index()
    return "\n".join(f"{city} {fmt(value)}" for city, value in means.items())


def solve_fe_date_features(raw: str) -> str:
    df = frame(raw)
    dates = pd.to_datetime(df["date"], format="%Y-%m-%d")
    weekdays = dates.dt.day_of_week + 1
    weekends = (dates.dt.day_of_week >= 5).astype(int)
    return "\n".join(
        f"{int(day)} {int(weekend)}"
        for day, weekend in zip(weekdays, weekends)
    )


# ---------------------------------------------------------------------------
# Machine Learning Explainability solvers
# ---------------------------------------------------------------------------


def solve_ex_correlation(raw: str) -> str:
    df = frame(raw)
    x = df["x"].astype(float)
    y = df["y"].astype(float)
    centered_x = x - x.mean()
    centered_y = y - y.mean()
    denominator = math.sqrt(
        float((centered_x**2).sum()) * float((centered_y**2).sum())
    )
    return fmt(float((centered_x * centered_y).sum()) / denominator)


def solve_ex_drop_column_mse(raw: str) -> str:
    df = frame(raw)
    target = df["target"].astype(float)
    global_prediction = target.mean()
    base_mse = float(((target - global_prediction) ** 2).mean())
    group_prediction = df.groupby("group")["target"].transform("mean")
    grouped_mse = float(((target - group_prediction) ** 2).mean())
    return fmt(base_mse - grouped_mse)


def solve_ex_permutation_importance(raw: str) -> str:
    df = frame(raw)
    x1 = [float(value) for value in df["x1"]]
    x2 = [float(value) for value in df["x2"]]
    target = [float(value) for value in df["target"]]
    n = len(target)

    def mse(feature2: list[float]) -> float:
        errors = [
            target[i] - (2 * x1[i] + feature2[i]) for i in range(n)
        ]
        return sum(error * error for error in errors) / n

    base = mse(x2)
    permuted = mse(list(reversed(x2)))
    return fmt(permuted - base)


def solve_ex_partial_dependence(raw: str) -> str:
    df = frame(raw)
    mean_x2 = float(df["x2"].astype(float).mean())
    values = [2 * grid_value + 3 * mean_x2 + 1 for grid_value in range(5)]
    return " ".join(fmt(value) for value in values)


def solve_ex_shap_contributions(raw: str) -> str:
    df = frame(raw)
    x1 = [float(value) for value in df["x1"]]
    x2 = [float(value) for value in df["x2"]]
    mean_x1 = sum(x1) / len(x1)
    mean_x2 = sum(x2) / len(x2)
    base = 1 + 2 * mean_x1 + 3 * mean_x2
    contribution_x1 = 2 * (x1[-1] - mean_x1)
    contribution_x2 = 3 * (x2[-1] - mean_x2)
    prediction = 2 * x1[-1] + 3 * x2[-1] + 1
    return " ".join(
        fmt(value)
        for value in (base, contribution_x1, contribution_x2, prediction)
    )


# ---------------------------------------------------------------------------
# Natural Language Processing solvers
# ---------------------------------------------------------------------------

TOKEN_RE = re.compile(r"[a-z]+")


def tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def solve_nlp_token_count(raw: str) -> str:
    return str(len(tokens(raw)))


def solve_nlp_vocabulary(raw: str) -> str:
    return " ".join(sorted(set(tokens(raw))))


def solve_nlp_bag_of_words(raw: str) -> str:
    lines = raw.splitlines()
    vocabulary = [word.strip().lower() for word in lines[0].split(",")]
    text_tokens = tokens(lines[1])
    counts = Counter(text_tokens)
    return " ".join(str(counts[word]) for word in vocabulary)


def solve_nlp_cosine(raw: str) -> str:
    lines = raw.splitlines()
    first = Counter(tokens(lines[0]))
    second = Counter(tokens(lines[1]))
    dot = sum(first[word] * second[word] for word in first)
    norm_first = math.sqrt(sum(value * value for value in first.values()))
    norm_second = math.sqrt(sum(value * value for value in second.values()))
    return fmt(dot / (norm_first * norm_second))


def solve_nlp_top_words(raw: str) -> str:
    counts = Counter(tokens(raw))
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:3]
    return " ".join(f"{word}:{count}" for word, count in ranked)


# ---------------------------------------------------------------------------
# Computer Vision solvers
# ---------------------------------------------------------------------------


def parse_matrix(raw: str) -> list[list[int]]:
    return [
        [int(value) for value in line.split()]
        for line in raw.strip().splitlines()
    ]


def solve_cv_convolution(raw: str) -> str:
    image = parse_matrix(raw)
    kernel = ((0, -1, 0), (-1, 4, -1), (0, -1, 0))
    output: list[str] = []
    for row in range(3):
        line: list[str] = []
        for col in range(3):
            total = 0
            for kernel_row in range(3):
                for kernel_col in range(3):
                    total += (
                        image[row + kernel_row][col + kernel_col]
                        * kernel[kernel_row][kernel_col]
                    )
            line.append(str(total))
        output.append(" ".join(line))
    return "\n".join(output)


def solve_cv_max_pooling(raw: str) -> str:
    image = parse_matrix(raw)
    output = []
    for row in range(0, 4, 2):
        output.append(
            " ".join(
                str(max(
                    image[row][col],
                    image[row][col + 1],
                    image[row + 1][col],
                    image[row + 1][col + 1],
                ))
                for col in range(0, 4, 2)
            )
        )
    return "\n".join(output)


def solve_cv_relu_avg_pooling(raw: str) -> str:
    image = parse_matrix(raw)
    activated = [[max(0, value) for value in row] for row in image]
    output = []
    for row in range(0, 4, 2):
        output.append(
            " ".join(
                fmt(
                    (
                        activated[row][col]
                        + activated[row][col + 1]
                        + activated[row + 1][col]
                        + activated[row + 1][col + 1]
                    )
                    / 4
                )
                for col in range(0, 4, 2)
            )
        )
    return "\n".join(output)


def solve_cv_softmax(raw: str) -> str:
    logits = [float(value) for value in raw.split()]
    largest = max(logits)
    exponentials = [math.exp(value - largest) for value in logits]
    total = sum(exponentials)
    return " ".join(fmt(value / total) for value in exponentials)


def solve_cv_convolution_1d(raw: str) -> str:
    signal = [int(value) for value in raw.split()]
    kernel = (1, 0, -1)
    output = [
        sum(signal[index + offset] * kernel[offset] for offset in range(3))
        for index in range(len(signal) - 2)
    ]
    return " ".join(str(value) for value in output)


# ---------------------------------------------------------------------------
# Deep Learning solvers
# ---------------------------------------------------------------------------


def solve_dl_matrix_vector(raw: str) -> str:
    lines = [[int(value) for value in line.split()] for line in raw.splitlines()]
    vector = lines[0]
    weights = lines[1:3]
    return " ".join(
        str(sum(weight * value for weight, value in zip(row, vector)))
        for row in weights
    )


def solve_dl_relu(raw: str) -> str:
    values = [int(value) for value in raw.split()]
    return " ".join(str(max(0, value)) for value in values)


def solve_dl_neuron(raw: str) -> str:
    lines = raw.splitlines()
    weights = [float(value) for value in lines[0].split()]
    inputs = [float(value) for value in lines[1].split()]
    bias = float(lines[2])
    return fmt(max(0.0, sum(w * x for w, x in zip(weights, inputs)) + bias))


def solve_dl_mse(raw: str) -> str:
    lines = raw.splitlines()
    predictions = [float(value) for value in lines[0].split()]
    targets = [float(value) for value in lines[1].split()]
    error = sum(
        (prediction - target) ** 2
        for prediction, target in zip(predictions, targets)
    ) / len(targets)
    return fmt(error)


def solve_dl_gradient(raw: str) -> str:
    lines = raw.splitlines()
    parameters = [float(value) for value in lines[0].split()]
    weights, bias = parameters[0], parameters[1]
    inputs = [float(value) for value in lines[1].split()]
    targets = [float(value) for value in lines[2].split()]
    gradient = (
        2
        * sum(
            (weights * x + bias - y) * x
            for x, y in zip(inputs, targets)
        )
        / len(targets)
    )
    return fmt(gradient)


# ---------------------------------------------------------------------------
# Task specifications
# ---------------------------------------------------------------------------

PREFIX_FE = "По мотивам Kaggle Learn: Feature Engineering.\n\n"
PREFIX_EX = "По мотивам Kaggle Learn: Machine Learning Explainability.\n\n"
PREFIX_NLP = "По мотивам Kaggle Learn: Natural Language Processing.\n\n"
PREFIX_CV = "По мотивам Kaggle Learn: Computer Vision.\n\n"
PREFIX_DL = "По мотивам Kaggle Learn: Intro to Deep Learning.\n\n"

SPECS: list[dict] = [
    # ------------------------------------------------------------------
    # Feature Engineering
    # ------------------------------------------------------------------
    {
        "id": "kl-feature-01",
        "block": "kl-feature",
        "number": 1,
        "code": "KL-FE-1",
        "title": "Цена за квадратный метр",
        "statement": (
            f"{PREFIX_FE}Отношение двух числовых признаков — один из самых "
            "простых способов создать новый полезный признак. В таблице есть "
            "площадь квартиры и её цена. Для каждой строки вычислите цену "
            "одного квадратного метра как price / area."
        ),
        "input_format": (
            "CSV с заголовком area,price: целая площадь в квадратных метрах и "
            "целая цена. В таблице ровно 4 строки."
        ),
        "output_format": (
            "Четыре числа, по одному в строке: цена за квадратный метр для "
            "каждой строки, каждое с двумя знаками после запятой."
        ),
        "solver": solve_fe_price_per_m2,
        "lesson": "Creating Features",
        "inputs": [
            csv_text("area,price", [
                "50,5000000",
                "40,3600000",
                "60,7200000",
                "30,2400000",
            ]),
            csv_text("area,price", [
                "45,4950000",
                "55,6600000",
                "70,8750000",
                "80,9600000",
            ]),
            csv_text("area,price", [
                "32,2560000",
                "48,3840000",
                "64,5120000",
                "96,7680000",
            ]),
            csv_text("area,price", [
                "25,3000000",
                "35,4550000",
                "45,5850000",
                "55,7150000",
            ]),
            csv_text("area,price", [
                "100,15000000",
                "75,9000000",
                "50,5250000",
                "60,6900000",
            ]),
            csv_text("area,price", [
                "20,2400000",
                "30,3300000",
                "40,4800000",
                "50,5500000",
            ]),
        ],
    },
    {
        "id": "kl-feature-02",
        "block": "kl-feature",
        "number": 2,
        "code": "KL-FE-2",
        "title": "Возрастные группы",
        "statement": (
            f"{PREFIX_FE}Биннинг превращает числовой признак в несколько "
            "понятных интервалов. Разложите возраст по группам: child — "
            "строго меньше 18, young — от 18 до 34 включительно, adult — от "
            "35 до 54 включительно, senior — 55 и больше. Посчитайте размер "
            "каждой группы."
        ),
        "input_format": (
            "CSV с заголовком name,age: имя и целый возраст. В таблице от 3 "
            "до 6 строк."
        ),
        "output_format": (
            "Четыре целых числа через пробел: количества в группах child, "
            "young, adult, senior."
        ),
        "solver": solve_fe_age_bins,
        "lesson": "Creating Features",
        "inputs": [
            csv_text("name,age", [
                "Anna,12",
                "Boris,19",
                "Vera,35",
                "Gleb,54",
                "Dina,55",
                "Egor,70",
            ]),
            csv_text("name,age", [
                "A,17",
                "B,18",
                "C,34",
                "D,35",
                "E,54",
                "F,55",
            ]),
            csv_text("name,age", ["A,5", "B,10", "C,16"]),
            csv_text("name,age", ["A,60", "B,61", "C,80", "D,90"]),
            csv_text("name,age", ["A,18", "B,20", "C,30", "D,34"]),
            csv_text("name,age", ["A,35", "B,40", "C,50", "D,54"]),
        ],
    },
    {
        "id": "kl-feature-03",
        "block": "kl-feature",
        "number": 3,
        "code": "KL-FE-3",
        "title": "Частоты категорий",
        "statement": (
            f"{PREFIX_FE}Count encoding заменяет категорию числом её "
            "появлений в таблице. Посчитайте, сколько раз встречается каждый "
            "цвет, и выведите частоты от большей к меньшей."
        ),
        "input_format": (
            "CSV с заголовком color: одна категория в строке. В таблице от 3 "
            "до 6 строк."
        ),
        "output_format": (
            "Строки вида 'цвет количество'. Сначала идут большие частоты; при "
            "равенстве частот — цвета по алфавиту."
        ),
        "solver": solve_fe_category_counts,
        "lesson": "Clustering With K-Means",
        "inputs": [
            csv_text("color", ["red", "blue", "red", "green", "blue", "red"]),
            csv_text("color", ["blue", "blue", "green", "green", "red"]),
            csv_text("color", ["green", "green", "green"]),
            csv_text("color", [
                "red", "blue", "green", "yellow", "red", "blue",
            ]),
            csv_text("color", ["yellow", "yellow", "red"]),
            csv_text("color", [
                "black", "white", "black", "white", "black", "white",
            ]),
        ],
    },
    {
        "id": "kl-feature-04",
        "block": "kl-feature",
        "number": 4,
        "code": "KL-FE-4",
        "title": "Целевое кодирование",
        "statement": (
            f"{PREFIX_FE}Target encoding заменяет категорию средним значением "
            "цели внутри этой категории. Для каждого города вычислите среднее "
            "значение target по всем строкам этого города."
        ),
        "input_format": (
            "CSV с заголовком city,target: город и бинарная цель 0 или 1. В "
            "таблице от 4 до 6 строк."
        ),
        "output_format": (
            "Строки вида 'город среднее'; города идут по алфавиту, среднее — "
            "с двумя знаками после запятой."
        ),
        "solver": solve_fe_target_encoding,
        "lesson": "Target Encoding",
        "inputs": [
            csv_text("city,target", [
                "moscow,1",
                "kazan,0",
                "moscow,0",
                "kazan,1",
                "moscow,1",
                "kazan,0",
            ]),
            csv_text("city,target", [
                "sochi,0",
                "sochi,0",
                "sochi,0",
                "omsk,1",
                "omsk,1",
                "omsk,0",
            ]),
            csv_text("city,target", [
                "tula,1",
                "tula,1",
                "tula,1",
                "tula,1",
            ]),
            csv_text("city,target", [
                "perm,0",
                "perm,1",
                "perm,0",
                "perm,1",
                "ufa,0",
                "ufa,0",
            ]),
            csv_text("city,target", [
                "moscow,1",
                "kazan,1",
                "sochi,0",
                "moscow,0",
                "kazan,0",
                "sochi,0",
            ]),
            csv_text("city,target", [
                "omsk,0",
                "tula,1",
                "omsk,1",
                "tula,0",
                "omsk,1",
                "tula,0",
            ]),
        ],
    },
    {
        "id": "kl-feature-05",
        "block": "kl-feature",
        "number": 5,
        "code": "KL-FE-5",
        "title": "Признаки из даты",
        "statement": (
            f"{PREFIX_FE}Из даты можно извлечь календарные признаки. Для "
            "каждой даты определите номер дня недели (1 — понедельник, 7 — "
            "воскресенье) и признак выходного дня."
        ),
        "input_format": (
            "CSV с заголовком date,visits: дата в формате YYYY-MM-DD и целое "
            "число визитов. В таблице от 2 до 5 строк."
        ),
        "output_format": (
            "Для каждой строки два целых числа через пробел: номер дня недели "
            "и 1, если это суббота или воскресенье, иначе 0."
        ),
        "solver": solve_fe_date_features,
        "lesson": "Creating Features",
        "inputs": [
            csv_text("date,visits", [
                "2024-01-01,120",
                "2024-01-06,90",
                "2024-01-07,75",
                "2024-02-14,200",
            ]),
            csv_text("date,visits", [
                "2023-05-01,10",
                "2023-05-05,20",
                "2023-05-06,30",
            ]),
            csv_text("date,visits", [
                "2022-12-31,5",
                "2023-01-01,7",
            ]),
            csv_text("date,visits", [
                "2024-03-04,1",
                "2024-03-05,2",
                "2024-03-06,3",
                "2024-03-07,4",
                "2024-03-08,5",
            ]),
            csv_text("date,visits", [
                "2021-07-10,40",
                "2021-07-11,55",
                "2021-07-12,60",
            ]),
            csv_text("date,visits", [
                "2020-02-29,11",
                "2020-03-01,12",
                "2020-03-02,13",
                "2020-03-03,14",
            ]),
        ],
    },
    # ------------------------------------------------------------------
    # Machine Learning Explainability
    # ------------------------------------------------------------------
    {
        "id": "kl-explain-01",
        "block": "kl-explain",
        "number": 1,
        "code": "KL-EX-1",
        "title": "Корреляция как важность",
        "statement": (
            f"{PREFIX_EX}Коэффициент корреляции Пирсона измеряет линейную "
            "связь признака с целью. Для таблицы с признаком x и целью y "
            "вычислите r = sum((x - mean(x)) * (y - mean(y))) / "
            "sqrt(sum((x - mean(x))^2) * sum((y - mean(y))^2))."
        ),
        "input_format": (
            "CSV с заголовком x,y: 4 или 5 строк с целыми значениями. "
            "Дисперсии обоих столбцов не равны нулю."
        ),
        "output_format": "Одно число с двумя знаками после запятой.",
        "solver": solve_ex_correlation,
        "lesson": "Permutation Importance",
        "inputs": [
            csv_text("x,y", ["1,2", "2,4", "3,5", "4,4", "5,7"]),
            csv_text("x,y", ["1,1", "2,2", "3,3", "4,4"]),
            csv_text("x,y", ["1,5", "2,4", "3,3", "4,2", "5,1"]),
            csv_text("x,y", ["10,3", "20,7", "30,6", "40,9", "50,10"]),
            csv_text("x,y", ["2,8", "4,6", "6,7", "8,5", "10,4"]),
            csv_text("x,y", ["0,1", "1,1", "2,2", "3,3", "4,5"]),
        ],
    },
    {
        "id": "kl-explain-02",
        "block": "kl-explain",
        "number": 2,
        "code": "KL-EX-2",
        "title": "Важность через MSE",
        "statement": (
            f"{PREFIX_EX}Простая проверка полезности категориального признака "
            "— сравнить ошибку прогноза по общему среднему и по средним внутри "
            "групп. MSE = (1/n) * sum((target - prediction)^2). Выведите "
            "снижение MSE: MSE_global - MSE_group."
        ),
        "input_format": (
            "CSV с заголовком group,target: группа и целая цель. В таблице от "
            "4 до 6 строк, в каждой группе есть хотя бы одна строка."
        ),
        "output_format": (
            "Одно неотрицательное число с двумя знаками после запятой — "
            "снижение MSE."
        ),
        "solver": solve_ex_drop_column_mse,
        "lesson": "Permutation Importance",
        "inputs": [
            csv_text("group,target", [
                "a,10", "a,12", "b,20", "b,24",
            ]),
            csv_text("group,target", [
                "a,1", "a,2", "a,3", "b,2", "b,3", "b,4",
            ]),
            csv_text("group,target", [
                "x,0", "x,0", "y,10", "y,10",
            ]),
            csv_text("group,target", [
                "c,1", "c,3", "c,5", "d,2", "d,4", "d,6",
            ]),
            csv_text("group,target", [
                "m,10", "m,20", "n,15", "n,25", "o,18", "o,22",
            ]),
            csv_text("group,target", [
                "p,100", "p,102", "p,104",
                "q,101", "q,103", "q,105",
            ]),
        ],
    },
    {
        "id": "kl-explain-03",
        "block": "kl-explain",
        "number": 3,
        "code": "KL-EX-3",
        "title": "Перестановочная важность",
        "statement": (
            f"{PREFIX_EX}Permutation importance измеряет, насколько вырастет "
            "ошибка модели после перемешивания признака. Модель задана "
            "формулой pred = 2 * x1 + x2. Сначала посчитайте MSE на исходных "
            "данных, затем переставьте значения x2 в обратном порядке (строка "
            "1 меняется с последней и так далее) и снова посчитайте MSE. "
            "Выведите разность MSE_permuted - MSE_base."
        ),
        "input_format": (
            "CSV с заголовком x1,x2,target: ровно 4 строки с целыми числами."
        ),
        "output_format": (
            "Одно число с двумя знаками после запятой — рост ошибки после "
            "перестановки."
        ),
        "solver": solve_ex_permutation_importance,
        "lesson": "Permutation Importance",
        "inputs": [
            csv_text("x1,x2,target", [
                "1,1,3", "2,0,4", "3,1,7", "4,2,10",
            ]),
            csv_text("x1,x2,target", [
                "1,2,5", "2,3,7", "3,1,7", "4,2,10",
            ]),
            csv_text("x1,x2,target", [
                "1,3,5", "2,1,5", "3,4,10", "4,2,10",
            ]),
            csv_text("x1,x2,target", [
                "0,1,2", "1,2,5", "2,3,8", "3,4,11",
            ]),
            csv_text("x1,x2,target", [
                "2,0,4", "4,1,9", "6,2,14", "8,3,19",
            ]),
            csv_text("x1,x2,target", [
                "1,5,7", "2,2,7", "3,4,11", "4,1,10",
            ]),
        ],
    },
    {
        "id": "kl-explain-04",
        "block": "kl-explain",
        "number": 4,
        "code": "KL-EX-4",
        "title": "Частичная зависимость",
        "statement": (
            f"{PREFIX_EX}Partial dependence показывает, как меняется средний "
            "прогноз при фиксированном значении одного признака. Модель: "
            "pred = 2 * x1 + 3 * x2 + 1. Для каждого значения v из набора "
            "0, 1, 2, 3, 4 подставьте v вместо x1 во все строки, усредните "
            "прогноз и выведите пять значений PDP."
        ),
        "input_format": (
            "CSV с заголовком x1,x2: от 3 до 5 строк с целыми значениями."
        ),
        "output_format": (
            "Пять чисел через пробел с двумя знаками после запятой — значения "
            "PDP для v = 0, 1, 2, 3, 4."
        ),
        "solver": solve_ex_partial_dependence,
        "lesson": "Partial Plots",
        "inputs": [
            csv_text("x1,x2", ["1,2", "2,4", "3,5", "4,7"]),
            csv_text("x1,x2", ["0,0", "0,0", "0,0", "0,0"]),
            csv_text("x1,x2", ["1,1", "2,1", "3,1", "4,1"]),
            csv_text("x1,x2", ["2,3", "4,3", "6,3"]),
            csv_text("x1,x2", ["1,2", "3,2", "5,2", "7,2", "9,2"]),
            csv_text("x1,x2", ["0,5", "0,6", "0,7", "0,8"]),
        ],
    },
    {
        "id": "kl-explain-05",
        "block": "kl-explain",
        "number": 5,
        "code": "KL-EX-5",
        "title": "Вклады признаков",
        "statement": (
            f"{PREFIX_EX}Для линейной модели вклады признаков раскладываются "
            "точно. Модель: y = 2 * x1 + 3 * x2 + 1. База — средний прогноз "
            "base = 1 + 2 * mean(x1) + 3 * mean(x2). Вклад признака для "
            "последней строки: c_j = coefficient_j * (x_j - mean(x_j)). "
            "Проверьте, что base + c1 + c2 равно прогнозу для этой строки."
        ),
        "input_format": (
            "CSV с заголовком x1,x2: от 3 до 4 строк с целыми значениями."
        ),
        "output_format": (
            "Четыре числа через пробел: base, вклад x1, вклад x2 и прогноз для "
            "последней строки; каждое с двумя знаками после запятой."
        ),
        "solver": solve_ex_shap_contributions,
        "lesson": "SHAP Values",
        "inputs": [
            csv_text("x1,x2", ["1,2", "2,4", "3,5", "4,7"]),
            csv_text("x1,x2", ["0,0", "2,2", "4,4"]),
            csv_text("x1,x2", ["1,1", "1,1", "1,1"]),
            csv_text("x1,x2", ["2,1", "4,3", "6,5", "8,7"]),
            csv_text("x1,x2", ["3,5", "1,2", "4,1", "2,6"]),
            csv_text("x1,x2", ["0,10", "10,0", "5,5", "15,2"]),
        ],
    },
    # ------------------------------------------------------------------
    # Natural Language Processing
    # ------------------------------------------------------------------
    {
        "id": "kl-nlp-01",
        "block": "kl-nlp",
        "number": 1,
        "code": "KL-NLP-1",
        "title": "Токенизация текста",
        "statement": (
            f"{PREFIX_NLP}Токенизация — первый шаг обработки текста. "
            "Приведите строку к нижнему регистру и извлеките все токены: "
            "последовательности латинских букв. Знаки препинания и пробелы "
            "разделяют токены и в результат не входят. Посчитайте количество "
            "токенов."
        ),
        "input_format": "Одна непустая строка текста на английском языке.",
        "output_format": "Одно целое число — количество токенов.",
        "solver": solve_nlp_token_count,
        "lesson": "Text Classification",
        "inputs": [
            "Pandas makes data analysis simple.",
            "Hello, world! Hello again.",
            "One two three",
            "Data science; data cleaning, and data viz!",
            "Don't stop, won't stop!",
            "Machine learning, deep learning, and NLP.",
        ],
    },
    {
        "id": "kl-nlp-02",
        "block": "kl-nlp",
        "number": 2,
        "code": "KL-NLP-2",
        "title": "Словарь текста",
        "statement": (
            f"{PREFIX_NLP}Словарь текста — это множество уникальных токенов. "
            "Приведите строку к нижнему регистру, извлеките последовательности "
            "латинских букв, удалите повторы и отсортируйте слова по алфавиту."
        ),
        "input_format": "Одна непустая строка текста на английском языке.",
        "output_format": (
            "Уникальные слова в алфавитном порядке, разделённые одним пробелом."
        ),
        "solver": solve_nlp_vocabulary,
        "lesson": "Text Classification",
        "inputs": [
            "Pandas makes data analysis simple.",
            "Hello hello world",
            "One two three one two one",
            "Data science; data cleaning, and data viz!",
            "Don't stop, won't stop!",
            "apple banana apple cherry banana date",
        ],
    },
    {
        "id": "kl-nlp-03",
        "block": "kl-nlp",
        "number": 3,
        "code": "KL-NLP-3",
        "title": "Мешок слов",
        "statement": (
            f"{PREFIX_NLP}Bag of words представляет текст как вектор частот "
            "слов из фиксированного словаря. Первая строка содержит словарь "
            "через запятую, вторая — текст. Для каждого слова словаря "
            "посчитайте, сколько раз оно встречается в тексте."
        ),
        "input_format": (
            "Две непустые строки: словарь через запятую без пробелов и текст."
        ),
        "output_format": (
            "Целые числа через пробел в порядке слов словаря."
        ),
        "solver": solve_nlp_bag_of_words,
        "lesson": "Text Classification",
        "inputs": [
            "apple,banana,cherry\nApple banana apple and cherry.",
            "red,green,blue\nred red green",
            "one,two,three\none two three two",
            "tea,coffee,cake\nTea, coffee and cake with tea.",
            "data,science,model\ndata science makes a model.",
            "a,b,c\na b c a b a",
        ],
    },
    {
        "id": "kl-nlp-04",
        "block": "kl-nlp",
        "number": 4,
        "code": "KL-NLP-4",
        "title": "Косинусная близость",
        "statement": (
            f"{PREFIX_NLP}Косинусная близость сравнивает направления векторов "
            "слов. Постройте векторы частот слов для двух строк на общем "
            "словаре и вычислите cos = (A·B) / (|A| * |B|), где A·B — сумма "
            "произведений частот, а |A| — квадратный корень из суммы квадратов."
        ),
        "input_format": "Две непустые строки текста на английском языке.",
        "output_format": "Одно число с двумя знаками после запятой.",
        "solver": solve_nlp_cosine,
        "lesson": "Word Vectors",
        "inputs": [
            "pandas data analysis\npandas data science",
            "red apple\nred apple",
            "one two three\nfour five six",
            "machine learning is fun\nmachine learning is hard",
            "tea coffee tea\ntea cake",
            "data data science\ndata science science",
        ],
    },
    {
        "id": "kl-nlp-05",
        "block": "kl-nlp",
        "number": 5,
        "code": "KL-NLP-5",
        "title": "Самые частые слова",
        "statement": (
            f"{PREFIX_NLP}Частотный анализ помогает быстро понять тему "
            "текста. Приведите строку к нижнему регистру, извлеките латинские "
            "токены и найдите три самых частых слова. При равной частоте "
            "раньше идёт слово, которое меньше по алфавиту."
        ),
        "input_format": "Одна непустая строка текста на английском языке.",
        "output_format": (
            "Три пары вида слово:количество через пробел в порядке убывания "
            "частоты."
        ),
        "solver": solve_nlp_top_words,
        "lesson": "Text Classification",
        "inputs": [
            "tea tea coffee cake cake tea shop",
            "red blue red green blue red",
            "one two three four",
            "data science data model science data",
            "apple banana apple cherry banana apple date",
            "go go stop stop go now",
        ],
    },
    # ------------------------------------------------------------------
    # Computer Vision
    # ------------------------------------------------------------------
    {
        "id": "kl-cv-01",
        "block": "kl-cv",
        "number": 1,
        "code": "KL-CV-1",
        "title": "Свёртка и края",
        "statement": (
            f"{PREFIX_CV}Свёртка — основная операция свёрточной сети. "
            "Примените к изображению 5x5 ядро [[0, -1, 0], [-1, 4, -1], "
            "[0, -1, 0]] без дополнения (valid convolution). Для каждой "
            "позиции окна 3x3 результат равен сумме произведений пикселей на "
            "соответствующие веса ядра."
        ),
        "input_format": (
            "Пять строк по пять целых чисел от 0 до 9 — яркости пикселей."
        ),
        "output_format": (
            "Три строки по три целых числа через пробел — карта откликов. "
            "Значения могут быть отрицательными."
        ),
        "solver": solve_cv_convolution,
        "lesson": "Convolution and ReLU",
        "inputs": [
            matrix_text([
                [0, 0, 0, 0, 0],
                [0, 1, 1, 1, 0],
                [0, 1, 9, 1, 0],
                [0, 1, 1, 1, 0],
                [0, 0, 0, 0, 0],
            ]),
            matrix_text([
                [1, 2, 3, 4, 5],
                [5, 4, 3, 2, 1],
                [0, 1, 0, 1, 0],
                [2, 3, 4, 5, 6],
                [6, 5, 4, 3, 2],
            ]),
            matrix_text([
                [0, 1, 0, 1, 0],
                [1, 0, 1, 0, 1],
                [0, 1, 0, 1, 0],
                [1, 0, 1, 0, 1],
                [0, 1, 0, 1, 0],
            ]),
            matrix_text([
                [9, 9, 9, 9, 9],
                [9, 0, 0, 0, 9],
                [9, 0, 5, 0, 9],
                [9, 0, 0, 0, 9],
                [9, 9, 9, 9, 9],
            ]),
            matrix_text([
                [1, 1, 1, 1, 1],
                [1, 2, 2, 2, 1],
                [1, 2, 3, 2, 1],
                [1, 2, 2, 2, 1],
                [1, 1, 1, 1, 1],
            ]),
            matrix_text([
                [0, 0, 1, 0, 0],
                [0, 1, 1, 1, 0],
                [1, 1, 1, 1, 1],
                [0, 1, 1, 1, 0],
                [0, 0, 1, 0, 0],
            ]),
        ],
    },
    {
        "id": "kl-cv-02",
        "block": "kl-cv",
        "number": 2,
        "code": "KL-CV-2",
        "title": "Максимальный пулинг",
        "statement": (
            f"{PREFIX_CV}Max pooling уменьшает карту признаков и сохраняет "
            "самые сильные отклики. Разбейте изображение 4x4 на блоки 2x2 без "
            "перекрытия и замените каждый блок его максимальным значением."
        ),
        "input_format": (
            "Четыре строки по четыре целых числа — значения карты признаков."
        ),
        "output_format": (
            "Две строки по два целых числа через пробел — результат pooling."
        ),
        "solver": solve_cv_max_pooling,
        "lesson": "Maximum Pooling",
        "inputs": [
            matrix_text([
                [1, 2, 3, 4],
                [5, 6, 7, 8],
                [9, 10, 11, 12],
                [13, 14, 15, 16],
            ]),
            matrix_text([
                [5, 1, 2, 0],
                [3, 9, 4, 6],
                [7, 2, 8, 1],
                [0, 5, 3, 9],
            ]),
            matrix_text([
                [0, 0, 0, 0],
                [0, 0, 0, 0],
                [0, 0, 0, 0],
                [0, 0, 0, 0],
            ]),
            matrix_text([
                [9, 8, 7, 6],
                [5, 4, 3, 2],
                [1, 0, -1, -2],
                [-3, -4, -5, -6],
            ]),
            matrix_text([
                [1, 1, 1, 1],
                [2, 2, 2, 2],
                [3, 3, 3, 3],
                [4, 4, 4, 4],
            ]),
            matrix_text([
                [3, 1, 4, 1],
                [5, 9, 2, 6],
                [5, 3, 5, 8],
                [9, 7, 9, 3],
            ]),
        ],
    },
    {
        "id": "kl-cv-03",
        "block": "kl-cv",
        "number": 3,
        "code": "KL-CV-3",
        "title": "ReLU и средний пулинг",
        "statement": (
            f"{PREFIX_CV}После свёртки применяют ReLU, а затем pooling. "
            "Сначала замените каждый отрицательный элемент на 0 по формуле "
            "max(0, x). Затем разбейте матрицу 4x4 на блоки 2x2 без "
            "перекрытия и вычислите среднее арифметическое каждого блока."
        ),
        "input_format": (
            "Четыре строки по четыре целых числа; значения могут быть "
            "отрицательными."
        ),
        "output_format": (
            "Две строки по два числа через пробел с двумя знаками после "
            "запятой."
        ),
        "solver": solve_cv_relu_avg_pooling,
        "lesson": "Maximum Pooling",
        "inputs": [
            matrix_text([
                [-2, 0, 4, 2],
                [1, -1, 6, 2],
                [0, 3, -4, 8],
                [2, 2, 0, 0],
            ]),
            matrix_text([
                [1, 2, 3, 4],
                [5, 6, 7, 8],
                [9, 10, 11, 12],
                [13, 14, 15, 16],
            ]),
            matrix_text([
                [-5, -3, -2, -1],
                [-4, -6, -8, -7],
                [-9, -10, -12, -11],
                [-13, -15, -14, -16],
            ]),
            matrix_text([
                [1, -1, 1, -1],
                [-1, 1, -1, 1],
                [1, -1, 1, -1],
                [-1, 1, -1, 1],
            ]),
            matrix_text([
                [4, 4, 4, 4],
                [4, 4, 4, 4],
                [0, 0, 0, 0],
                [0, 0, 0, 0],
            ]),
            matrix_text([
                [0, 9, 0, 9],
                [9, 0, 9, 0],
                [1, 2, 3, 4],
                [5, 6, 7, 8],
            ]),
        ],
    },
    {
        "id": "kl-cv-04",
        "block": "kl-cv",
        "number": 4,
        "code": "KL-CV-4",
        "title": "Softmax для классификации",
        "statement": (
            f"{PREFIX_CV}Softmax превращает выходы классификатора в "
            "вероятности. Для трёх логитов x вычислите "
            "p_i = exp(x_i - max(x)) / sum(exp(x_j - max(x))). Вычитание "
            "максимума не меняет результат, но защищает от переполнения."
        ),
        "input_format": "Одна строка из трёх целых чисел — логиты.",
        "output_format": (
            "Три вероятности через пробел, каждая с двумя знаками после "
            "запятой."
        ),
        "solver": solve_cv_softmax,
        "lesson": "The Convolutional Classifier",
        "inputs": [
            "1 2 3",
            "0 0 0",
            "-1 0 1",
            "2 2 2",
            "5 1 -1",
            "10 0 0",
        ],
    },
    {
        "id": "kl-cv-05",
        "block": "kl-cv",
        "number": 5,
        "code": "KL-CV-5",
        "title": "Одномерная свёртка",
        "statement": (
            f"{PREFIX_CV}Свёртки работают и с одномерными сигналами. "
            "Примените ядро [1, 0, -1] к сигналу из шести чисел без дополнения. "
            "Для позиции i результат равен s[i] * 1 + s[i+1] * 0 + s[i+2] * "
            "(-1), то есть s[i] - s[i+2]."
        ),
        "input_format": "Одна строка из шести целых чисел — сигнал.",
        "output_format": (
            "Четыре целых числа через пробел — результат свёртки."
        ),
        "solver": solve_cv_convolution_1d,
        "lesson": "The Sliding Window",
        "inputs": [
            "1 2 3 4 5 6",
            "5 5 5 5 5 5",
            "1 3 2 5 4 7",
            "9 1 8 2 7 3",
            "2 4 6 8 10 12",
            "5 0 9 1 3 8",
        ],
    },
    # ------------------------------------------------------------------
    # Intro to Deep Learning
    # ------------------------------------------------------------------
    {
        "id": "kl-dl-01",
        "block": "kl-dl",
        "number": 1,
        "code": "KL-DL-1",
        "title": "Матричное умножение",
        "statement": (
            f"{PREFIX_DL}Полносвязный слой без смещения и активации — это "
            "умножение матрицы весов на вектор входов. Дана матрица весов 2x3 "
            "и вектор из трёх чисел. Вычислите два выхода: скалярное "
            "произведение каждой строки весов на вектор входов."
        ),
        "input_format": (
            "Три строки: три входа, затем две строки по три целых веса."
        ),
        "output_format": "Два целых числа через пробел — выходы слоя.",
        "solver": solve_dl_matrix_vector,
        "lesson": "A Single Neuron",
        "inputs": [
            "1 2 3\n1 0 0\n0 1 0",
            "2 3 4\n1 1 1\n2 0 1",
            "-1 2 -3\n1 1 1\n0 -2 1",
            "1 -1 2\n3 0 -1\n2 1 1",
            "5 1 2\n1 2 1\n2 1 0",
            "100 10 1\n0 0 0\n1 0 1",
        ],
    },
    {
        "id": "kl-dl-02",
        "block": "kl-dl",
        "number": 2,
        "code": "KL-DL-2",
        "title": "Активация ReLU",
        "statement": (
            f"{PREFIX_DL}ReLU — популярная нелинейная активация. Она "
            "оставляет положительные значения без изменений, а отрицательные "
            "заменяет нулём: f(x) = max(0, x). Примените ReLU к каждому числу "
            "строки."
        ),
        "input_format": "Одна строка из 3–7 целых чисел.",
        "output_format": (
            "Столько же целых чисел через пробел — значения после ReLU."
        ),
        "solver": solve_dl_relu,
        "lesson": "Deep Neural Networks",
        "inputs": [
            "1 -2 3 -4",
            "-5 -1 0",
            "0 0 0 0 0",
            "10 20 30",
            "-3 -2 -1 0 1 2 3",
            "5 -5 5 -5",
        ],
    },
    {
        "id": "kl-dl-03",
        "block": "kl-dl",
        "number": 3,
        "code": "KL-DL-3",
        "title": "Один нейрон",
        "statement": (
            f"{PREFIX_DL}Один нейрон с ReLU вычисляет "
            "y = max(0, w1*x1 + w2*x2 + w3*x3 + b). Даны три веса, три входа "
            "и смещение b. Выполните прямой проход."
        ),
        "input_format": (
            "Три строки: три веса, три входа и одно число — смещение."
        ),
        "output_format": "Одно число с двумя знаками после запятой.",
        "solver": solve_dl_neuron,
        "lesson": "A Single Neuron",
        "inputs": [
            "1 2 1\n2 1 3\n-2",
            "0 0 0\n5 6 7\n4",
            "1 -1 2\n3 2 1\n0",
            "2 3 -1\n1 1 1\n0.5",
            "1 1 1\n1 1 1\n-10",
            "0.5 1.5 -1\n4 2 3\n-1",
        ],
    },
    {
        "id": "kl-dl-04",
        "block": "kl-dl",
        "number": 4,
        "code": "KL-DL-4",
        "title": "Ошибка MSE",
        "statement": (
            f"{PREFIX_DL}Mean squared error — базовая функция потерь для "
            "регрессии: MSE = (1/n) * sum((prediction - target)^2). Даны "
            "предсказания модели и правильные ответы. Вычислите MSE."
        ),
        "input_format": (
            "Две строки по 3–4 числа: предсказания и целевые значения."
        ),
        "output_format": "Одно число с двумя знаками после запятой.",
        "solver": solve_dl_mse,
        "lesson": "Stochastic Gradient Descent",
        "inputs": [
            "1 2 3 4\n1 2 3 5",
            "2 4 6\n1 3 5",
            "0 0 0 0\n1 1 1 1",
            "1.5 2.5 3.5\n1 2 3",
            "10 20 30\n12 18 33",
            "0 5 10 15\n0 5 10 15",
        ],
    },
    {
        "id": "kl-dl-05",
        "block": "kl-dl",
        "number": 5,
        "code": "KL-DL-5",
        "title": "Градиент линейного нейрона",
        "statement": (
            f"{PREFIX_DL}Обучение нейрона начинается с градиента функции "
            "потерь. Для модели pred_i = w * x_i + b и потерь "
            "L = (1/n) * sum((pred_i - y_i)^2) градиент по весу равен "
            "dL/dw = (2/n) * sum((pred_i - y_i) * x_i). Вычислите dL/dw."
        ),
        "input_format": (
            "Три строки: w и b; значения x; значения y. В строках x и y от 2 "
            "до 4 чисел."
        ),
        "output_format": "Одно число с двумя знаками после запятой.",
        "solver": solve_dl_gradient,
        "lesson": "Stochastic Gradient Descent",
        "inputs": [
            "2 0\n1 2 3 4\n2 4 6 10",
            "1 0\n1 2 3\n1 2 3",
            "0 0\n1 2\n3 5",
            "1 1\n0 1 2\n1 2 3",
            "0.5 0\n2 4\n2 4",
            "2 1\n1 2 3\n6 9 12",
        ],
    },
]


# ---------------------------------------------------------------------------
# Build and validate
# ---------------------------------------------------------------------------


def build_tasks() -> list[dict]:
    tasks: list[dict] = []
    for spec in SPECS:
        block = spec["block"]
        course, source_url = COURSES[block]
        solver: Callable[[str], str] = spec["solver"]
        tests = [
            {"input": raw, "output": solver(raw)}
            for raw in spec["inputs"]
        ]
        tasks.append({
            "id": spec["id"],
            "block": block,
            "block_title": course,
            "number": spec["number"],
            "code": spec["code"],
            "title": spec["title"],
            "statement": spec["statement"],
            "input_format": spec["input_format"],
            "output_format": spec["output_format"],
            "sample_input": tests[0]["input"],
            "sample_output": tests[0]["output"],
            "tests": tests,
            "source_url": source_url,
            "course": course,
            "lesson": spec["lesson"],
        })
    return tasks


def validate_pack(tasks: list[dict]) -> None:
    errors: list[str] = []

    expected_ids = [
        f"{block}-{number:02d}"
        for block in COURSES
        for number in range(1, 6)
    ]
    actual_ids = [task.get("id") for task in tasks]
    if actual_ids != expected_ids:
        errors.append("task ids or their order do not match the expected list")

    specs_by_id = {spec["id"]: spec for spec in SPECS}
    seen_codes: set[str] = set()
    per_block = Counter()

    for task in tasks:
        task_id = task.get("id", "<missing>")
        if set(task) != set(TASK_KEYS) or tuple(task) != TASK_KEYS:
            errors.append(f"{task_id}: keys do not match the required schema")
            continue

        number = task["number"]
        block = task["block"]
        per_block[block] += 1
        spec = specs_by_id.get(task_id)
        if spec is None:
            errors.append(f"{task_id}: no reference specification")
            continue

        course, source_url = COURSES[block]
        if task["block_title"] != course:
            errors.append(f"{task_id}: wrong block_title")
        if task["course"] != course:
            errors.append(f"{task_id}: wrong course")
        if task["source_url"] != source_url:
            errors.append(f"{task_id}: wrong source_url")
        if task["lesson"] != spec["lesson"] or not task["lesson"]:
            errors.append(f"{task_id}: wrong lesson")
        if task["code"] != f"{CODE_PREFIX[block]}-{number}":
            errors.append(f"{task_id}: wrong code")
        if task["code"] in seen_codes:
            errors.append(f"{task_id}: duplicate code {task['code']}")
        seen_codes.add(task["code"])
        if number != int(task_id.rsplit("-", 1)[1]):
            errors.append(f"{task_id}: number does not match id")

        if not task["statement"].startswith(f"По мотивам Kaggle Learn: {course}."):
            errors.append(f"{task_id}: statement has the wrong preamble")
        for field in ("title", "statement", "input_format", "output_format"):
            if not task[field].strip():
                errors.append(f"{task_id}: empty {field}")
        if "exam" in task:
            errors.append(f"{task_id}: unexpected exam key")

        tests = task["tests"]
        if len(tests) != 6:
            errors.append(f"{task_id}: expected 6 tests, got {len(tests)}")
            continue
        if any(set(test) != set(TEST_KEYS) for test in tests):
            errors.append(f"{task_id}: test objects must have input/output only")
            continue

        inputs = [test["input"] for test in tests]
        if len(set(inputs)) != len(inputs):
            errors.append(f"{task_id}: duplicate test inputs")
        if task["sample_input"] != tests[0]["input"]:
            errors.append(f"{task_id}: sample_input is not tests[0]")
        if task["sample_output"] != tests[0]["output"]:
            errors.append(f"{task_id}: sample_output is not tests[0]")

        solver: Callable[[str], str] = spec["solver"]
        for index, test in enumerate(tests, start=1):
            raw = test["input"]
            expected = test["output"]
            if not raw.strip():
                errors.append(f"{task_id} case {index}: empty input")
            if not expected.strip():
                errors.append(f"{task_id} case {index}: empty output")
            if expected != expected.strip():
                errors.append(f"{task_id} case {index}: padded output")
            try:
                actual = solver(raw)
            except Exception as error:  # noqa: BLE001  # pragma: no cover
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

    if errors:
        raise SystemExit("Validation failed:\n" + "\n".join(errors))

    print(f"Validated {len(tasks)} tasks and "
          f"{sum(len(task['tests']) for task in tasks)} tests.")
    for block in COURSES:
        print(f"  {block}: {per_block[block]} tasks, "
              f"{per_block[block] * 6} tests - OK")
    print("Every sample and test output matches its reference solver.")


def main() -> None:
    tasks = build_tasks()
    validate_pack(tasks)
    OUT.write_text(
        json.dumps(tasks, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    reloaded = json.loads(OUT.read_text(encoding="utf-8"))
    if reloaded != tasks:
        raise SystemExit("Generated JSON differs from the validated task pack")
    print("Reloaded JSON matches the validated task pack.")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
