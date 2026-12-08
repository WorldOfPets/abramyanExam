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
import importlib
import io
import sys
import traceback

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


def check_ast(tree: ast.AST) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in ALLOWED_IMPORTS:
                    raise PermissionError(f"import {alias.name} is not allowed")
        elif isinstance(node, ast.ImportFrom):
            if node.module not in ALLOWED_IMPORTS:
                raise PermissionError(f"import from {node.module} is not allowed")
        elif isinstance(node, ast.Name):
            if (node.id.startswith("__") and node.id != "__name__") or node.id in FORBIDDEN_NAMES:
                raise PermissionError(f"name {node.id} is not allowed")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise PermissionError("dunder attributes are not allowed")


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


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: exam-runner solution.py input.txt", file=sys.stderr)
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
