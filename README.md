# Экзамен: Абрамян, CodeWars, Kaggle

Настольное экзаменационное приложение на Python/FastAPI с тремя офлайн-экзаменами,
скрытыми тестами и нативным прокторингом для Windows и Linux.

Студент выбирает один из трёх экзаменов. Абрамян — **5 задач / 30 минут**,
CodeWars — **билет из 10 задач / 60 минут** из пула 150 задач
(3 × 8 kyu, 3 × 7 kyu, 2 × 6 kyu, 2 × 5 kyu), Kaggle Learn — **17 задач / 90 минут**,
по одной из каждого из 17 курсов. На каждую задачу даётся **15 попыток**.
В экзаменах Абрамяна и CodeWars решение можно писать на **Python или JavaScript**,
в Kaggle Learn — только на Python. В редакторе есть калькулятор и краткие
методические подсказки для сложных задач.
Проверка автоматическая: показывается количество пройденных тестов и разбор только
первого проваленного теста. Для отладки можно печатать значения: строки
`print("DEBUG:", ...)` не учитываются при проверке, а вывод Kaggle-задач
показывается под условием. Все условия заданий — на русском языке; имена функций
и элементов кода сохраняются как в оригинале. Точные задания Kaggle Learn
переписаны как самостоятельные: «Что дано», «Что нужно сделать», «Пример» и
«Что проверяется».

## Три экзамена

| Экзамен | Разделы | Задач | Билет | Время |
|---|---|---|---:|---:|
| Абрамян | Целые числа, условия, циклы, процедуры, последовательности | 100 | 5 | 30 мин |
| CodeWars-style | 8 kyu, 7 kyu, 6 kyu, 5 kyu | 150 | 10 | 60 мин |
| Kaggle Learn | 17 курсов: Python, Pandas, SQL, ML, NLP, CV, DL и другие | 113 | 17 | 90 мин |

Задачи CodeWars — **адаптации реальных кат**: студент пишет функцию, которая
возвращает результат через `return`, а скрытые тесты вызывают её с разными
аргументами. Kaggle Learn собран из двух источников: точные exercise-задания
курсов Python и Intro to Programming (проверяются настоящими
`learntools`-чекерами Kaggle, Apache 2.0) и оригинальные офлайн-адаптации
остальных 15 курсов. Для Kaggle в sandbox доступен `pandas`, а входные данные
подаются как file-like объект `dataset`:

```python
import pandas as pd

df = pd.read_csv(dataset)
print(df.shape[0], df.shape[1])
```

Для заданий Python и Intro to Programming работает notebook-режим: студент
дописывает starter-код, а скрытая проверка `q.check()` выполняется в runner через
vendored-пакет `learntools`.

## Запуск из исходников

Нужен Python 3.12+ и [uv](https://docs.astral.sh/uv/).

```bash
uv sync --extra dev
uv run abramyan-exam          # настольный киоск
uv run abramyan-exam --web    # обычная веб-версия
```

Полезные флаги:

```bash
uv run abramyan-exam --self-test      # окружение, браузер, три экзамена
uv run abramyan-exam --web --no-browser --port 8000
uv run abramyan-exam --no-guard       # отладка без нативной блокировки клавиатуры
uv run abramyan-exam --browser "C:\Program Files\Google\Chrome\Application\chrome.exe"
```

Приложение хранит SQLite-базу, токен преподавателя и browser-профиль в каталоге
`exam-data` рядом с бинарником. При per-user установке на Linux данные лежат в
`~/.local/share/abramyan-exam-data`; при системном `.deb` — в
`~/.local/share/abramyan-exam`, если `/usr/lib` недоступен для записи.

## Настольный режим и прокторинг

Настольный режим — это локальный сервер на `127.0.0.1` плюс браузер, запущенный
в kiosk-режиме с отдельным временным профилем. Никаких Python/Node/Electron
зависимостей у пользователя нет.

### macOS

Запуск на macOS поддерживается в режиме best-effort: приложение ищет Chrome,
Chromium, Edge, Brave или Firefox в `/Applications` и `~/Applications`. Нативный
guard здесь focus-only (`FallbackGuard`): клавиатура и указатель не блокируются
на уровне ОС, но потеря фокуса окна по-прежнему приводит к бану.

### Windows

- низкоуровневый keyboard hook блокирует `Alt+Tab`, `Alt+F4`, `Win`, `F1–F12`,
  `Ctrl+W/T/N/R/S/P/U/L/J/H`, `Ctrl+Shift+I/J/C`, `Ctrl+Tab`, `Ctrl+1…9`,
  `PrintScreen` и другие сочетания;
- mouse hook не пропускает клики вне окна экзамена — панель задач, меню Пуск,
  другие окна;
- foreground watchdog проверяет активное окно каждые 120 мс; потеря фокуса →
  бан и принудительный возврат окна;
- окно экзамена поднимается поверх остальных.

### Linux X11

- приложение делает best-effort `XGrabKey` только для опасных сочетаний
  (`Alt+Tab`, `Super`, `Alt+F4`, `Ctrl+W`, функциональные клавиши и т. п.);
  обычный ввод и указатель продолжают идти в браузер;
- если оконный менеджер уже занял сочетание, приложение не может его
  перехватить; срабатывает EWMH-watchdog по `_NET_ACTIVE_WINDOW`, который
  возвращает окно и банит попытку;
- нужен сеанс **X11/Xorg**, а не Wayland.

### Wayland и веб-версия

Wayland не разрешает приложению глобально перехватывать клавиатуру. В этом
режиме приложение честно показывает предупреждение: `Alt+Tab` не блокируется,
но потеря фокуса всё равно приводит к мгновенному бану. Для жёсткого киоска
используйте X11-сеанс. В обычной веб-версии работают Fullscreen API, Keyboard
Lock (в Chrome/Edge на localhost/HTTPS) и JS-перехват клавиш.

### Что не может ни одно веб-приложение

`Ctrl+Alt+Del`, Secure Attention Sequence, `Win+L`, переход на виртуальную
консоль и часть системных сочетаний обрабатываются ОС/ядром до приложения.
Для экзамена с высокими ставками дополнительно настройте политику ОС или
киоск-оболочку. Приложение закрывает всё, что может закрыть пользовательский
процесс без прав администратора.

Если процесс приложения завершить принудительно (Task Manager на Windows,
`kill` на Linux), kiosk-браузер на Windows будет убит Job Object, а на Linux
может остаться открытым до ручного закрытия. Ни одно пользовательское
приложение не может запретить завершение своего процесса; для этого нужен
киоск-режим ОС.

### Бан

- выход из полноэкранного режима / kiosk;
- потеря фокуса окна (`focus_lost`), `Alt+Tab`;
- `visibilitychange` и `pagehide`;
- вторая вкладка (`duplicate_tab`);
- закрытие браузера (`browser_closed`);
- отсутствие heartbeat более 35 секунд;
- принудительное завершение преподавателем (`teacher_aborted`).

Сервер — источник истины: таймер, попытки, статус и бан хранятся в SQLite, а не
в браузере. После бана результаты недоступны, новые запуски кода отклоняются.

## Преподаватель

В веб-версии адрес и токен печатаются в консоль:

```text
http://127.0.0.1:8000/teacher?token=...
```

В киоске откройте ссылку «Панель преподавателя» внизу стартовой страницы и
введите токен. Токен хранится в `exam-data/.teacher-token`; его можно задать
через `EXAM_TEACHER_TOKEN`.

Панель показывает все попытки, экзамен, задачи, число пройденных тестов, причину
бана и позволяет выгрузить CSV. Кнопка «Закрыть приложение» в киоске завершает
активные экзамены с причиной `teacher_aborted`.

## Сборка

### Windows

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
powershell -ExecutionPolicy Bypass -File scripts\package_windows.ps1
```

Результаты:

- `release/abramyan-exam-windows-x86_64.exe` — портативный файл;
- `release/abramyan-exam-windows-x86_64.zip` — портативный архив;
- `release/abramyan-exam-windows-x86_64-user-installer.zip` — установщик без
  прав администратора (PowerShell, `%LOCALAPPDATA%\Programs\AbramyanExam`);
- `release/abramyan-exam-windows-x86_64-setup.exe` — per-user установщик Inno
  Setup, если установлен `ISCC.exe`.

### Linux

Сборка выполняется в Linux или WSL Ubuntu:

```bash
bash scripts/build_linux.sh
bash scripts/package_linux.sh
```

Результаты:

- `release/abramyan-exam-linux-x86_64` — портативный ELF;
- `release/abramyan-exam-linux-x86_64.tar.gz` — архив с `install-user.sh`,
  который ставит приложение в `~/.local` без root;
- `release/abramyan-exam_1.7.2_amd64.deb` — системный пакет (требует root).

Целевая машина Linux: x86_64, glibc 2.35+. Нужен установленный Chrome, Chromium,
Edge или Firefox. Права администратора для запуска портативной версии не нужны.

Проверка собранного артефакта:

```bash
bash scripts/smoke_artifact.sh
```

## Переменные окружения

| Переменная | По умолчанию | Значение |
|---|---|---|
| `EXAM_PORT` | `0` в киоске, `8000` в web | Порт локального сервера |
| `EXAM_DATA_DIR` | рядом с бинарником | SQLite, токен, профиль браузера |
| `EXAM_TEACHER_TOKEN` | генерируется | Токен панели преподавателя |
| `EXAM_MINUTES` | из экзамена | Переопределить длительность |
| `EXAM_ATTEMPTS` | из экзамена | Переопределить лимит (по умолчанию 15) |
| `EXAM_RUN_TIMEOUT` | `4` | Секунд на один тест (Kaggle: 8, notebook: 25) |
| `EXAM_RUN_BUDGET` | `20` | Секунд на весь запуск (Kaggle: 30) |
| `EXAM_RUNNER_MEMORY_MB` | `768` | Лимит RSS процесса runner, МБ |
| `EXAM_HEARTBEAT_GRACE` | `35` | Секунд без heartbeat до бана |
| `EXAM_BROWSER` | автоопределение | Путь к Chrome/Chromium/Firefox |
| `EXAM_GUARD` | `1` | Нативная блокировка клавиатуры |
| `EXAM_BWRAP` | `0` | Linux: `1` включает bubblewrap-изоляцию runner |

## Задачи и тесты

Каталоги:

- `app/content/tasks.json` — 100 задач Абрамяна, 800 тестов;
- `app/content/tasks_codewars.json` — 150 задач CodeWars, 900 тестов;
- `app/content/tasks_kaggle_learn.json` — 113 задач Kaggle Learn (38 точных и 75
  адаптированных), 17 курсов;
- `app/content/exams.json` — манифест трёх экзаменов.

Генераторы и эталонные решения: `build_tests.py`, `build_codewars_pack.py`,
`build_codewars_{8,7,6,5}kyu.py`, `build_codewars_{8,7,6,5}kyu_more.py`,
`scripts/build_codewars_pool.py`, `build_kaggle_adapted_*.py`,
`scripts/import_kaggle_learn.py` и `scripts/build_kaggle_learn_pack.py`.
В поставляемом бинарнике эталонных решений нет: только входы и ожидаемые выходы.
Сравнение токенное, с допуском `1e-6` для чисел; лишний вывод без префикса
`DEBUG:` считается ошибкой. CodeWars-задания проверяют возвращаемое значение
функции через JSON-сериализацию результата. Python запускается в отдельном
процессе sandbox, JavaScript — в изолированном V8 через `mini-racer` с
ограничением времени и памяти. Notebook-задания проверяются скрытым кодом
`q.check()` и не содержат тестовых пар в JSON.

Пересборка точных заданий Kaggle Learn требует checkout `Kaggle/learntools`:

```bash
git clone --depth 1 https://github.com/Kaggle/learntools.git /tmp/learntools
uv run python scripts/import_kaggle_learn.py --learntools /tmp/learntools
uv run python scripts/build_kaggle_learn_pack.py
```

## Sandbox

Студенческий код запускается отдельным процессом `exam-runner`:

- запрещены опасные builtins (`open`, `exec`, `eval`, `compile`, `globals`, …);
- запрещены dunder-атрибуты и dunder-имена;
- разрешены `math`, `collections`, `itertools`, `functools`, `re`, `string`,
  `heapq`, `bisect`, `operator`, `pandas`, `sqlite3`, `csv`, `datetime`,
  `decimal`, `json`, `textwrap`, `unicodedata`;
- у `pandas` доступен только `read_csv(dataset)`; файловые `read_*`, `pd.io`,
  `pd.core`, `read_pickle` и т. п. заблокированы;
- в notebook-режиме студент не может импортировать `pandas`/`sqlite3` и получает
  урезанный набор builtins, чтобы не читать файлы через setup-переменные;
- `RLIMIT_CPU`, `RLIMIT_AS` (768 МБ), `RLIMIT_FSIZE`, `RLIMIT_NPROC`;
- на Windows runner помещается в Job Object с лимитом памяти и
  kill-on-close, поэтому завершение приложения убивает и его потомков;
- таймаут на тест и общий бюджет запуска;
- ограничение вывода 64 КБ;
- минимальное окружение и временный рабочий каталог.

Это ресурсный sandbox, а **не граница безопасности**. Python-код в принципе
может обойти allowlist; на Linux для жёсткой изоляции включите `EXAM_BWRAP=1`
(нужен `bubblewrap`), либо запускайте экзамен в отдельной ВМ/под отдельным
пользователем. На Windows файловая изоляция ограничена: не храните на
экзаменационной машине чужие секреты, используйте отдельную учётную запись и
киоск-политику ОС. Токен преподавателя и скрытые тесты не должны быть доступны
студенту через файловый менеджер — kiosk это блокирует, но determined-код может
попытаться обойти sandbox.

## Тесты и качество

```bash
uv run pytest
uvx ruff check app tests scripts
node --check app/static/exam.js
```

Покрываются API трёх экзаменов, миграции SQLite, desktop-эндпоинты, sandbox,
pandas-задачи, notebook-проверки Kaggle Learn, правила нативного прокторинга и
целостность трёх паков задач.

## Структура

```text
app/
  main.py              FastAPI-роуты, desktop-эндпоинты, панель преподавателя
  desktop_shell/       киоск, запуск браузера, нативный guard Windows/X11
  db.py                SQLite: сессии, попытки, события
  exam.py              выбор билета, view-модели
  executor.py          запуск тестов через sandbox
  sandbox_runner.py    отдельный исполнитель кода
  tasks.py             загрузка манифеста и трёх паков
  content/             exams.json, задачи, тесты, генераторы
  templates/           Jinja-шаблоны
  static/              CSS, JS, CodeMirror, иконка
installer/             per-user установщики Windows/Linux, Inno Setup
scripts/               сборка, упаковка, smoke-тесты
tests/                 pytest
.opencode/             ECC и design skills, notices
```

## Лицензии и источники

- Задачи Абрамяна: М. Э. Абрамян, «1000 задач по программированию», часть I
  (Ростов-на-Дону, 2004), первые 20 задач групп `Integer`, `If`, `For`, `Proc`,
  `Series`.
- CodeWars и Kaggle — товарные знаки соответствующих владельцев. Задания
  CodeWars и адаптации 15 курсов оригинальные и офлайн; задания Python и Intro to
  Programming основаны на exercise-тетрадках Kaggle Learn и проверяются
  `learntools` (Apache 2.0, source commit
  `e9ba66dc899d3e17b80d3a1b9a5d29f430d310cb`).
- CodeMirror 5.65.18 — MIT, файлы и лицензия в `app/static/vendor/codemirror/`.
- Сторонние компоненты перечислены в `installer/THIRD-PARTY.md`.

## Skills

В проект установлены курированные skills из [ECC](https://github.com/affaan-m/ECC)
(см. `.opencode/ECC-NOTICE.md`) и design skills `hallmark`, `unslop`,
`ui-ux-pro-max` (см. `.opencode/SKILLS-NOTICE.md`). Они нужны только для
разработки и не входят в пользовательский бинарник.
