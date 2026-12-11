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
import re
import sys
import traceback
from pathlib import Path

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
            if attr.startswith("__"):
                raise PermissionError("dunder attributes are not allowed")
            if attr in {"methodcaller", "attrgetter"}:
                # These helpers build arbitrary method calls, which would let a
                # submission reach blocked methods such as DataFrame.to_csv.
                raise PermissionError(f"attribute {attr} is not allowed")
            if attr.startswith("to_") or attr in {"save", "savefig", "write", "writelines"}:
                raise PermissionError(f"attribute {attr} is not allowed")
            if notebook and (attr == "read_csv" or attr.startswith("read_")):
                raise PermissionError(f"attribute {attr} is not allowed")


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
                if name.startswith("_") or name in BLOCKED_PANDAS:
                    raise AttributeError(f"pandas.{name} is not available")
                return getattr(pandas_module, name)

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
        return importlib.import_module(name)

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
    return importlib.import_module(name)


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
            for name in (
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
            namespace["__builtins__"] = safe_builtins
            exec(compile(tree, "solution.py", "exec"), namespace)  # noqa: S102
            exec(check, namespace)  # noqa: S102 - trusted hidden check
        question = namespace.get(qname)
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
    raw_json = json.dumps(raw, ensure_ascii=False)
    entry = entry_point if entry_point.isidentifier() else ""
    call = ""
    if entry:
        call = (
            "var __args = JSON.parse(__raw);\n"
            f"var __result = {entry}.apply(null, __args);\n"
            "console.log('__EXAM_RESULT__' + __stable(__result));\n"
        )
    return f"""
var __out = [];
var __outSize = 0;
function __format(value) {{
  if (value === true) return 'True';
  if (value === false) return 'False';
  return String(value);
}}
var console = {{
  log: function() {{
    var parts = [];
    for (var i = 0; i < arguments.length; i++) {{
      parts.push(__format(arguments[i]));
    }}
    var text = parts.join(' ');
    if (text.length > 4000) {{
      text = text.slice(0, 4000) + '... [обрезано]';
    }}
    if (__outSize < 60000) {{
      __out.push(text);
      __outSize += text.length + 1;
    }}
  }},
  error: function() {{ console.log.apply(null, arguments); }}
}};
var print = function() {{ console.log.apply(null, arguments); }};
var __raw = {raw_json};
var __lines = String(__raw).split(/\\r?\\n/);
var __inputIndex = 0;
function input() {{
  if (__inputIndex >= __lines.length) return '';
  return __lines[__inputIndex++];
}}
function __stable(value) {{
  if (Array.isArray(value)) {{
    return '[' + value.map(__stable).join(',') + ']';
  }}
  if (value !== null && typeof value === 'object') {{
    return '{{' + Object.keys(value).sort().map(function(key) {{
      return JSON.stringify(key) + ':' + __stable(value[key]);
    }}).join(',') + '}}';
  }}
  return JSON.stringify(value);
}}
{code}
{call}
JSON.stringify({{stdout: __out.join('\\n')}});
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
        print(str(payload.get("stdout", ""))[:MAX_OUTPUT])
        return 0
    except JSTimeoutException:
        print("Превышено время выполнения JavaScript.", file=sys.stderr)
        return 124
    except JSParseException as exc:
        print(_js_error_line(exc), file=sys.stderr)
        return 65
    except JSEvalException as exc:
        print(_js_error_line(exc), file=sys.stderr)
        return 70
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
    if len(sys.argv) != 3:
        print(
            "usage: exam-runner solution.py input.txt | --js solution.js input.txt | "
            "--js-function entry solution.js input.json | --notebook task.json",
            file=sys.stderr,
        )
        return 64
    code_path, input_path = sys.argv[1], sys.argv[2]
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

    real_stderr = sys.stderr
    stdout = LimitedWriter(sys.stdout, MAX_OUTPUT)
    sys.stdout = stdout
    sys.stderr = io.StringIO()
    apply_limits()
    try:
        exec(compiled, build_globals(data))  # noqa: S102 - sandboxed namespace
    except OutputLimitError:
        print("output limit exceeded", file=real_stderr)
        return 67
    except BaseException:  # noqa: BLE001 - report any student failure as runtime error
        traceback.print_exc(file=real_stderr)
        return 70
    finally:
        try:
            stdout.flush()
        except Exception:  # noqa: BLE001, S110 - flushing must never mask the result
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
