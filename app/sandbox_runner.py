"""Standalone sandbox used to execute a student's Python solution.

This file is intentionally dependency-free: it is also packaged as a separate
PyInstaller executable so the frozen exam binary can run submitted code without
requiring Python on the target Linux machine.

Usage::

    exam-runner solution.py input.txt
"""

from __future__ import annotations

import ast
import builtins
import contextlib
import importlib
import io
import json
import os
import re
import sys
import traceback
from pathlib import Path
from types import ModuleType, SimpleNamespace

# Student code may use these libraries. pandas/numpy are intentionally allowed
# for the Kaggle-style exam; this namespace is a resource sandbox, not a
# hardened security boundary against a determined attacker.
ALLOWED_IMPORTS = {
    "math",
    "collections",
    "itertools",
    "functools",
    "re",
    "string",
    "heapq",
    "bisect",
    "operator",
    "pandas",
    "sqlite3",
    "csv",
    "datetime",
    "decimal",
    "json",
    "textwrap",
    "unicodedata",
}
BLOCKED_PANDAS = {
    "ExcelFile",
    "HDFStore",
    "compat",
    "core",
    "io",
    "plotting",
    "testing",
    "tseries",
    "util",
    "read_clipboard",
    "read_excel",
    "read_feather",
    "read_fwf",
    "read_gbq",
    "read_hdf",
    "read_html",
    "read_json",
    "read_orc",
    "read_parquet",
    "read_pickle",
    "read_sas",
    "read_spss",
    "read_sql",
    "read_sql_query",
    "read_sql_table",
    "read_stata",
    "read_table",
    "read_xml",
    "eval",
    "exec",
}
MAX_OUTPUT = 64 * 1024
FORBIDDEN_NAMES = {
    "__import__",
    "__builtins__",
    "open",
    "exec",
    "eval",
    "compile",
    "globals",
    "locals",
    "vars",
    "dir",
    "getattr",
    "setattr",
    "delattr",
    "breakpoint",
    "help",
    "exit",
    "quit",
}
SAFE_BUILTINS = {
    "abs": abs,
    "all": all,
    "any": any,
    "ascii": ascii,
    "bin": bin,
    "bool": bool,
    "bytearray": bytearray,
    "bytes": bytes,
    "chr": chr,
    "complex": complex,
    "dict": dict,
    "divmod": divmod,
    "enumerate": enumerate,
    "filter": filter,
    "float": float,
    "format": format,
    "frozenset": frozenset,
    "hex": hex,
    "int": int,
    "isinstance": isinstance,
    "issubclass": issubclass,
    "iter": iter,
    "len": len,
    "list": list,
    "map": map,
    "max": max,
    "min": min,
    "next": next,
    "object": object,
    "oct": oct,
    "ord": ord,
    "pow": pow,
    "print": print,
    "range": range,
    "reversed": reversed,
    "round": round,
    "set": set,
    "slice": slice,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "type": type,
    "zip": zip,
    "super": super,
    "property": property,
    "staticmethod": staticmethod,
    "classmethod": classmethod,
    "hasattr": hasattr,
    "callable": callable,
    "hash": hash,
    "id": id,
    "repr": repr,
    "True": True,
    "False": False,
    "None": None,
    "ArithmeticError": ArithmeticError,
    "Exception": Exception,
    "IndexError": IndexError,
    "KeyError": KeyError,
    "RuntimeError": RuntimeError,
    "StopIteration": StopIteration,
    "TypeError": TypeError,
    "ValueError": ValueError,
    "ZeroDivisionError": ZeroDivisionError,
    "__build_class__": builtins.__build_class__,
}


class OutputLimitError(RuntimeError):
    pass


class LimitedWriter(io.TextIOBase):
    def __init__(self, target: io.TextIOBase, limit: int) -> None:
        self.target = target
        self.limit = limit
        self.written = 0

    def write(self, text: str) -> int:
        if not isinstance(text, str):
            text = str(text)
        self.written += len(text)
        if self.written > self.limit:
            raise OutputLimitError("output limit exceeded")
        return self.target.write(text)

    def flush(self) -> None:
        self.target.flush()

    def isatty(self) -> bool:
        return False


def check_ast(tree: ast.AST, *, notebook: bool = False) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in ALLOWED_IMPORTS:
                    raise PermissionError(f"import {alias.name} is not allowed")
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module not in ALLOWED_IMPORTS:
                raise PermissionError(f"import from {module} is not allowed")
            for alias in node.names:
                if alias.name.startswith("_"):
                    raise PermissionError("private imports are not allowed")
                # ``from pandas import read_pickle`` would bypass the SafePandas
                # proxy, so reject the same helpers that the proxy blocks.
                if module == "pandas" and (
                    alias.name == "*"
                    or alias.name in BLOCKED_PANDAS
                    or (alias.name.startswith("read_") and alias.name != "read_csv")
                ):
                    raise PermissionError(f"import {alias.name} from pandas is not allowed")
                if module == "operator" and alias.name in {"attrgetter", "methodcaller"}:
                    raise PermissionError(f"import {alias.name} is not allowed")
        elif isinstance(node, ast.Name):
            if node.id == "____":
                continue
            if (node.id.startswith("__") and node.id != "__name__") or node.id in FORBIDDEN_NAMES:
                raise PermissionError(f"name {node.id} is not allowed")
        elif isinstance(node, ast.Attribute):
            attr = node.attr
            if attr.startswith("_"):
                raise PermissionError("private attributes are not allowed")
            if attr in {
                "methodcaller", "attrgetter", "set_authorizer", "setlimit", "setconfig",
                "load_extension", "enable_load_extension", "backup", "deserialize",
                "f_globals", "f_locals", "f_builtins", "f_back", "gi_frame", "cr_frame",
                "ag_frame", "tb_frame", "format_map",
            }:
                raise PermissionError(f"attribute {attr} is not allowed")
            if attr.startswith("to_") or attr in {"save", "savefig", "write", "writelines"}:
                raise PermissionError(f"attribute {attr} is not allowed")
            if notebook and (attr == "read_csv" or attr.startswith("read_")):
                raise PermissionError(f"attribute {attr} is not allowed")
        elif notebook and isinstance(node, ast.ClassDef):
            raise PermissionError("custom classes are not allowed in notebook checks")


def apply_limits() -> None:
    try:
        import resource
    except ImportError:
        return
    limits = [
        (resource.RLIMIT_CPU, (10, 10)),
        (resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024)),
        (resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024)),
        (resource.RLIMIT_CORE, (0, 0)),
        (resource.RLIMIT_NPROC, (4, 4)),
    ]
    for which, value in limits:
        try:
            resource.setrlimit(which, value)
        except (ValueError, OSError):
            pass


def restrict_runtime(tree: ast.AST, *, notebook: bool = False) -> None:
    """Apply additional I/O checks inside this single-use runner process."""
    sys.dont_write_bytecode = True
    # Load approved libraries before closing file access. Notebook setup and
    # its course assets have already been loaded by the trusted runner.
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
    if notebook:
        imports.difference_update({"pandas", "sqlite3"})
    for name in imports & ALLOWED_IMPORTS:
        importlib.import_module(name)

    library_roots = [Path(sys.base_prefix, "Lib"), Path(sys.prefix, "Lib", "site-packages")]
    if hasattr(sys, "_MEIPASS"):
        library_roots = [Path(sys._MEIPASS)]
    elif os.name == "posix":
        library_roots = [
            Path(prefix, "lib", f"python{sys.version_info.major}.{sys.version_info.minor}")
            for prefix in {sys.base_prefix, sys.prefix}
        ]
    library_roots = [path.resolve() for path in library_roots]

    def audit(event: str, args: tuple) -> None:
        if event == "open":
            path, mode, flags = args
            writable = flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            if not writable and isinstance(path, str):
                # pandas and the standard library import some modules lazily.
                source = Path(path).resolve()
                if (
                    source.suffix in {".py", ".pyc", ".pyd", ".so", ".zip"}
                    and "learntools" not in source.parts
                    and any(source.is_relative_to(root) for root in library_roots)
                ):
                    return
            raise PermissionError("file access is not allowed")
        if event.startswith(("socket.", "subprocess.", "ctypes.", "winreg.", "shutil.")):
            raise PermissionError("system access is not allowed")
        if event in {
            "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.kill",
            "os.startfile", "os.chdir", "os.remove", "os.rename", "os.link", "os.symlink",
            "os.mkdir", "os.rmdir", "os.chmod", "os.listdir", "os.scandir", "os.truncate",
            "sqlite3.load_extension", "sqlite3.enable_load_extension",
        }:
            raise PermissionError("system access is not allowed")
        if event == "sqlite3.connect" and args[0] != ":memory:":
            raise PermissionError("file databases are not allowed")

    sys.addaudithook(audit)


def memory_database(database: str):
    """Keep SQL exercises in memory, including attached and temporary tables."""
    import sqlite3

    if type(database) is not str or database != ":memory:":
        raise PermissionError("only sqlite3.connect(':memory:') is allowed")
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA temp_store=MEMORY")
    connection.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
    denied = {sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH}

    def authorize(action, name, value, schema, source):
        if action in denied or (action == sqlite3.SQLITE_PRAGMA and value is not None):
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    connection.set_authorizer(authorize)
    return connection


def public_module(name: str) -> SimpleNamespace:
    """Export public helpers without handing the submission a live module."""
    if name == "sqlite3":
        import sqlite3

        return SimpleNamespace(
            connect=memory_database, Row=sqlite3.Row, Error=sqlite3.Error,
            OperationalError=sqlite3.OperationalError, IntegrityError=sqlite3.IntegrityError,
        )
    module = importlib.import_module(name)
    return SimpleNamespace(**{
        key: value for key, value in vars(module).items()
        if not key.startswith("_") and not isinstance(value, ModuleType)
        and key not in {"attrgetter", "methodcaller"}
    })


def build_globals(data: str) -> dict[str, object]:
    lines = data.splitlines()
    dataset = io.StringIO(data)

    def sandbox_input(prompt: str = "") -> str:
        # Prompts are intentionally discarded: they must not pollute stdout.
        if not lines:
            raise EOFError("not enough input data")
        return lines.pop(0)

    pandas_module: object | None = None

    def safe_pandas() -> object:
        nonlocal pandas_module
        if pandas_module is None:
            pandas_module = importlib.import_module("pandas")

        class SafePandas:
            def read_csv(self, file, *args, **kwargs):
                if file is not dataset:
                    raise PermissionError(
                        "read_csv accepts only the provided dataset object"
                    )
                dataset.seek(0)
                return pandas_module.read_csv(dataset, *args, **kwargs)

            def __getattr__(self, name: str):
                if name.startswith(("_", "read_")) or name in BLOCKED_PANDAS:
                    raise AttributeError(f"pandas.{name} is not available")
                value = getattr(pandas_module, name)
                if isinstance(value, ModuleType):
                    raise AttributeError(f"pandas.{name} is not available")
                return value

        return SafePandas()

    def sandbox_import(
        name: str,
        globals_: dict[str, object] | None = None,
        locals_: dict[str, object] | None = None,
        fromlist: tuple[str, ...] = (),
        level: int = 0,
    ) -> object:
        del globals_, locals_, fromlist
        if level:
            raise PermissionError("relative imports are not allowed")
        root = name.split(".", 1)[0]
        if root not in ALLOWED_IMPORTS:
            raise PermissionError(f"import {name} is not allowed")
        if root == "pandas":
            if name != "pandas":
                raise PermissionError("pandas submodules are not allowed")
            return safe_pandas()
        return public_module(name)

    safe = dict(SAFE_BUILTINS)
    safe["input"] = sandbox_input
    safe["__import__"] = sandbox_import
    # ``dataset`` is the raw test input as a fresh CSV file-like object. It lets
    # Kaggle-style tasks use ``pandas.read_csv(dataset)`` without exposing
    # ``open``, ``io`` or the real filesystem.
    safe["dataset"] = dataset
    return {"__builtins__": safe, "__name__": "__main__"}


def _add_learntools_path() -> None:
    if getattr(sys, "_MEIPASS", None):
        sys.path.insert(0, str(Path(sys._MEIPASS)))
        return
    vendor = Path(__file__).resolve().parent / "content" / "kaggle_learn"
    if vendor.exists():
        sys.path.insert(0, str(vendor))


_PLACEHOLDER_RE = re.compile(
    r"<learntools\.core\.constants\.PlaceholderValue object at 0x[0-9a-fA-F]+>"
)


def _clean_message(text: str) -> str:
    """Hide internal object reprs and memory addresses from the student."""
    text = _PLACEHOLDER_RE.sub("____", text)
    text = re.sub(r" at 0x[0-9a-fA-F]+", "", text)
    return text[:2000]


def _notebook_import(
    name: str,
    globals_: dict[str, object] | None = None,
    locals_: dict[str, object] | None = None,
    fromlist: tuple[str, ...] = (),
    level: int = 0,
) -> object:
    """Notebook tasks only need small stdlib modules.

    pandas/sqlite3 stay available to the trusted setup code and hidden check,
    but not to the student, so a submission cannot read files from disk.
    """
    del globals_, locals_, fromlist
    if level:
        raise PermissionError("relative imports are not allowed")
    root = name.split(".", 1)[0]
    if root not in ALLOWED_IMPORTS or root in {"pandas", "sqlite3"}:
        raise PermissionError(f"import {name} is not allowed")
    return public_module(name)


def run_notebook(task_path: Path) -> int:
    """Run one Kaggle Learn exercise check and print a JSON outcome."""
    _add_learntools_path()
    payload = json.loads(task_path.read_text(encoding="utf-8"))
    student = str(payload.get("student", ""))
    setup = str(payload.get("setup", ""))
    check = str(payload.get("check", ""))
    qname = str(payload.get("qname", "q1"))
    try:
        tree = ast.parse(student, filename="solution.py")
        check_ast(tree, notebook=True)
        compile(tree, "solution.py", "exec")
    except (SyntaxError, PermissionError) as exc:
        print(
            json.dumps(
                {
                    "passed": False,
                    "message": f"{type(exc).__name__}: {exc}",
                    "stdout": "",
                },
                ensure_ascii=False,
            )
        )
        return 0

    try:
        from learntools.core import problem_view, tracking
    except Exception as exc:  # noqa: BLE001
        print(
            json.dumps(
                {
                    "passed": False,
                    "message": f"learntools unavailable: {type(exc).__name__}: {exc}",
                    "stdout": "",
                },
                ensure_ascii=False,
            )
        )
        return 0

    messages: list[str] = []
    problem_view.display = lambda value: messages.append(str(value))
    namespace: dict[str, object] = {"__name__": "__main__"}
    output = io.StringIO()
    limited = LimitedWriter(output, MAX_OUTPUT)
    safe_builtins = dict(SAFE_BUILTINS)
    safe_builtins["__import__"] = _notebook_import
    safe_builtins["input"] = lambda prompt="": ""
    apply_limits()
    try:
        with contextlib.redirect_stdout(limited):
            exec(setup, namespace)  # noqa: S102 - trusted exercise setup
            # Setup output is noise; keep only what the student prints.
            output.seek(0)
            output.truncate(0)
            limited.written = 0
            # Keep grading objects in the runner. The notebook only needs its
            # starter variables and the documented exercise callbacks.
            question = namespace[qname]
            if check.strip() != f"{qname}.check()":
                raise ValueError("unexpected notebook check")
            for name in tuple(namespace):
                if re.fullmatch(r"q\d+", name):
                    namespace.pop(name)
            for name in (
                "binder",
                "pd",
                "pandas",
                "np",
                "numpy",
                "builtins",
                "os",
                "sys",
                "open",
                "eval",
                "exec",
            ):
                namespace.pop(name, None)
            # The trusted final check runs once, even if a starter contains a
            # check call, the student omits it, or the variable is reassigned.
            student_question = SimpleNamespace(check=lambda: None)
            if hasattr(question, "store_original_ids"):
                student_question.store_original_ids = question.store_original_ids
            namespace[qname] = student_question
            namespace["__builtins__"] = safe_builtins
            restrict_runtime(tree, notebook=True)
            exec(compile(tree, "solution.py", "exec"), namespace)  # noqa: S102
            question.check()
        passed = bool(
            question is not None
            and getattr(question, "_last_outcome", None)
            == tracking.OutcomeType.PASS
        )
        result = {
            "passed": passed,
            "message": _clean_message(messages[-1]) if messages else "",
            "stdout": output.getvalue()[-4000:],
        }
    except BaseException as exc:  # noqa: BLE001
        result = {
            "passed": False,
            "message": _clean_message(f"{type(exc).__name__}: {exc}"),
            "stdout": output.getvalue()[-4000:],
        }
    print(json.dumps(result, ensure_ascii=False))
    return 0


def _js_wrapper(code: str, raw: str, entry_point: str = "") -> str:
    """Compile the submission in its own scope, separate from the result channel."""
    if entry_point and not entry_point.isidentifier():
        raise ValueError("invalid entry point")
    source = code + (f"\n;return {entry_point};" if entry_point else "")
    raw_input = "" if entry_point else raw
    arguments = json.dumps(json.loads(raw)) if entry_point else "null"
    return f"""
(() => {{
  const stringify = JSON.stringify;
  const apply = Reflect.apply;
  const args = {arguments};
  const lines = {json.dumps(raw_input)}.split(/\\r?\\n/);
  let position = 0;
  let output = "";
  const input = () => position < lines.length ? lines[position++] : "";
  function format(value) {{
    if (value === true) return "True";
    if (value === false) return "False";
    return String(value);
  }}
  function print(...values) {{
    if (output.length >= 60000) return;
    let text = values.map(format).join(" ");
    if (text.length > 4000) text = text.slice(0, 4000) + "... [обрезано]";
    output += text + "\\n";
  }}
  const student = new Function("input", "print", "console", {json.dumps(source)});
  const fn = student(input, print, {{ log: print, error: print }});
  const result = args === null ? "" : stringify(apply(fn, null, args));
  return stringify({{ __proto__: null, result, stdout: output.slice(0, -1) }});
}})();
"""


def _js_error_line(exc: BaseException) -> str:
    text = str(exc)
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(
            (
                "SyntaxError:",
                "Error:",
                "TypeError:",
                "ReferenceError:",
                "RangeError:",
                "EvalError:",
                "URIError:",
            )
        ):
            return stripped
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[0] if lines else type(exc).__name__


def run_js(code_path: Path, input_path: Path, entry_point: str = "") -> int:
    """Evaluate a JavaScript submission in the embedded V8 isolate."""
    try:
        from py_mini_racer import (
            JSEvalException,
            JSParseException,
            JSTimeoutException,
            MiniRacer,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"JS runtime unavailable: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    try:
        code = code_path.read_text(encoding="utf-8")
        raw = input_path.read_text(encoding="utf-8")
        context = MiniRacer()
        value = context.eval(
            _js_wrapper(code, raw, entry_point),
            timeout=8000,
            max_memory=256 * 1024 * 1024,
        )
        payload = json.loads(value)
        if entry_point:
            if len(value) > MAX_OUTPUT:
                raise OutputLimitError("output limit exceeded")
            print(value)
        else:
            print(str(payload.get("stdout", ""))[:MAX_OUTPUT])
        return 0
    except OutputLimitError:
        print("output limit exceeded", file=sys.stderr)
        return 67
    except JSTimeoutException:
        print("Превышено время выполнения JavaScript.", file=sys.stderr)
        return 124
    except JSParseException as exc:
        print(_js_error_line(exc), file=sys.stderr)
        return 65
    except JSEvalException as exc:
        message = _js_error_line(exc)
        print(message, file=sys.stderr)
        return 65 if message.startswith("SyntaxError:") else 70
    except BaseException as exc:  # noqa: BLE001
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


def _force_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    _force_utf8()
    if len(sys.argv) == 3 and sys.argv[1] == "--notebook":
        return run_notebook(Path(sys.argv[2]))
    if len(sys.argv) == 4 and sys.argv[1] == "--js":
        return run_js(Path(sys.argv[2]), Path(sys.argv[3]))
    if len(sys.argv) == 5 and sys.argv[1] == "--js-function":
        return run_js(Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[2])
    entry_point = ""
    if len(sys.argv) == 5 and sys.argv[1] == "--function":
        entry_point = sys.argv[2]
        code_path, input_path = sys.argv[3:5]
    elif len(sys.argv) == 3:
        code_path, input_path = sys.argv[1:3]
    else:
        print(
            "usage: exam-runner solution.py input.txt | --function entry solution.py input.json | "
            "--js solution.js input.txt | "
            "--js-function entry solution.js input.json | --notebook task.json",
            file=sys.stderr,
        )
        return 64
    try:
        with open(code_path, encoding="utf-8") as handle:
            code = handle.read()
        with open(input_path, encoding="utf-8") as handle:
            data = handle.read()
    except OSError as exc:
        print(f"cannot read submission: {exc}", file=sys.stderr)
        return 66

    try:
        tree = ast.parse(code, filename="solution.py")
        check_ast(tree)
        compiled = compile(tree, "solution.py", "exec")
    except (SyntaxError, PermissionError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 65

    output = io.StringIO()
    stdout = LimitedWriter(output, MAX_OUTPUT)
    apply_limits()
    try:
        namespace = build_globals("" if entry_point else data)
        restrict_runtime(tree)
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO()):
            exec(compiled, namespace)  # noqa: S102 - isolated runner
            if entry_point:
                function = namespace.get(entry_point)
                if not callable(function):
                    raise TypeError(f"Функция {entry_point} не определена")
                result = function(*json.loads(data))
                encoded = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if entry_point:
            envelope = json.dumps({"result": encoded, "stdout": output.getvalue()}, ensure_ascii=False)
            if len(envelope) > MAX_OUTPUT:
                raise OutputLimitError
            print(envelope)
        else:
            sys.stdout.write(output.getvalue())
    except OutputLimitError:
        print("output limit exceeded", file=sys.stderr)
        return 67
    except BaseException:  # noqa: BLE001 - report any student failure as runtime error
        traceback.print_exc(file=sys.stderr)
        return 70
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
