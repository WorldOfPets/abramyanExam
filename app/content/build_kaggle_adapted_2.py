"""Build and validate the offline Kaggle Learn adapted task pack.

The generated ``tasks_kaggle_adapted_2.json`` contains only statements,
samples and expected outputs. Reference solutions stay in this development
script.

Run from the repository root::

    uv run python app/content/build_kaggle_adapted_2.py

Students receive the raw input as a file-like object named ``dataset``
(``io.StringIO``). SQL tasks get a SQLite script and are solved with
``sqlite3``; the other courses get small inline CSV tables and are solved
with pandas or plain Python.
"""

from __future__ import annotations

import io
import json
import math
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

OUT = Path(__file__).with_name("tasks_kaggle_adapted_2.json")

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
EARTH_RADIUS_KM = 6371.0


@dataclass(frozen=True)
class Course:
    block: str
    title: str
    url: str
    prefix: str


COURSES = (
    Course("kl-sql", "Intro to SQL", "https://www.kaggle.com/learn/intro-to-sql", "KL-SQL"),
    Course(
        "kl-sql-advanced",
        "Advanced SQL",
        "https://www.kaggle.com/learn/advanced-sql",
        "KL-SQLA",
    ),
    Course(
        "kl-geo",
        "Geospatial Analysis",
        "https://www.kaggle.com/learn/geospatial-analysis",
        "KL-GEO",
    ),
    Course("kl-time", "Time Series", "https://www.kaggle.com/learn/time-series", "KL-TS"),
    Course(
        "kl-ethics",
        "Intro to AI Ethics",
        "https://www.kaggle.com/learn/intro-to-ai-ethics",
        "KL-ETH",
    ),
)
COURSE_BY_BLOCK = {course.block: course for course in COURSES}


# ---------------------------------------------------------------------------
# Input builders
# ---------------------------------------------------------------------------


def csv_text(header: str, rows: list[str]) -> str:
    """Build a small CSV document without quoting or newlines in fields."""
    return "\n".join([header, *rows])


def sql_rows(table: str, rows: list[tuple[object, ...]]) -> str:
    """Render one INSERT statement for a SQLite table."""

    def render(value: object) -> str:
        if value is None:
            return "NULL"
        if isinstance(value, str):
            return "'" + value.replace("'", "''") + "'"
        return str(value)

    body = ", ".join("(" + ", ".join(render(value) for value in row) + ")" for row in rows)
    return f"INSERT INTO {table} VALUES {body};"


def sql_cases(
    ddl: str,
    table: str,
    datasets: list[list[tuple[object, ...]]],
) -> list[str]:
    return [ddl + "\n" + sql_rows(table, rows) for rows in datasets]


def sql_cases_multi(
    ddl: str,
    datasets: list[list[tuple[str, list[tuple[object, ...]]]]],
) -> list[str]:
    cases = []
    for parts in datasets:
        lines = [ddl]
        for table, rows in parts:
            lines.append(sql_rows(table, rows))
        cases.append("\n".join(lines))
    return cases


# ---------------------------------------------------------------------------
# SQL reference solvers
# ---------------------------------------------------------------------------


def _sql_query(raw: str, query: str) -> list[tuple]:
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(raw)
        return conn.execute(query).fetchall()
    finally:
        conn.close()


AIR_QUALITY_DDL = "CREATE TABLE air_quality (city TEXT, pollutant TEXT, value INTEGER);"


def solve_sql_zero(raw: str) -> str:
    rows = _sql_query(raw, "SELECT COUNT(*) FROM air_quality WHERE value = 0;")
    return str(int(rows[0][0]))


COMMENTS_DDL = "CREATE TABLE comments (author TEXT, post_id INTEGER);"


def solve_sql_prolific(raw: str) -> str:
    rows = _sql_query(
        raw,
        "SELECT author, COUNT(*) AS posts FROM comments "
        "GROUP BY author HAVING COUNT(*) >= 3 "
        "ORDER BY posts DESC, author ASC;",
    )
    return "\n".join(f"{author}:{int(posts)}" for author, posts in rows)


PRODUCTS_DDL = "CREATE TABLE products (name TEXT, category TEXT, price INTEGER);"


def solve_sql_top_products(raw: str) -> str:
    rows = _sql_query(
        raw,
        "SELECT name FROM products ORDER BY price DESC, name ASC LIMIT 3;",
    )
    return "\n".join(name for (name,) in rows)


EDUCATION_DDL = (
    "CREATE TABLE education (country TEXT, year INTEGER, indicator TEXT, value REAL);"
)


def solve_sql_education(raw: str) -> str:
    rows = _sql_query(
        raw,
        "SELECT country, AVG(value) FROM education "
        "WHERE indicator = 'SE.XPD.TOTL.GD.ZS' AND year BETWEEN 2010 AND 2017 "
        "GROUP BY country ORDER BY AVG(value) DESC LIMIT 1;",
    )
    country, average = rows[0]
    return f"{country} {average:.2f}"


ORDERS_DDL = (
    "CREATE TABLE customers (id INTEGER, name TEXT, city TEXT);\n"
    "CREATE TABLE orders (id INTEGER, customer_id INTEGER, amount INTEGER, status TEXT);"
)


def solve_sql_paid_orders(raw: str) -> str:
    rows = _sql_query(
        raw,
        "SELECT c.name, SUM(o.amount) FROM customers AS c "
        "JOIN orders AS o ON o.customer_id = c.id "
        "WHERE o.status = 'paid' "
        "GROUP BY c.id, c.name HAVING SUM(o.amount) >= 100 "
        "ORDER BY SUM(o.amount) DESC, c.name ASC;",
    )
    return "\n".join(f"{name}:{int(total)}" for name, total in rows)


# ---------------------------------------------------------------------------
# Advanced SQL reference solvers
# ---------------------------------------------------------------------------


POSTS_DDL = (
    "CREATE TABLE posts (id INTEGER, post_type TEXT, creation_date TEXT, parent_id INTEGER);"
)


def solve_sqla_first_answer(raw: str) -> str:
    rows = _sql_query(
        raw,
        "SELECT p.id, (julianday(MIN(a.creation_date)) - julianday(p.creation_date)) * 24.0 "
        "FROM posts AS p JOIN posts AS a ON a.parent_id = p.id "
        "WHERE p.post_type = 'question' AND a.post_type = 'answer' "
        "GROUP BY p.id;",
    )
    hours = [row[1] for row in rows]
    return f"{sum(hours) / len(hours):.2f}"


RIDES_DDL = "CREATE TABLE rides (ride_id INTEGER, ride_date TEXT, distance_km INTEGER);"


def solve_sqla_cumulative(raw: str) -> str:
    rows = _sql_query(
        raw,
        "WITH daily AS ("
        "SELECT ride_date, SUM(distance_km) AS km FROM rides GROUP BY ride_date"
        ") "
        "SELECT ride_date, SUM(km) OVER (ORDER BY ride_date) FROM daily "
        "ORDER BY ride_date;",
    )
    return "\n".join(f"{day}:{int(total)}" for day, total in rows)


REPO_LANGUAGES_DDL = (
    "CREATE TABLE repo_languages (repo TEXT, language TEXT, bytes INTEGER);"
)


def solve_sqla_top_language(raw: str) -> str:
    rows = _sql_query(
        raw,
        "WITH ranked AS ("
        "SELECT repo, language, ROW_NUMBER() OVER ("
        "PARTITION BY repo ORDER BY bytes DESC, language ASC"
        ") AS rn FROM repo_languages"
        ") "
        "SELECT repo, language FROM ranked WHERE rn = 1 ORDER BY repo;",
    )
    return "\n".join(f"{repo}:{language}" for repo, language in rows)


TAXI_TRIPS_DDL = (
    "CREATE TABLE taxi_trips (taxi_id INTEGER, trip_id INTEGER, start_time TEXT);"
)


def solve_sqla_taxi_gap(raw: str) -> str:
    rows = _sql_query(
        raw,
        "WITH gaps AS ("
        "SELECT taxi_id, (julianday(start_time) - julianday("
        "LAG(start_time) OVER (PARTITION BY taxi_id ORDER BY start_time)"
        ")) * 24.0 * 60.0 AS minutes FROM taxi_trips"
        ") "
        "SELECT taxi_id, CAST(ROUND(MIN(minutes)) AS INTEGER) FROM gaps "
        "WHERE minutes IS NOT NULL GROUP BY taxi_id ORDER BY taxi_id;",
    )
    return "\n".join(f"{int(taxi_id)}:{int(minutes)}" for taxi_id, minutes in rows)


CATEGORY_PRODUCTS_DDL = (
    "CREATE TABLE products (id INTEGER, category TEXT, price INTEGER);"
)


def solve_sqla_best_category(raw: str) -> str:
    rows = _sql_query(
        raw,
        "SELECT category, AVG(price) FROM products "
        "GROUP BY category HAVING COUNT(*) >= 5 "
        "ORDER BY AVG(price) DESC LIMIT 1;",
    )
    category, average = rows[0]
    return f"{category}:{average:.2f}"


# ---------------------------------------------------------------------------
# Geospatial reference solvers
# ---------------------------------------------------------------------------


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = phi2 - phi1
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def solve_geo_distance(raw: str) -> str:
    row = pd.read_csv(io.StringIO(raw)).iloc[0]
    distance = haversine(
        float(row["from_lat"]),
        float(row["from_lon"]),
        float(row["to_lat"]),
        float(row["to_lon"]),
    )
    return f"{distance:.2f}"


def solve_geo_bounds(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    return (
        f"{df['lat'].min():.2f} {df['lat'].max():.2f} "
        f"{df['lon'].min():.2f} {df['lon'].max():.2f}"
    )


def solve_geo_nearest(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    best: tuple[float, str] | None = None
    for row in df.itertuples(index=False):
        distance = haversine(55.75, 37.62, float(row.lat), float(row.lon))
        if best is None or distance < best[0]:
            best = (distance, str(row.city))
    assert best is not None
    return f"{best[1]}:{best[0]:.2f}"


def solve_geo_bands(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    bands = (df["lat"] // 10 * 10).astype(int)
    counts = bands.value_counts().sort_index()
    return "\n".join(f"{int(band)}:{int(count)}" for band, count in counts.items())


def solve_geo_farthest(raw: str) -> str:
    rows = list(pd.read_csv(io.StringIO(raw)).itertuples(index=False))
    best: tuple[float, str, str] | None = None
    for index, first in enumerate(rows):
        for second in rows[index + 1 :]:
            distance = haversine(
                float(first.lat),
                float(first.lon),
                float(second.lat),
                float(second.lon),
            )
            if best is None or distance > best[0]:
                best = (distance, str(first.city), str(second.city))
    assert best is not None
    distance, first_name, second_name = best
    name1, name2 = sorted((first_name, second_name))
    return f"{name1} {name2} {distance:.2f}"


# ---------------------------------------------------------------------------
# Time series reference solvers
# ---------------------------------------------------------------------------


def solve_ts_naive(raw: str) -> str:
    values = pd.read_csv(io.StringIO(raw))["value"].tolist()
    errors = [abs(values[i] - values[i - 1]) for i in range(1, len(values))]
    return f"{sum(errors) / len(errors):.2f}"


def solve_ts_rolling(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    rolling = df["value"].rolling(3).mean()
    lines = [f"{df['date'][i]}:{rolling[i]:.2f}" for i in range(2, len(df))]
    return "\n".join(lines)


def solve_ts_slope(raw: str) -> str:
    values = [float(value) for value in pd.read_csv(io.StringIO(raw))["value"]]
    n = len(values)
    mean_t = (n + 1) / 2
    mean_y = sum(values) / n
    numerator = sum((t - mean_t) * (y - mean_y) for t, y in enumerate(values, start=1))
    denominator = sum((t - mean_t) ** 2 for t in range(1, n + 1))
    return f"{numerator / denominator:.2f}"


def solve_ts_month(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    df = df.assign(month=df["date"].str.slice(5, 7).astype(int))
    means = df.groupby("month")["value"].mean()
    best = means.idxmax()
    return f"{int(best)}:{means[best]:.2f}"


def solve_ts_seasonal(raw: str) -> str:
    values = pd.read_csv(io.StringIO(raw))["value"].tolist()
    errors = [abs(values[i] - values[i - 7]) for i in range(7, 14)]
    return f"{sum(errors) / len(errors):.2f}"


# ---------------------------------------------------------------------------
# AI ethics reference solvers
# ---------------------------------------------------------------------------


def _selection_rates(df: pd.DataFrame) -> pd.Series:
    selected = df["score"] >= 60
    return df.assign(selected=selected).groupby("group")["selected"].mean().sort_index()


def solve_ethics_selection(raw: str) -> str:
    rates = _selection_rates(pd.read_csv(io.StringIO(raw)))
    return "\n".join(f"{group}:{rate:.2f}" for group, rate in rates.items())


def solve_ethics_accuracy(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    correct = df["label"] == df["pred"]
    rates = df.assign(correct=correct).groupby("group")["correct"].mean().sort_index()
    return "\n".join(f"{group}:{rate:.2f}" for group, rate in rates.items())


def solve_ethics_tpr(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    positives = df[df["label"] == 1]
    rates = positives.groupby("group")["pred"].mean().sort_index()
    return "\n".join(f"{group}:{rate:.2f}" for group, rate in rates.items())


def solve_ethics_pr(raw: str) -> str:
    df = pd.read_csv(io.StringIO(raw))
    tp = int(((df["label"] == 1) & (df["pred"] == 1)).sum())
    fp = int(((df["label"] == 0) & (df["pred"] == 1)).sum())
    fn = int(((df["label"] == 1) & (df["pred"] == 0)).sum())
    precision = tp / (tp + fp)
    recall = tp / (tp + fn)
    return f"{precision:.2f} {recall:.2f}"


def solve_ethics_impact(raw: str) -> str:
    rates = _selection_rates(pd.read_csv(io.StringIO(raw)))
    return f"{rates.min() / rates.max():.2f}"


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
    cases: list[str],
    solver: Callable[[str], str],
) -> None:
    course = COURSE_BY_BLOCK[block]
    task_id = f"{block}-{number:02d}"
    if len(cases) != 6:
        raise ValueError(f"{task_id}: expected exactly 6 tests, got {len(cases)}")
    if len(set(cases)) != len(cases):
        raise ValueError(f"{task_id}: duplicate test inputs")

    tests = [
        {"input": case.strip("\n"), "output": solver(case).strip("\n")}
        for case in cases
    ]
    spec = {
        "id": task_id,
        "block": block,
        "block_title": course.title,
        "number": number,
        "code": f"{course.prefix}-{number}",
        "title": title,
        "statement": statement.strip(),
        "input_format": input_format.strip(),
        "output_format": output_format.strip(),
        "sample_input": tests[0]["input"],
        "sample_output": tests[0]["output"],
        "tests": tests,
        "source_url": course.url,
        "course": course.title,
        "lesson": f"ex_{number}",
    }
    SPECS.append(spec)
    SOLVERS[task_id] = solver


SQL_INPUT = "SQL-скрипт для SQLite (CREATE TABLE и INSERT); доступен как файловый объект `dataset`."
CSV_INPUT = "CSV-таблица с заголовком; доступна как файловый объект `dataset`."


def build_sql() -> None:
    add_task(
        "kl-sql",
        1,
        "Нулевые измерения",
        "По мотивам Kaggle Learn: Intro to SQL.\n\n"
        "В таблице `air_quality` собраны измерения загрязнения воздуха. "
        "Посчитайте, сколько измерений имеют значение ровно 0. "
        "Входной скрипт создаёт таблицу `air_quality(city TEXT, pollutant TEXT, value INTEGER)` "
        "и заполняет её. Подключитесь к базе в памяти через `sqlite3`, выполните скрипт "
        "и напишите запрос с условием `WHERE`.",
        SQL_INPUT,
        "Одно целое число — количество строк со значением 0.",
        sql_cases(
            AIR_QUALITY_DDL,
            "air_quality",
            [
                [
                    ("Moscow", "pm25", 0),
                    ("Moscow", "pm10", 12),
                    ("Kazan", "pm25", 0),
                    ("Kazan", "no2", 7),
                    ("Omsk", "pm25", 5),
                    ("Omsk", "pm10", 0),
                    ("Ufa", "so2", 9),
                    ("Ufa", "no2", 0),
                ],
                [
                    ("Perm", "pm25", 3),
                    ("Perm", "pm10", 0),
                    ("Tula", "pm25", 8),
                    ("Tula", "so2", 0),
                    ("Sochi", "no2", 0),
                    ("Sochi", "pm25", 14),
                    ("Orel", "pm10", 6),
                    ("Orel", "so2", 2),
                    ("Kursk", "pm25", 0),
                ],
                [
                    ("Minsk", "pm25", 0),
                    ("Minsk", "pm10", 4),
                    ("Gomel", "pm25", 0),
                    ("Gomel", "so2", 0),
                    ("Brest", "no2", 0),
                    ("Brest", "pm10", 11),
                    ("Vitebsk", "pm25", 0),
                ],
                [
                    ("Astana", "pm25", 12),
                    ("Astana", "pm10", 9),
                    ("Almaty", "pm25", 0),
                    ("Almaty", "no2", 8),
                    ("Aktobe", "pm25", 15),
                    ("Aktobe", "pm10", 3),
                    ("Atyrau", "so2", 6),
                    ("Atyrau", "pm25", 7),
                    ("Karaganda", "pm10", 5),
                    ("Karaganda", "no2", 2),
                ],
                [
                    ("Tbilisi", "pm25", 0),
                    ("Tbilisi", "pm10", 13),
                    ("Batumi", "pm25", 0),
                    ("Batumi", "no2", 4),
                    ("Kutaisi", "so2", 0),
                    ("Kutaisi", "pm25", 9),
                    ("Rustavi", "pm10", 5),
                    ("Rustavi", "no2", 1),
                ],
                [
                    ("Baku", "pm25", 0),
                    ("Baku", "pm10", 7),
                    ("Ganja", "pm25", 3),
                    ("Ganja", "so2", 0),
                    ("Sumqayit", "no2", 8),
                    ("Sumqayit", "pm10", 2),
                ],
            ],
        ),
        solve_sql_zero,
    )

    add_task(
        "kl-sql",
        2,
        "Активные комментаторы",
        "По мотивам Kaggle Learn: Intro to SQL.\n\n"
        "Таблица `comments(author TEXT, post_id INTEGER)` хранит комментарии "
        "пользователей. Найдите авторов, написавших не менее трёх комментариев, "
        "и выведите автора и число его комментариев в формате `author:count`. "
        "Отсортируйте строки по числу комментариев по убыванию, а при равенстве — "
        "по имени автора. Используйте `GROUP BY` и `HAVING`.",
        SQL_INPUT,
        "Строки `author:count`, по одной на автора.",
        sql_cases(
            COMMENTS_DDL,
            "comments",
            [
                [
                    ("anna", 1),
                    ("anna", 2),
                    ("anna", 3),
                    ("boris", 4),
                    ("boris", 5),
                    ("vera", 6),
                    ("vera", 7),
                    ("vera", 8),
                    ("gleb", 9),
                ],
                [
                    ("dina", 10),
                    ("dina", 11),
                    ("dina", 12),
                    ("dina", 13),
                    ("oleg", 14),
                    ("oleg", 15),
                    ("oleg", 16),
                    ("marina", 17),
                    ("marina", 18),
                    ("marina", 19),
                    ("marina", 20),
                    ("marina", 21),
                    ("pavel", 22),
                    ("sveta", 23),
                    ("sveta", 24),
                ],
                [
                    ("igor", 1),
                    ("igor", 2),
                    ("igor", 3),
                    ("igor", 4),
                    ("igor", 5),
                    ("igor", 6),
                    ("timur", 7),
                    ("timur", 8),
                    ("timur", 9),
                    ("zoya", 10),
                    ("zoya", 11),
                    ("zoya", 12),
                    ("zoya", 13),
                ],
                [
                    ("alex", 1),
                    ("alex", 2),
                    ("alex", 3),
                    ("boris", 4),
                    ("boris", 5),
                    ("boris", 6),
                    ("carl", 7),
                    ("carl", 8),
                    ("carl", 9),
                    ("dina", 10),
                    ("dina", 11),
                    ("dina", 12),
                    ("egor", 13),
                    ("egor", 14),
                ],
                [
                    ("fedor", 1),
                    ("fedor", 2),
                    ("fedor", 3),
                    ("fedor", 4),
                    ("fedor", 5),
                    ("fedor", 6),
                    ("fedor", 7),
                    ("galina", 8),
                    ("galina", 9),
                    ("harry", 10),
                    ("harry", 11),
                    ("harry", 12),
                    ("harry", 13),
                ],
                [
                    ("irina", 1),
                    ("irina", 2),
                    ("irina", 3),
                    ("irina", 4),
                    ("irina", 5),
                    ("jack", 6),
                    ("jack", 7),
                    ("jack", 8),
                    ("jack", 9),
                    ("kate", 10),
                    ("kate", 11),
                    ("kate", 12),
                    ("lev", 13),
                    ("lev", 14),
                    ("lev", 15),
                ],
            ],
        ),
        solve_sql_prolific,
    )

    add_task(
        "kl-sql",
        3,
        "Три самых дорогих товара",
        "По мотивам Kaggle Learn: Intro to SQL.\n\n"
        "В таблице `products(name TEXT, category TEXT, price INTEGER)` лежит "
        "каталог товаров. Выведите названия трёх самых дорогих товаров, по одному "
        "на строке. При равной цене раньше идёт название, меньшее в алфавитном "
        "порядке. Используйте `ORDER BY` и `LIMIT`.",
        SQL_INPUT,
        "Три строки с названиями товаров от самого дорогого к более дешёвым.",
        sql_cases(
            PRODUCTS_DDL,
            "products",
            [
                [
                    ("Laptop", "electronics", 90000),
                    ("Phone", "electronics", 60000),
                    ("Tablet", "electronics", 45000),
                    ("Chair", "furniture", 12000),
                    ("Desk", "furniture", 30000),
                    ("Lamp", "furniture", 3000),
                    ("Monitor", "electronics", 25000),
                ],
                [
                    ("Kettle", "kitchen", 3500),
                    ("Toaster", "kitchen", 2800),
                    ("Blender", "kitchen", 4200),
                    ("Mixer", "kitchen", 3900),
                    ("Oven", "kitchen", 15000),
                    ("Grill", "kitchen", 11000),
                    ("Scale", "kitchen", 1500),
                ],
                [
                    ("Boots", "shoes", 7000),
                    ("Sneakers", "shoes", 8500),
                    ("Sandals", "shoes", 3200),
                    ("Jacket", "clothes", 12000),
                    ("Jeans", "clothes", 4500),
                    ("Hat", "clothes", 1800),
                ],
                [
                    ("Novel", "books", 800),
                    ("Atlas", "books", 2500),
                    ("Poems", "books", 600),
                    ("Guide", "books", 1400),
                    ("Comics", "books", 900),
                    ("Encyclopedia", "books", 3200),
                ],
                [
                    ("Rose", "plants", 450),
                    ("Tulip", "plants", 300),
                    ("Cactus", "plants", 250),
                    ("Fern", "plants", 700),
                    ("Palm", "plants", 1800),
                    ("Orchid", "plants", 1200),
                    ("Basil", "plants", 150),
                ],
                [
                    ("Hammer", "tools", 2200),
                    ("Drill", "tools", 7500),
                    ("Saw", "tools", 3400),
                    ("Wrench", "tools", 1900),
                    ("Level", "tools", 2600),
                    ("Tape", "tools", 400),
                ],
            ],
        ),
        solve_sql_top_products,
    )

    add_task(
        "kl-sql",
        4,
        "Расходы на образование",
        "По мотивам Kaggle Learn: Intro to SQL.\n\n"
        "Таблица `education(country TEXT, year INTEGER, indicator TEXT, value REAL)` "
        "содержит показатели стран. Рассмотрите только строки с "
        "`indicator = 'SE.XPD.TOTL.GD.ZS'` и годы с 2010 по 2017 включительно. "
        "Для каждой страны найдите среднее значение `value` и выведите страну "
        "с наибольшим средним в формате `country average`, где average — "
        "с двумя знаками после точки. Используйте `WHERE`, `GROUP BY` и `AVG`.",
        SQL_INPUT,
        "Одна строка `country average` — страна и её среднее значение.",
        sql_cases(
            EDUCATION_DDL,
            "education",
            [
                [
                    ("Kazakhstan", 2010, "SE.XPD.TOTL.GD.ZS", 3.0),
                    ("Kazakhstan", 2011, "SE.XPD.TOTL.GD.ZS", 4.0),
                    ("Belarus", 2012, "SE.XPD.TOTL.GD.ZS", 5.0),
                    ("Belarus", 2013, "SE.XPD.TOTL.GD.ZS", 6.0),
                    ("Belarus", 2013, "SE.PRM.ENRR", 99.0),
                    ("Armenia", 2014, "SE.XPD.TOTL.GD.ZS", 2.0),
                    ("Russia", 2009, "SE.XPD.TOTL.GD.ZS", 9.0),
                ],
                [
                    ("Georgia", 2010, "SE.XPD.TOTL.GD.ZS", 4.0),
                    ("Georgia", 2011, "SE.XPD.TOTL.GD.ZS", 4.5),
                    ("Moldova", 2012, "SE.XPD.TOTL.GD.ZS", 3.5),
                    ("Moldova", 2013, "SE.XPD.TOTL.GD.ZS", 4.0),
                    ("Moldova", 2013, "SE.PRM.ENRR", 50.0),
                    ("Ukraine", 2015, "SE.XPD.TOTL.GD.ZS", 4.25),
                    ("Ukraine", 2016, "SE.XPD.TOTL.GD.ZS", 3.75),
                    ("Ukraine", 2010, "SE.PRM.ENRR", 7.0),
                ],
                [
                    ("Latvia", 2010, "SE.XPD.TOTL.GD.ZS", 5.0),
                    ("Latvia", 2014, "SE.XPD.TOTL.GD.ZS", 5.0),
                    ("Estonia", 2011, "SE.XPD.TOTL.GD.ZS", 4.0),
                    ("Estonia", 2012, "SE.XPD.TOTL.GD.ZS", 4.0),
                    ("Estonia", 2013, "SE.XPD.TOTL.GD.ZS", 4.0),
                    ("Lithuania", 2016, "SE.XPD.TOTL.GD.ZS", 3.3),
                    ("Lithuania", 2017, "SE.XPD.TOTL.GD.ZS", 3.5),
                ],
                [
                    ("Poland", 2010, "SE.XPD.TOTL.GD.ZS", 4.2),
                    ("Poland", 2015, "SE.XPD.TOTL.GD.ZS", 5.0),
                    ("Poland", 2016, "SE.XPD.TOTL.GD.ZS", 5.4),
                    ("Czechia", 2011, "SE.XPD.TOTL.GD.ZS", 4.4),
                    ("Czechia", 2012, "SE.XPD.TOTL.GD.ZS", 4.6),
                    ("Slovakia", 2013, "SE.XPD.TOTL.GD.ZS", 7.0),
                    ("Slovakia", 2014, "SE.PRM.ENRR", 20.0),
                    ("Hungary", 2008, "SE.XPD.TOTL.GD.ZS", 8.0),
                ],
                [
                    ("Turkey", 2010, "SE.XPD.TOTL.GD.ZS", 2.5),
                    ("Turkey", 2011, "SE.XPD.TOTL.GD.ZS", 2.5),
                    ("Turkey", 2012, "SE.XPD.TOTL.GD.ZS", 2.5),
                    ("Turkey", 2013, "SE.XPD.TOTL.GD.ZS", 3.5),
                    ("Greece", 2014, "SE.XPD.TOTL.GD.ZS", 4.0),
                    ("Greece", 2015, "SE.XPD.TOTL.GD.ZS", 4.2),
                    ("Bulgaria", 2016, "SE.XPD.TOTL.GD.ZS", 3.8),
                ],
                [
                    ("Chile", 2010, "SE.XPD.TOTL.GD.ZS", 4.0),
                    ("Chile", 2017, "SE.XPD.TOTL.GD.ZS", 5.0),
                    ("Peru", 2012, "SE.XPD.TOTL.GD.ZS", 3.0),
                    ("Peru", 2013, "SE.XPD.TOTL.GD.ZS", 3.0),
                    ("Peru", 2014, "SE.XPD.TOTL.GD.ZS", 3.0),
                    ("Argentina", 2011, "SE.XPD.TOTL.GD.ZS", 5.5),
                    ("Argentina", 2011, "SE.PRM.ENRR", 11.0),
                ],
            ],
        ),
        solve_sql_education,
    )

    add_task(
        "kl-sql",
        5,
        "Оплаченные заказы",
        "По мотивам Kaggle Learn: Intro to SQL.\n\n"
        "Даны таблицы `customers(id INTEGER, name TEXT, city TEXT)` и "
        "`orders(id INTEGER, customer_id INTEGER, amount INTEGER, status TEXT)`. "
        "Для каждого клиента сложите суммы только оплаченных заказов "
        "(`status = 'paid'`). Выведите клиентов, у которых итог не меньше 100, "
        "в формате `name:total`, отсортировав по итогу по убыванию, а при "
        "равенстве — по имени. Используйте `JOIN`, `GROUP BY` и `HAVING`.",
        SQL_INPUT,
        "Строки `name:total`, по одной на подходящего клиента.",
        sql_cases_multi(
            ORDERS_DDL,
            [
                [
                    (
                        "customers",
                        [
                            (1, "anna", "Moscow"),
                            (2, "boris", "Kazan"),
                            (3, "vera", "Omsk"),
                            (4, "gleb", "Ufa"),
                        ],
                    ),
                    (
                        "orders",
                        [
                            (1, 1, 60, "paid"),
                            (2, 1, 50, "paid"),
                            (3, 2, 40, "paid"),
                            (4, 2, 30, "cancelled"),
                            (5, 3, 120, "paid"),
                            (6, 4, 10, "paid"),
                        ],
                    ),
                ],
                [
                    (
                        "customers",
                        [
                            (1, "dina", "Kazan"),
                            (2, "oleg", "Omsk"),
                            (3, "marina", "Perm"),
                            (4, "pavel", "Tula"),
                            (5, "sveta", "Sochi"),
                        ],
                    ),
                    (
                        "orders",
                        [
                            (1, 1, 80, "paid"),
                            (2, 1, 70, "paid"),
                            (3, 2, 100, "paid"),
                            (4, 2, 60, "cancelled"),
                            (5, 3, 40, "paid"),
                            (6, 4, 200, "paid"),
                            (7, 5, 30, "paid"),
                        ],
                    ),
                ],
                [
                    (
                        "customers",
                        [
                            (1, "igor", "Minsk"),
                            (2, "timur", "Baku"),
                            (3, "zoya", "Tbilisi"),
                        ],
                    ),
                    (
                        "orders",
                        [
                            (1, 1, 50, "paid"),
                            (2, 1, 49, "paid"),
                            (3, 2, 120, "paid"),
                            (4, 3, 150, "paid"),
                            (5, 3, 50, "paid"),
                        ],
                    ),
                ],
                [
                    (
                        "customers",
                        [
                            (1, "anna", "Moscow"),
                            (2, "boris", "Kazan"),
                            (3, "vera", "Omsk"),
                            (4, "gleb", "Ufa"),
                            (5, "dina", "Samara"),
                        ],
                    ),
                    (
                        "orders",
                        [
                            (1, 1, 60, "paid"),
                            (2, 1, 40, "paid"),
                            (3, 2, 100, "paid"),
                            (4, 3, 99, "paid"),
                            (5, 4, 101, "paid"),
                            (6, 5, 20, "paid"),
                        ],
                    ),
                ],
                [
                    (
                        "customers",
                        [
                            (1, "egor", "Perm"),
                            (2, "zoya", "Omsk"),
                        ],
                    ),
                    (
                        "orders",
                        [
                            (1, 1, 60, "paid"),
                            (2, 1, 60, "paid"),
                            (3, 2, 110, "paid"),
                        ],
                    ),
                ],
                [
                    (
                        "customers",
                        [
                            (1, "lev", "Tula"),
                            (2, "nina", "Sochi"),
                            (3, "pavel", "Orel"),
                        ],
                    ),
                    (
                        "orders",
                        [
                            (1, 1, 150, "paid"),
                            (2, 2, 90, "paid"),
                            (3, 2, 30, "paid"),
                            (4, 3, 500, "refunded"),
                            (5, 3, 105, "paid"),
                        ],
                    ),
                ],
            ],
        ),
        solve_sql_paid_orders,
    )


def build_sql_advanced() -> None:
    add_task(
        "kl-sql-advanced",
        1,
        "Первый ответ",
        "По мотивам Kaggle Learn: Advanced SQL.\n\n"
        "Таблица `posts(id INTEGER, post_type TEXT, creation_date TEXT, parent_id INTEGER)` "
        "описывает вопросы и ответы форума. У вопроса `post_type = 'question'`, "
        "у ответа — `'answer'`, а `parent_id` ответа равен `id` вопроса. "
        "Для каждого вопроса, у которого есть хотя бы один ответ, найдите время "
        "до первого ответа в часах. Выведите среднее по всем таким вопросам "
        "с двумя знаками после точки. Даты заданы в формате "
        "`YYYY-MM-DD HH:MM:SS`, удобно использовать `julianday`.",
        SQL_INPUT,
        "Одно число с двумя знаками после точки — среднее время до первого ответа в часах.",
        sql_cases(
            POSTS_DDL,
            "posts",
            [
                [
                    (1, "question", "2019-01-01 09:00:00", None),
                    (2, "answer", "2019-01-01 12:30:00", 1),
                    (3, "answer", "2019-01-01 13:00:00", 1),
                    (4, "question", "2019-01-02 08:00:00", None),
                    (5, "answer", "2019-01-02 20:00:00", 4),
                    (6, "question", "2019-01-03 10:00:00", None),
                ],
                [
                    (1, "question", "2024-02-01 08:00:00", None),
                    (2, "answer", "2024-02-01 10:00:00", 1),
                    (3, "question", "2024-02-01 07:00:00", None),
                    (4, "answer", "2024-02-02 09:00:00", 3),
                    (5, "question", "2024-02-02 11:00:00", None),
                    (6, "answer", "2024-02-02 16:00:00", 5),
                    (7, "question", "2024-02-02 08:00:00", None),
                ],
                [
                    (1, "question", "2024-03-10 09:15:00", None),
                    (2, "answer", "2024-03-10 13:45:00", 1),
                ],
                [
                    (1, "question", "2024-04-01 10:00:00", None),
                    (2, "answer", "2024-04-01 11:15:00", 1),
                    (3, "question", "2024-04-01 12:00:00", None),
                    (4, "answer", "2024-04-01 14:45:00", 3),
                ],
                [
                    (1, "question", "2024-05-01 06:00:00", None),
                    (2, "answer", "2024-05-01 06:30:00", 1),
                    (3, "question", "2024-05-01 08:00:00", None),
                    (4, "answer", "2024-05-01 09:30:00", 3),
                    (5, "question", "2024-05-01 10:00:00", None),
                    (6, "answer", "2024-05-01 17:00:00", 5),
                    (7, "question", "2024-05-01 20:00:00", None),
                    (8, "answer", "2024-05-02 12:00:00", 7),
                ],
                [
                    (1, "question", "2024-06-01 08:00:00", None),
                    (2, "answer", "2024-06-01 17:00:00", 1),
                    (3, "question", "2024-06-01 06:00:00", None),
                    (4, "answer", "2024-06-01 21:00:00", 3),
                    (5, "question", "2024-06-02 09:00:00", None),
                    (6, "answer", "2024-06-02 12:00:00", 5),
                ],
            ],
        ),
        solve_sqla_first_answer,
    )

    add_task(
        "kl-sql-advanced",
        2,
        "Накопительный пробег",
        "По мотивам Kaggle Learn: Advanced SQL.\n\n"
        "Таблица `rides(ride_id INTEGER, ride_date TEXT, distance_km INTEGER)` "
        "хранит отдельные поездки. Сначала сложите расстояние по каждой дате, "
        "а затем выведите накопительную сумму по датам в формате `date:total`, "
        "по одной строке на дату, в порядке возрастания даты. Используйте "
        "оконную функцию `SUM(...) OVER (ORDER BY ...)`.",
        SQL_INPUT,
        "Строки `date:total` с накопительным итогом по возрастанию даты.",
        sql_cases(
            RIDES_DDL,
            "rides",
            [
                [
                    (1, "2024-03-01", 10),
                    (2, "2024-03-01", 15),
                    (3, "2024-03-02", 5),
                    (4, "2024-03-03", 20),
                    (5, "2024-03-03", 10),
                ],
                [
                    (1, "2024-04-01", 8),
                    (2, "2024-04-01", 12),
                    (3, "2024-04-02", 7),
                    (4, "2024-04-03", 3),
                    (5, "2024-04-03", 10),
                    (6, "2024-04-04", 5),
                ],
                [
                    (1, "2024-05-01", 30),
                    (2, "2024-05-02", 20),
                    (3, "2024-05-02", 20),
                    (4, "2024-05-03", 10),
                ],
                [
                    (1, "2024-06-01", 5),
                    (2, "2024-06-01", 5),
                    (3, "2024-06-01", 5),
                    (4, "2024-06-02", 1),
                    (5, "2024-06-03", 14),
                    (6, "2024-06-04", 10),
                    (7, "2024-06-05", 2),
                    (8, "2024-06-05", 8),
                ],
                [
                    (1, "2024-07-01", 100),
                    (2, "2024-07-02", 50),
                    (3, "2024-07-03", 25),
                    (4, "2024-07-04", 12),
                    (5, "2024-07-04", 13),
                ],
                [
                    (1, "2024-08-01", 9),
                    (2, "2024-08-01", 1),
                    (3, "2024-08-02", 15),
                    (4, "2024-08-03", 10),
                    (5, "2024-08-03", 5),
                ],
            ],
        ),
        solve_sqla_cumulative,
    )

    add_task(
        "kl-sql-advanced",
        3,
        "Главный язык репозитория",
        "По мотивам Kaggle Learn: Advanced SQL.\n\n"
        "Таблица `repo_languages(repo TEXT, language TEXT, bytes INTEGER)` "
        "показывает, сколько байтов кода написано на каждом языке в репозитории. "
        "Для каждого репозитория выберите язык с наибольшим `bytes`; при равенстве "
        "выбирайте меньший по алфавиту. Выведите `repo:language`, отсортировав "
        "строки по имени репозитория. Удобно применить `ROW_NUMBER()` "
        "с `PARTITION BY repo`.",
        SQL_INPUT,
        "Строки `repo:language`, по одной на репозиторий.",
        sql_cases(
            REPO_LANGUAGES_DDL,
            "repo_languages",
            [
                [
                    ("alpha", "Python", 5000),
                    ("alpha", "C++", 1200),
                    ("alpha", "Rust", 900),
                    ("beta", "JavaScript", 3000),
                    ("beta", "TypeScript", 2800),
                    ("gamma", "Go", 700),
                    ("gamma", "C", 700),
                ],
                [
                    ("web", "Python", 4000),
                    ("web", "Ruby", 1500),
                    ("web", "Go", 1500),
                    ("cli", "Rust", 2200),
                    ("cli", "C", 2200),
                    ("ml", "Python", 9000),
                    ("ml", "R", 800),
                    ("ml", "Julia", 300),
                ],
                [
                    ("core", "C++", 10000),
                    ("core", "C", 15000),
                    ("core", "Rust", 9000),
                    ("docs", "Markdown", 5000),
                    ("docs", "HTML", 7000),
                    ("tools", "Python", 3000),
                    ("tools", "Bash", 3000),
                    ("tools", "Go", 1000),
                ],
                [
                    ("api", "Java", 6000),
                    ("api", "Kotlin", 6000),
                    ("ui", "TypeScript", 8000),
                    ("ui", "JavaScript", 12000),
                    ("ui", "CSS", 2000),
                    ("db", "SQL", 4000),
                    ("db", "PLpgSQL", 5000),
                ],
                [
                    ("mobile", "Swift", 7000),
                    ("mobile", "Kotlin", 9000),
                    ("desktop", "C#", 5000),
                    ("desktop", "C++", 5000),
                    ("desktop", "Rust", 3000),
                    ("games", "C++", 9000),
                    ("games", "C#", 4000),
                ],
                [
                    ("a", "Go", 1000),
                    ("a", "Rust", 2000),
                    ("b", "Python", 500),
                    ("b", "C", 800),
                    ("c", "SQL", 300),
                    ("c", "R", 300),
                ],
            ],
        ),
        solve_sqla_top_language,
    )

    add_task(
        "kl-sql-advanced",
        4,
        "Интервал между поездками",
        "По мотивам Kaggle Learn: Advanced SQL.\n\n"
        "Таблица `taxi_trips(taxi_id INTEGER, trip_id INTEGER, start_time TEXT)` "
        "содержит поездки такси. Для каждого такси, совершившего хотя бы две "
        "поездки, найдите минимальный интервал в минутах между началами соседних "
        "по времени поездок. Выведите `taxi_id:minutes`, отсортировав по "
        "`taxi_id` по возрастанию. Используйте `LAG(...) OVER (PARTITION BY ... "
        "ORDER BY ...)`.",
        SQL_INPUT,
        "Строки `taxi_id:minutes` по возрастанию идентификатора такси.",
        sql_cases(
            TAXI_TRIPS_DDL,
            "taxi_trips",
            [
                [
                    (1, 1, "2024-01-05 08:00:00"),
                    (1, 2, "2024-01-05 08:25:00"),
                    (1, 3, "2024-01-05 10:00:00"),
                    (2, 4, "2024-01-05 09:00:00"),
                    (2, 5, "2024-01-05 09:40:00"),
                ],
                [
                    (1, 1, "2024-02-01 07:00:00"),
                    (1, 2, "2024-02-01 07:15:00"),
                    (1, 3, "2024-02-01 07:45:00"),
                    (2, 4, "2024-02-01 08:00:00"),
                    (2, 5, "2024-02-01 10:00:00"),
                    (3, 6, "2024-02-01 09:00:00"),
                    (3, 7, "2024-02-01 09:05:00"),
                    (3, 8, "2024-02-01 12:00:00"),
                ],
                [
                    (5, 1, "2024-03-01 10:00:00"),
                    (5, 2, "2024-03-01 10:50:00"),
                    (6, 3, "2024-03-01 11:00:00"),
                    (6, 4, "2024-03-01 11:20:00"),
                    (6, 5, "2024-03-01 11:40:00"),
                ],
                [
                    (2, 1, "2024-04-01 06:00:00"),
                    (2, 2, "2024-04-01 06:45:00"),
                    (2, 3, "2024-04-01 07:00:00"),
                    (2, 4, "2024-04-01 09:00:00"),
                    (4, 5, "2024-04-01 06:30:00"),
                    (4, 6, "2024-04-01 07:30:00"),
                ],
                [
                    (1, 1, "2024-05-01 12:00:00"),
                    (1, 2, "2024-05-01 12:10:00"),
                    (1, 3, "2024-05-01 12:11:00"),
                    (1, 4, "2024-05-01 12:40:00"),
                    (3, 5, "2024-05-01 13:00:00"),
                    (3, 6, "2024-05-01 13:30:00"),
                    (7, 7, "2024-05-01 14:00:00"),
                    (7, 8, "2024-05-01 15:00:00"),
                ],
                [
                    (8, 1, "2024-06-01 15:00:00"),
                    (8, 2, "2024-06-01 15:05:00"),
                    (9, 3, "2024-06-01 16:00:00"),
                    (9, 4, "2024-06-01 16:40:00"),
                    (9, 5, "2024-06-01 16:45:00"),
                ],
            ],
        ),
        solve_sqla_taxi_gap,
    )

    add_task(
        "kl-sql-advanced",
        5,
        "Лучшая категория",
        "По мотивам Kaggle Learn: Advanced SQL.\n\n"
        "В таблице `products(id INTEGER, category TEXT, price INTEGER)` лежит "
        "каталог товаров. Рассмотрите только категории, в которых не меньше пяти "
        "товаров, и найдите категорию с наибольшей средней ценой. Выведите "
        "`category:average` с двумя знаками после точки. Используйте `GROUP BY` "
        "и `HAVING COUNT(*) >= 5`.",
        SQL_INPUT,
        "Одна строка `category:average` — лучшая категория и её средняя цена.",
        sql_cases(
            CATEGORY_PRODUCTS_DDL,
            "products",
            [
                [
                    (1, "books", 120),
                    (2, "books", 130),
                    (3, "books", 140),
                    (4, "books", 150),
                    (5, "books", 160),
                    (6, "games", 200),
                    (7, "games", 220),
                    (8, "games", 240),
                    (9, "games", 260),
                    (10, "games", 280),
                    (11, "tools", 90),
                    (12, "tools", 100),
                    (13, "tools", 110),
                    (14, "tools", 120),
                    (15, "tools", 130),
                    (16, "food", 999),
                    (17, "food", 999),
                    (18, "food", 999),
                ],
                [
                    (1, "A", 50),
                    (2, "A", 60),
                    (3, "A", 70),
                    (4, "A", 80),
                    (5, "A", 90),
                    (6, "B", 100),
                    (7, "B", 110),
                    (8, "B", 120),
                    (9, "B", 130),
                    (10, "B", 140),
                    (11, "C", 30),
                    (12, "C", 40),
                    (13, "C", 50),
                    (14, "C", 60),
                    (15, "C", 70),
                    (16, "D", 500),
                    (17, "D", 500),
                ],
                [
                    (1, "x", 10),
                    (2, "x", 20),
                    (3, "x", 30),
                    (4, "x", 40),
                    (5, "x", 50),
                    (6, "y", 15),
                    (7, "y", 25),
                    (8, "y", 35),
                    (9, "y", 45),
                    (10, "y", 55),
                    (11, "z", 5),
                    (12, "z", 5),
                    (13, "z", 5),
                    (14, "z", 5),
                    (15, "z", 5),
                    (16, "w", 100),
                    (17, "w", 100),
                    (18, "w", 100),
                    (19, "w", 100),
                ],
                [
                    (1, "basic", 300),
                    (2, "basic", 300),
                    (3, "basic", 300),
                    (4, "basic", 300),
                    (5, "basic", 300),
                    (6, "pro", 400),
                    (7, "pro", 400),
                    (8, "pro", 400),
                    (9, "pro", 400),
                    (10, "pro", 400),
                    (11, "max", 500),
                    (12, "max", 500),
                    (13, "max", 500),
                    (14, "max", 500),
                    (15, "max", 500),
                    (16, "trial", 1000),
                    (17, "trial", 1000),
                ],
                [
                    (1, "north", 70),
                    (2, "north", 80),
                    (3, "north", 90),
                    (4, "north", 100),
                    (5, "north", 110),
                    (6, "south", 110),
                    (7, "south", 120),
                    (8, "south", 130),
                    (9, "south", 140),
                    (10, "south", 150),
                    (11, "west", 60),
                    (12, "west", 70),
                    (13, "west", 80),
                    (14, "west", 90),
                    (15, "west", 100),
                ],
                [
                    (1, "small", 10),
                    (2, "small", 20),
                    (3, "small", 30),
                    (4, "small", 40),
                    (5, "small", 50),
                    (6, "medium", 60),
                    (7, "medium", 70),
                    (8, "medium", 80),
                    (9, "medium", 90),
                    (10, "medium", 100),
                    (11, "large", 110),
                    (12, "large", 120),
                    (13, "large", 130),
                    (14, "large", 140),
                    (15, "large", 150),
                    (16, "huge", 999),
                    (17, "huge", 999),
                    (18, "huge", 999),
                    (19, "huge", 999),
                ],
            ],
        ),
        solve_sqla_best_category,
    )


def build_geospatial() -> None:
    add_task(
        "kl-geo",
        1,
        "Расстояние по гаверсинусу",
        "По мотивам Kaggle Learn: Geospatial Analysis.\n\n"
        "CSV-файл содержит одну строку с координатами двух точек: "
        "`from_lat,from_lon,to_lat,to_lon`. Вычислите расстояние между ними "
        "по формуле гаверсинусов с радиусом Земли 6371 км:\n\n"
        "`a = sin^2(dphi/2) + cos(phi1) * cos(phi2) * sin^2(dlambda/2)`, "
        "`d = 2 * R * asin(sqrt(a))`,\n\n"
        "где phi — широта, lambda — долгота в радианах. Выведите расстояние "
        "в километрах с двумя знаками после точки.",
        "CSV-таблица с заголовком `from_lat,from_lon,to_lat,to_lon`; доступна как файловый объект `dataset`.",
        "Одно число с двумя знаками после точки — расстояние в километрах.",
        [
            csv_text("from_lat,from_lon,to_lat,to_lon", ["55.75,37.62,55.79,49.12"]),
            csv_text("from_lat,from_lon,to_lat,to_lon", ["59.93,30.36,55.75,37.62"]),
            csv_text("from_lat,from_lon,to_lat,to_lon", ["43.12,131.89,55.03,82.92"]),
            csv_text("from_lat,from_lon,to_lat,to_lon", ["48.71,44.51,47.24,39.71"]),
            csv_text("from_lat,from_lon,to_lat,to_lon", ["56.84,60.61,54.99,73.37"]),
            csv_text("from_lat,from_lon,to_lat,to_lon", ["68.97,33.08,69.35,88.20"]),
        ],
        solve_geo_distance,
    )

    add_task(
        "kl-geo",
        2,
        "Границы координат",
        "По мотивам Kaggle Learn: Geospatial Analysis.\n\n"
        "CSV-таблица `city,lat,lon` содержит координаты городов. Найдите "
        "минимальную и максимальную широту, а также минимальную и максимальную "
        "долготу. Выведите четыре числа через пробел в порядке "
        "`min_lat max_lat min_lon max_lon`, каждое с двумя знаками после точки.",
        "CSV-таблица с заголовком `city,lat,lon`; доступна как файловый объект `dataset`.",
        "Четыре числа через пробел: min_lat max_lat min_lon max_lon.",
        [
            csv_text(
                "city,lat,lon",
                [
                    "Moscow,55.75,37.62",
                    "Kazan,55.79,49.12",
                    "Omsk,54.99,73.37",
                    "Sochi,43.60,39.73",
                    "Murmansk,68.97,33.08",
                    "Vladivostok,43.12,131.89",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Ufa,54.74,55.97",
                    "Samara,53.20,50.15",
                    "Perm,58.01,56.24",
                    "Orenburg,51.77,55.10",
                    "Chelyabinsk,55.16,61.40",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Tula,54.19,37.62",
                    "Orel,52.97,36.07",
                    "Kursk,51.73,36.19",
                    "Lipetsk,52.61,39.60",
                    "Voronezh,51.66,39.20",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Minsk,53.90,27.57",
                    "Brest,52.10,23.73",
                    "Vitebsk,55.19,30.20",
                    "Gomel,52.44,30.98",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Tbilisi,41.72,44.79",
                    "Batumi,41.64,41.64",
                    "Kutaisi,42.27,42.70",
                    "Yerevan,40.18,44.51",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Astana,51.17,71.45",
                    "Almaty,43.24,76.95",
                    "Aktobe,50.28,57.17",
                    "Atyrau,47.09,51.92",
                    "Karaganda,49.80,73.10",
                ],
            ),
        ],
        solve_geo_bounds,
    )

    add_task(
        "kl-geo",
        3,
        "Ближайший город",
        "По мотивам Kaggle Learn: Geospatial Analysis.\n\n"
        "CSV-таблица `city,lat,lon` содержит координаты городов. Для каждой "
        "строки вычислите расстояние до точки с координатами 55.75, 37.62 "
        "по формуле гаверсинусов с радиусом Земли 6371 км. Выведите ближайший "
        "город и расстояние в формате `city:km`, где km — с двумя знаками "
        "после точки. Ближайший город определён однозначно.",
        "CSV-таблица с заголовком `city,lat,lon`; доступна как файловый объект `dataset`.",
        "Одна строка `city:km` — ближайший город и расстояние до него.",
        [
            csv_text(
                "city,lat,lon",
                [
                    "Kazan,55.79,49.12",
                    "Omsk,54.99,73.37",
                    "Ufa,54.74,55.97",
                    "Samara,53.20,50.15",
                    "Perm,58.01,56.24",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Tula,54.19,37.62",
                    "Orel,52.97,36.07",
                    "Kursk,51.73,36.19",
                    "Lipetsk,52.61,39.60",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Saint Petersburg,59.93,30.36",
                    "Novgorod,58.52,31.27",
                    "Pskov,57.82,28.33",
                    "Tver,56.86,35.90",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Nizhny Novgorod,56.33,44.00",
                    "Kazan,55.79,49.12",
                    "Ryazan,54.63,39.74",
                    "Yaroslavl,57.63,39.87",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Sochi,43.60,39.73",
                    "Volgograd,48.71,44.51",
                    "Rostov,47.24,39.71",
                    "Krasnodar,45.04,38.98",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Murmansk,68.97,33.08",
                    "Arkhangelsk,64.54,40.54",
                    "Vologda,59.22,39.90",
                    "Petrozavodsk,61.79,34.35",
                ],
            ),
        ],
        solve_geo_nearest,
    )

    add_task(
        "kl-geo",
        4,
        "Широтные полосы",
        "По мотивам Kaggle Learn: Geospatial Analysis.\n\n"
        "CSV-таблица `station,lat,lon` содержит координаты станций. Разбейте "
        "станции на полосы по широте шириной 10 градусов: "
        "`band = floor(lat / 10) * 10`, где `floor` — округление вниз. "
        "Выведите `band:count` для всех непустых полос в порядке возрастания "
        "номера полосы. Например, широта 55.7 попадает в полосу 50.",
        "CSV-таблица с заголовком `station,lat,lon`; доступна как файловый объект `dataset`.",
        "Строки `band:count` по возрастанию полосы.",
        [
            csv_text(
                "station,lat,lon",
                ["S1,55.7,37.6", "S2,59.9,30.3", "S3,43.1,131.9", "S4,55.2,49.1", "S5,61.0,73.4"],
            ),
            csv_text(
                "station,lat,lon",
                ["S1,10.5,10.0", "S2,12.0,20.0", "S3,25.4,30.0", "S4,9.9,40.0", "S5,30.1,50.0"],
            ),
            csv_text(
                "station,lat,lon",
                ["S1,-5.5,10.0", "S2,-12.3,20.0", "S3,3.2,30.0", "S4,0.4,40.0"],
            ),
            csv_text(
                "station,lat,lon",
                [
                    "S1,47.2,10.0",
                    "S2,48.9,20.0",
                    "S3,50.1,30.0",
                    "S4,51.0,40.0",
                    "S5,52.5,50.0",
                    "S6,53.9,60.0",
                ],
            ),
            csv_text(
                "station,lat,lon",
                ["S1,66.1,10.0", "S2,67.2,20.0", "S3,68.3,30.0", "S4,69.4,40.0", "S5,70.5,50.0"],
            ),
            csv_text(
                "station,lat,lon",
                ["S1,33.3,10.0", "S2,35.5,20.0", "S3,39.9,30.0", "S4,40.0,40.0", "S5,41.2,50.0"],
            ),
        ],
        solve_geo_bands,
    )

    add_task(
        "kl-geo",
        5,
        "Самая дальняя пара",
        "По мотивам Kaggle Learn: Geospatial Analysis.\n\n"
        "CSV-таблица `city,lat,lon` содержит координаты городов. Найдите пару "
        "городов с максимальным расстоянием между ними по формуле гаверсинусов "
        "с радиусом Земли 6371 км. Выведите два названия в алфавитном порядке "
        "и расстояние через пробел: `city1 city2 km`, где km — с двумя знаками "
        "после точки. Пара с максимальным расстоянием единственна.",
        "CSV-таблица с заголовком `city,lat,lon`; доступна как файловый объект `dataset`.",
        "Одна строка `city1 city2 km` — названия в алфавитном порядке и расстояние.",
        [
            csv_text(
                "city,lat,lon",
                [
                    "Moscow,55.75,37.62",
                    "Novosibirsk,55.03,82.92",
                    "Vladivostok,43.12,131.89",
                    "Sochi,43.60,39.73",
                    "Murmansk,68.97,33.08",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Kazan,55.79,49.12",
                    "Omsk,54.99,73.37",
                    "Ufa,54.74,55.97",
                    "Samara,53.20,50.15",
                    "Perm,58.01,56.24",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Minsk,53.90,27.57",
                    "Brest,52.10,23.73",
                    "Vitebsk,55.19,30.20",
                    "Gomel,52.44,30.98",
                    "Grodno,53.67,23.83",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Tbilisi,41.72,44.79",
                    "Batumi,41.64,41.64",
                    "Kutaisi,42.27,42.70",
                    "Yerevan,40.18,44.51",
                    "Baku,40.41,49.87",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Astana,51.17,71.45",
                    "Almaty,43.24,76.95",
                    "Aktobe,50.28,57.17",
                    "Atyrau,47.09,51.92",
                    "Karaganda,49.80,73.10",
                ],
            ),
            csv_text(
                "city,lat,lon",
                [
                    "Saint Petersburg,59.93,30.36",
                    "Murmansk,68.97,33.08",
                    "Arkhangelsk,64.54,40.54",
                    "Vologda,59.22,39.90",
                    "Petrozavodsk,61.79,34.35",
                ],
            ),
        ],
        solve_geo_farthest,
    )


def build_time_series() -> None:
    add_task(
        "kl-time",
        1,
        "Наивный прогноз",
        "По мотивам Kaggle Learn: Time Series.\n\n"
        "CSV-таблица `date,value` содержит ежедневные значения. Прогноз на день "
        "`t` — это значение предыдущего дня (лаг 1). Найдите среднюю абсолютную "
        "ошибку (MAE) такого прогноза по всем дням, где прогноз определён. "
        "Выведите одно число с двумя знаками после точки.",
        "CSV-таблица с заголовком `date,value`; доступна как файловый объект `dataset`.",
        "Одно число с двумя знаками после точки — MAE наивного прогноза.",
        [
            csv_text(
                "date,value",
                [
                    "2024-01-01,100",
                    "2024-01-02,110",
                    "2024-01-03,105",
                    "2024-01-04,120",
                    "2024-01-05,115",
                    "2024-01-06,130",
                    "2024-01-07,125",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-02-01,50",
                    "2024-02-02,55",
                    "2024-02-03,53",
                    "2024-02-04,60",
                    "2024-02-05,58",
                    "2024-02-06,64",
                    "2024-02-07,62",
                    "2024-02-08,70",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-03-01,200",
                    "2024-03-02,190",
                    "2024-03-03,195",
                    "2024-03-04,180",
                    "2024-03-05,185",
                    "2024-03-06,170",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-04-01,10",
                    "2024-04-02,12",
                    "2024-04-03,11",
                    "2024-04-04,15",
                    "2024-04-05,14",
                    "2024-04-06,18",
                    "2024-04-07,17",
                    "2024-04-08,20",
                    "2024-04-09,22",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-05-01,300",
                    "2024-05-02,310",
                    "2024-05-03,305",
                    "2024-05-04,315",
                    "2024-05-05,310",
                    "2024-05-06,320",
                    "2024-05-07,315",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-06-01,5",
                    "2024-06-02,9",
                    "2024-06-03,6",
                    "2024-06-04,10",
                    "2024-06-05,7",
                    "2024-06-06,12",
                    "2024-06-07,8",
                    "2024-06-08,13",
                    "2024-06-09,9",
                    "2024-06-10,14",
                ],
            ),
        ],
        solve_ts_naive,
    )

    add_task(
        "kl-time",
        2,
        "Скользящее среднее",
        "По мотивам Kaggle Learn: Time Series.\n\n"
        "CSV-таблица `date,value` содержит ежедневные значения. Постройте "
        "3-дневное скользящее среднее: для каждой даты, начиная с третьей, "
        "усредните значение этой даты и двух предыдущих. Выведите "
        "`date:average` для всех таких дат в порядке возрастания даты, "
        "average — с двумя знаками после точки.",
        "CSV-таблица с заголовком `date,value`; доступна как файловый объект `dataset`.",
        "Строки `date:average` — 3-дневное скользящее среднее по датам.",
        [
            csv_text(
                "date,value",
                [
                    "2024-01-01,100",
                    "2024-01-02,110",
                    "2024-01-03,120",
                    "2024-01-04,130",
                    "2024-01-05,140",
                    "2024-01-06,150",
                    "2024-01-07,160",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-02-01,10",
                    "2024-02-02,20",
                    "2024-02-03,40",
                    "2024-02-04,30",
                    "2024-02-05,50",
                    "2024-02-06,60",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-03-01,5",
                    "2024-03-02,15",
                    "2024-03-03,10",
                    "2024-03-04,20",
                    "2024-03-05,25",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-04-01,200",
                    "2024-04-02,180",
                    "2024-04-03,160",
                    "2024-04-04,140",
                    "2024-04-05,120",
                    "2024-04-06,100",
                    "2024-04-07,80",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-05-01,3",
                    "2024-05-02,6",
                    "2024-05-03,9",
                    "2024-05-04,12",
                    "2024-05-05,15",
                    "2024-05-06,18",
                    "2024-05-07,21",
                    "2024-05-08,24",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-06-01,50",
                    "2024-06-02,40",
                    "2024-06-03,60",
                    "2024-06-04,55",
                    "2024-06-05,45",
                    "2024-06-06,65",
                    "2024-06-07,70",
                    "2024-06-08,60",
                    "2024-06-09,80",
                ],
            ),
        ],
        solve_ts_rolling,
    )

    add_task(
        "kl-time",
        3,
        "Линейный тренд",
        "По мотивам Kaggle Learn: Time Series.\n\n"
        "CSV-таблица `date,value` содержит ежедневные значения. Постройте "
        "линейный тренд `value = a + b * t`, где `t = 1, 2, ..., n` — номер "
        "дня по порядку. Найдите наклон `b` методом наименьших квадратов "
        "и выведите его с двумя знаками после точки. Даты можно не разбирать: "
        "важен только порядок строк.",
        "CSV-таблица с заголовком `date,value`; доступна как файловый объект `dataset`.",
        "Одно число с двумя знаками после точки — наклон тренда за день.",
        [
            csv_text(
                "date,value",
                [
                    "2024-01-01,10",
                    "2024-01-02,13",
                    "2024-01-03,16",
                    "2024-01-04,19",
                    "2024-01-05,22",
                    "2024-01-06,25",
                    "2024-01-07,28",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-02-01,20",
                    "2024-02-02,18",
                    "2024-02-03,16",
                    "2024-02-04,14",
                    "2024-02-05,12",
                    "2024-02-06,10",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-03-01,100",
                    "2024-03-02,102",
                    "2024-03-03,101",
                    "2024-03-04,104",
                    "2024-03-05,103",
                    "2024-03-06,106",
                    "2024-03-07,105",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-04-01,2",
                    "2024-04-02,5",
                    "2024-04-03,9",
                    "2024-04-04,12",
                    "2024-04-05,16",
                    "2024-04-06,19",
                    "2024-04-07,23",
                    "2024-04-08,26",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-05-01,50",
                    "2024-05-02,47",
                    "2024-05-03,44",
                    "2024-05-04,41",
                    "2024-05-05,38",
                    "2024-05-06,35",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-06-01,0",
                    "2024-06-02,2",
                    "2024-06-03,3",
                    "2024-06-04,5",
                    "2024-06-05,6",
                    "2024-06-06,8",
                    "2024-06-07,9",
                    "2024-06-08,11",
                    "2024-06-09,12",
                    "2024-06-10,14",
                ],
            ),
        ],
        solve_ts_slope,
    )

    add_task(
        "kl-time",
        4,
        "Лучший месяц",
        "По мотивам Kaggle Learn: Time Series.\n\n"
        "CSV-таблица `date,value` содержит ежедневные значения за несколько "
        "месяцев. Для каждого номера месяца (1–12) найдите среднее `value`. "
        "Выведите номер месяца с наибольшим средним и само среднее в формате "
        "`month:average`, где average — с двумя знаками после точки. Если "
        "максимум достигается в нескольких месяцах, выберите меньший номер.",
        "CSV-таблица с заголовком `date,value`; доступна как файловый объект `dataset`.",
        "Одна строка `month:average` — лучший месяц и его среднее значение.",
        [
            csv_text(
                "date,value",
                [
                    "2024-01-05,100",
                    "2024-01-10,120",
                    "2024-01-15,110",
                    "2024-02-03,130",
                    "2024-02-07,150",
                    "2024-02-12,140",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-03-01,80",
                    "2024-03-10,100",
                    "2024-03-20,90",
                    "2024-04-02,110",
                    "2024-04-11,130",
                    "2024-04-25,120",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-05-03,50",
                    "2024-05-15,70",
                    "2024-06-05,60",
                    "2024-06-20,80",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-07-02,210",
                    "2024-07-12,230",
                    "2024-07-22,220",
                    "2024-08-05,200",
                    "2024-08-15,190",
                    "2024-08-25,210",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-09-01,10",
                    "2024-09-10,20",
                    "2024-09-20,30",
                    "2024-10-03,40",
                    "2024-10-17,35",
                    "2024-11-05,25",
                    "2024-11-19,25",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-01-09,500",
                    "2024-01-22,520",
                    "2024-02-04,480",
                    "2024-02-14,500",
                    "2024-02-24,520",
                    "2024-03-06,450",
                    "2024-03-18,470",
                ],
            ),
        ],
        solve_ts_month,
    )

    add_task(
        "kl-time",
        5,
        "Сезонный прогноз",
        "По мотивам Kaggle Learn: Time Series.\n\n"
        "CSV-таблица `date,value` содержит ровно 14 ежедневных значений. "
        "Проверьте сезонный наивный прогноз: для каждого из последних семи "
        "дней прогноз равен значению ровно за 7 дней до него. Найдите среднюю "
        "абсолютную ошибку (MAE) на этих семи днях и выведите её с двумя "
        "знаками после точки.",
        "CSV-таблица с заголовком `date,value`, ровно 14 строк; доступна как файловый объект `dataset`.",
        "Одно число с двумя знаками после точки — MAE сезонного прогноза.",
        [
            csv_text(
                "date,value",
                [
                    "2024-01-01,10",
                    "2024-01-02,20",
                    "2024-01-03,30",
                    "2024-01-04,40",
                    "2024-01-05,50",
                    "2024-01-06,60",
                    "2024-01-07,70",
                    "2024-01-08,12",
                    "2024-01-09,18",
                    "2024-01-10,33",
                    "2024-01-11,38",
                    "2024-01-12,55",
                    "2024-01-13,62",
                    "2024-01-14,80",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-02-01,5",
                    "2024-02-02,5",
                    "2024-02-03,5",
                    "2024-02-04,5",
                    "2024-02-05,5",
                    "2024-02-06,5",
                    "2024-02-07,5",
                    "2024-02-08,6",
                    "2024-02-09,7",
                    "2024-02-10,8",
                    "2024-02-11,9",
                    "2024-02-12,10",
                    "2024-02-13,11",
                    "2024-02-14,12",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-03-01,100",
                    "2024-03-02,90",
                    "2024-03-03,80",
                    "2024-03-04,70",
                    "2024-03-05,60",
                    "2024-03-06,50",
                    "2024-03-07,40",
                    "2024-03-08,110",
                    "2024-03-09,95",
                    "2024-03-10,75",
                    "2024-03-11,65",
                    "2024-03-12,55",
                    "2024-03-13,45",
                    "2024-03-14,35",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-04-01,20",
                    "2024-04-02,25",
                    "2024-04-03,30",
                    "2024-04-04,35",
                    "2024-04-05,40",
                    "2024-04-06,45",
                    "2024-04-07,50",
                    "2024-04-08,22",
                    "2024-04-09,27",
                    "2024-04-10,32",
                    "2024-04-11,37",
                    "2024-04-12,42",
                    "2024-04-13,47",
                    "2024-04-14,52",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-05-01,30",
                    "2024-05-02,45",
                    "2024-05-03,25",
                    "2024-05-04,60",
                    "2024-05-05,35",
                    "2024-05-06,70",
                    "2024-05-07,50",
                    "2024-05-08,32",
                    "2024-05-09,40",
                    "2024-05-10,30",
                    "2024-05-11,55",
                    "2024-05-12,40",
                    "2024-05-13,65",
                    "2024-05-14,60",
                ],
            ),
            csv_text(
                "date,value",
                [
                    "2024-06-01,10",
                    "2024-06-02,15",
                    "2024-06-03,20",
                    "2024-06-04,25",
                    "2024-06-05,30",
                    "2024-06-06,35",
                    "2024-06-07,40",
                    "2024-06-08,8",
                    "2024-06-09,20",
                    "2024-06-10,18",
                    "2024-06-11,30",
                    "2024-06-12,28",
                    "2024-06-13,40",
                    "2024-06-14,38",
                ],
            ),
        ],
        solve_ts_seasonal,
    )


def build_ethics() -> None:
    add_task(
        "kl-ethics",
        1,
        "Доля одобренных",
        "По мотивам Kaggle Learn: Intro to AI Ethics.\n\n"
        "CSV-таблица `applicant,group,score` описывает заявки на кредит. "
        "Заявка считается одобренной, если `score >= 60`. Для каждой группы "
        "найдите долю одобренных заявок (selection rate). Выведите "
        "`group:rate` для каждой группы, отсортировав группы по алфавиту; "
        "rate — с двумя знаками после точки.",
        "CSV-таблица с заголовком `applicant,group,score`; доступна как файловый объект `dataset`.",
        "Строки `group:rate` по алфавиту, rate — доля одобренных.",
        [
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,75",
                    "2,urban,45",
                    "3,urban,80",
                    "4,urban,55",
                    "5,urban,90",
                    "6,urban,65",
                    "7,rural,65",
                    "8,rural,50",
                    "9,rural,40",
                    "10,rural,55",
                    "11,rural,85",
                ],
            ),
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,60",
                    "2,urban,60",
                    "3,urban,59",
                    "4,urban,80",
                    "5,urban,40",
                    "6,rural,70",
                    "7,rural,75",
                    "8,rural,65",
                    "9,rural,90",
                ],
            ),
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,50",
                    "2,urban,55",
                    "3,urban,45",
                    "4,urban,70",
                    "5,rural,30",
                    "6,rural,40",
                    "7,rural,35",
                    "8,rural,45",
                    "9,rural,50",
                    "10,rural,65",
                ],
            ),
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,62",
                    "2,urban,68",
                    "3,urban,55",
                    "4,urban,71",
                    "5,urban,58",
                    "6,urban,64",
                    "7,urban,60",
                    "8,rural,60",
                    "9,rural,61",
                    "10,rural,59",
                    "11,rural,62",
                    "12,rural,58",
                    "13,rural,63",
                    "14,rural,57",
                ],
            ),
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,90",
                    "2,urban,95",
                    "3,urban,85",
                    "4,rural,80",
                    "5,rural,70",
                    "6,rural,60",
                    "7,rural,50",
                    "8,rural,40",
                ],
            ),
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,61",
                    "2,urban,63",
                    "3,urban,59",
                    "4,urban,57",
                    "5,urban,65",
                    "6,rural,62",
                    "7,rural,64",
                    "8,rural,58",
                    "9,rural,56",
                    "10,rural,60",
                ],
            ),
        ],
        solve_ethics_selection,
    )

    add_task(
        "kl-ethics",
        2,
        "Точность по группам",
        "По мотивам Kaggle Learn: Intro to AI Ethics.\n\n"
        "CSV-таблица `applicant,group,label,pred` содержит истинные метки "
        "`label` и прогнозы модели `pred`. Для каждой группы найдите долю "
        "верных прогнозов (accuracy). Выведите `group:accuracy` для каждой "
        "группы, отсортировав группы по алфавиту; accuracy — с двумя знаками "
        "после точки.",
        "CSV-таблица с заголовком `applicant,group,label,pred`; доступна как файловый объект `dataset`.",
        "Строки `group:accuracy` по алфавиту.",
        [
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,1",
                    "2,urban,0,0",
                    "3,urban,1,0",
                    "4,urban,0,1",
                    "5,rural,1,1",
                    "6,rural,0,0",
                    "7,rural,1,1",
                    "8,rural,0,0",
                ],
            ),
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,1",
                    "2,urban,0,0",
                    "3,urban,1,0",
                    "4,urban,0,0",
                    "5,urban,1,1",
                    "6,urban,0,1",
                    "7,rural,1,0",
                    "8,rural,0,0",
                    "9,rural,1,1",
                    "10,rural,0,1",
                    "11,rural,1,1",
                ],
            ),
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,1",
                    "2,urban,0,0",
                    "3,urban,1,1",
                    "4,urban,0,0",
                    "5,urban,1,1",
                    "6,rural,1,1",
                    "7,rural,1,0",
                    "8,rural,0,0",
                    "9,rural,1,1",
                    "10,rural,0,1",
                    "11,rural,1,1",
                    "12,rural,0,0",
                ],
            ),
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,0",
                    "2,urban,0,1",
                    "3,urban,1,0",
                    "4,urban,0,0",
                    "5,rural,1,1",
                    "6,rural,0,0",
                    "7,rural,1,1",
                    "8,rural,0,1",
                ],
            ),
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,1",
                    "2,urban,0,0",
                    "3,urban,1,1",
                    "4,urban,0,0",
                    "5,urban,1,1",
                    "6,urban,0,1",
                    "7,rural,1,1",
                    "8,rural,0,0",
                    "9,rural,1,0",
                    "10,rural,0,0",
                    "11,rural,1,1",
                    "12,rural,0,1",
                ],
            ),
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,1",
                    "2,urban,0,0",
                    "3,urban,1,0",
                    "4,rural,1,0",
                    "5,rural,0,0",
                    "6,rural,1,1",
                ],
            ),
        ],
        solve_ethics_accuracy,
    )

    add_task(
        "kl-ethics",
        3,
        "Полнота по группам",
        "По мотивам Kaggle Learn: Intro to AI Ethics.\n\n"
        "CSV-таблица `applicant,group,label,pred` содержит истинные метки "
        "и прогнозы модели. Для каждой группы найдите true positive rate: "
        "среди заявок с `label = 1` долю тех, у которых `pred = 1`. Выведите "
        "`group:tpr` для каждой группы, отсортировав группы по алфавиту; "
        "tpr — с двумя знаками после точки.",
        "CSV-таблица с заголовком `applicant,group,label,pred`; доступна как файловый объект `dataset`.",
        "Строки `group:tpr` по алфавиту.",
        [
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,1",
                    "2,urban,1,0",
                    "3,urban,1,1",
                    "4,urban,0,1",
                    "5,urban,0,0",
                    "6,rural,1,0",
                    "7,rural,1,0",
                    "8,rural,1,1",
                    "9,rural,1,1",
                    "10,rural,0,1",
                ],
            ),
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,1",
                    "2,urban,1,1",
                    "3,urban,1,0",
                    "4,urban,1,1",
                    "5,urban,0,1",
                    "6,urban,0,0",
                    "7,rural,1,0",
                    "8,rural,1,0",
                    "9,rural,1,0",
                    "10,rural,1,1",
                    "11,rural,1,1",
                    "12,rural,0,0",
                ],
            ),
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,1",
                    "2,urban,1,1",
                    "3,urban,1,1",
                    "4,urban,0,0",
                    "5,rural,1,0",
                    "6,rural,1,0",
                    "7,rural,1,1",
                    "8,rural,0,1",
                ],
            ),
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,1",
                    "2,urban,1,1",
                    "3,urban,1,1",
                    "4,urban,1,1",
                    "5,urban,1,0",
                    "6,urban,0,1",
                    "7,rural,1,1",
                    "8,rural,1,1",
                    "9,rural,1,1",
                    "10,rural,1,1",
                    "11,rural,0,0",
                ],
            ),
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,0",
                    "2,urban,1,0",
                    "3,urban,1,1",
                    "4,urban,0,0",
                    "5,rural,1,1",
                    "6,rural,1,1",
                    "7,rural,1,1",
                    "8,rural,1,0",
                    "9,rural,0,1",
                ],
            ),
            csv_text(
                "applicant,group,label,pred",
                [
                    "1,urban,1,1",
                    "2,urban,1,1",
                    "3,urban,1,0",
                    "4,urban,1,1",
                    "5,urban,0,0",
                    "6,rural,1,0",
                    "7,rural,1,0",
                    "8,rural,1,1",
                    "9,rural,1,1",
                    "10,rural,0,1",
                ],
            ),
        ],
        solve_ethics_tpr,
    )

    add_task(
        "kl-ethics",
        4,
        "Precision и recall",
        "По мотивам Kaggle Learn: Intro to AI Ethics.\n\n"
        "CSV-таблица `applicant,label,pred` содержит истинные метки и прогнозы "
        "бинарного классификатора. Вычислите precision = TP / (TP + FP) и "
        "recall = TP / (TP + FN), где TP — верно предсказанные единицы, "
        "FP — ложные единицы, FN — пропущенные единицы. Выведите два числа "
        "через пробел в порядке `precision recall`, каждое с двумя знаками "
        "после точки.",
        "CSV-таблица с заголовком `applicant,label,pred`; доступна как файловый объект `dataset`.",
        "Два числа через пробел: precision recall.",
        [
            csv_text(
                "applicant,label,pred",
                [
                    "1,1,1",
                    "2,1,1",
                    "3,1,0",
                    "4,0,1",
                    "5,0,0",
                    "6,0,0",
                    "7,1,0",
                    "8,0,0",
                    "9,1,1",
                    "10,0,0",
                ],
            ),
            csv_text(
                "applicant,label,pred",
                [
                    "1,1,1",
                    "2,1,1",
                    "3,1,1",
                    "4,1,1",
                    "5,1,0",
                    "6,0,1",
                    "7,0,1",
                    "8,0,0",
                    "9,0,0",
                    "10,0,0",
                    "11,0,0",
                ],
            ),
            csv_text(
                "applicant,label,pred",
                [
                    "1,1,1",
                    "2,1,1",
                    "3,1,0",
                    "4,1,0",
                    "5,1,0",
                    "6,0,0",
                    "7,0,0",
                    "8,0,0",
                ],
            ),
            csv_text(
                "applicant,label,pred",
                [
                    "1,1,1",
                    "2,1,1",
                    "3,1,1",
                    "4,1,1",
                    "5,1,1",
                    "6,1,0",
                    "7,0,1",
                    "8,0,0",
                    "9,0,0",
                    "10,0,0",
                ],
            ),
            csv_text(
                "applicant,label,pred",
                [
                    "1,1,1",
                    "2,1,0",
                    "3,1,0",
                    "4,1,0",
                    "5,1,0",
                    "6,0,1",
                    "7,0,1",
                    "8,0,1",
                    "9,0,0",
                    "10,0,0",
                ],
            ),
            csv_text(
                "applicant,label,pred",
                [
                    "1,1,1",
                    "2,1,1",
                    "3,1,1",
                    "4,1,1",
                    "5,1,1",
                    "6,1,1",
                    "7,1,0",
                    "8,1,0",
                    "9,0,1",
                    "10,0,1",
                    "11,0,0",
                    "12,0,0",
                    "13,0,0",
                ],
            ),
        ],
        solve_ethics_pr,
    )

    add_task(
        "kl-ethics",
        5,
        "Disparate impact",
        "По мотивам Kaggle Learn: Intro to AI Ethics.\n\n"
        "CSV-таблица `applicant,group,score` описывает заявки, одобренные при "
        "`score >= 60`. Найдите долю одобренных для каждой группы, затем "
        "вычислите отношение меньшей доли к большей (disparate impact ratio). "
        "Выведите одно число с двумя знаками после точки. Если доли равны, "
        "отношение равно 1.",
        "CSV-таблица с заголовком `applicant,group,score`; доступна как файловый объект `dataset`.",
        "Одно число с двумя знаками после точки — отношение долей.",
        [
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,75",
                    "2,urban,45",
                    "3,urban,80",
                    "4,urban,55",
                    "5,urban,90",
                    "6,urban,65",
                    "7,rural,65",
                    "8,rural,50",
                    "9,rural,40",
                    "10,rural,55",
                    "11,rural,85",
                ],
            ),
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,60",
                    "2,urban,70",
                    "3,urban,55",
                    "4,urban,80",
                    "5,urban,45",
                    "6,rural,50",
                    "7,rural,65",
                    "8,rural,40",
                    "9,rural,70",
                ],
            ),
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,70",
                    "2,urban,50",
                    "3,urban,40",
                    "4,urban,55",
                    "5,rural,65",
                    "6,rural,70",
                    "7,rural,80",
                    "8,rural,60",
                    "9,rural,55",
                ],
            ),
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,62",
                    "2,urban,75",
                    "3,urban,58",
                    "4,urban,90",
                    "5,urban,66",
                    "6,urban,61",
                    "7,rural,60",
                    "8,rural,55",
                    "9,rural,65",
                    "10,rural,45",
                    "11,rural,70",
                    "12,rural,50",
                ],
            ),
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,80",
                    "2,urban,85",
                    "3,urban,60",
                    "4,urban,90",
                    "5,urban,70",
                    "6,rural,65",
                    "7,rural,50",
                    "8,rural,40",
                    "9,rural,55",
                    "10,rural,45",
                ],
            ),
            csv_text(
                "applicant,group,score",
                [
                    "1,urban,60",
                    "2,urban,70",
                    "3,urban,50",
                    "4,urban,40",
                    "5,rural,65",
                    "6,rural,60",
                    "7,rural,75",
                    "8,rural,55",
                    "9,rural,45",
                    "10,rural,50",
                ],
            ),
        ],
        solve_ethics_impact,
    )


# ---------------------------------------------------------------------------
# Validation and output
# ---------------------------------------------------------------------------


def validate_tasks(tasks: list[dict], solvers: dict[str, Callable[[str], str]]) -> None:
    if len(tasks) != 25:
        raise AssertionError(f"expected 25 tasks, got {len(tasks)}")

    expected_ids = [
        f"{course.block}-{number:02d}" for course in COURSES for number in range(1, 6)
    ]
    if [task["id"] for task in tasks] != expected_ids:
        raise AssertionError("task ids are not in the required order")

    for course in COURSES:
        block_tasks = [task for task in tasks if task["block"] == course.block]
        if len(block_tasks) != 5:
            raise AssertionError(f"{course.block}: expected 5 tasks, got {len(block_tasks)}")
        if [task["number"] for task in block_tasks] != [1, 2, 3, 4, 5]:
            raise AssertionError(f"{course.block}: task numbers must be 1..5")
        for task in block_tasks:
            if task["block_title"] != course.title:
                raise AssertionError(f"{task['id']}: wrong block_title")
            if task["course"] != course.title:
                raise AssertionError(f"{task['id']}: wrong course")
            if task["source_url"] != course.url:
                raise AssertionError(f"{task['id']}: wrong source_url")
            if task["lesson"] != f"ex_{task['number']}":
                raise AssertionError(f"{task['id']}: wrong lesson")
            if task["code"] != f"{course.prefix}-{task['number']}":
                raise AssertionError(f"{task['id']}: wrong code {task['code']}")

    for task in tasks:
        task_id = task["id"]
        if tuple(task) != TASK_KEYS:
            raise AssertionError(f"{task_id}: unexpected keys {tuple(task)}")
        if "exam" in task:
            raise AssertionError(f"{task_id}: exam key is not allowed")
        if task["statement"].splitlines()[0] != f"По мотивам Kaggle Learn: {task['course']}.":
            raise AssertionError(f"{task_id}: statement must start with the attribution line")
        for field in (
            "title",
            "statement",
            "input_format",
            "output_format",
            "sample_input",
            "sample_output",
        ):
            if not isinstance(task[field], str) or not task[field].strip():
                raise AssertionError(f"{task_id}: empty field {field}")

        tests = task["tests"]
        if len(tests) != 6:
            raise AssertionError(f"{task_id}: expected 6 tests, got {len(tests)}")
        if task["sample_input"] != tests[0]["input"]:
            raise AssertionError(f"{task_id}: sample_input is not the first test input")
        if task["sample_output"] != tests[0]["output"]:
            raise AssertionError(f"{task_id}: sample_output is not the first test output")

        solver = solvers[task_id]
        seen: set[str] = set()
        for index, case in enumerate(tests, start=1):
            if tuple(case) != TEST_KEYS:
                raise AssertionError(f"{task_id} test {index}: unexpected keys {tuple(case)}")
            if not case["input"].strip():
                raise AssertionError(f"{task_id} test {index}: empty input")
            if not case["input"].isascii():
                raise AssertionError(f"{task_id} test {index}: input must be ASCII")
            if case["input"] in seen:
                raise AssertionError(f"{task_id} test {index}: duplicate input")
            seen.add(case["input"])
            expected = solver(case["input"]).strip("\n")
            if not expected:
                raise AssertionError(f"{task_id} test {index}: empty expected output")
            if case["output"] != expected:
                raise AssertionError(
                    f"{task_id} test {index}: output mismatch "
                    f"({case['output']!r} != {expected!r})"
                )

        if task["sample_output"] != solver(task["sample_input"]).strip("\n"):
            raise AssertionError(f"{task_id}: sample output mismatch")


def validate_file(tasks: list[dict], solvers: dict[str, Callable[[str], str]]) -> None:
    loaded = json.loads(OUT.read_text(encoding="utf-8"))
    if loaded != tasks:
        raise AssertionError("written JSON does not round-trip to the generated tasks")
    if len(loaded) != 25:
        raise AssertionError("generated JSON must contain exactly 25 tasks")
    if any("exam" in item for item in loaded):
        raise AssertionError("generated JSON must not contain an exam key")
    validate_tasks(loaded, solvers)


def print_summary() -> None:
    print(f"wrote {OUT}")
    print(f"tasks: {len(SPECS)}")
    for course in COURSES:
        count = sum(1 for task in SPECS if task["block"] == course.block)
        print(f"  {course.block} / {course.title}: {count}")
    print(f"tests: {sum(len(task['tests']) for task in SPECS)}")
    print("validation: OK")


def main() -> None:
    build_sql()
    build_sql_advanced()
    build_geospatial()
    build_time_series()
    build_ethics()
    validate_tasks(SPECS, SOLVERS)
    OUT.write_text(
        json.dumps(SPECS, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    validate_file(SPECS, SOLVERS)
    print_summary()


if __name__ == "__main__":
    main()
