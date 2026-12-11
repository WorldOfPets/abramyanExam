"""Run student code in an isolated helper process."""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from app.config import Settings
from app.desktop_shell.win_job import attach_kill_job, close_job
from app.grading import compare_output
from app.paths import resource_path
from app.tasks import Task

RUNNER_NAME = "exam-runner"


@dataclass(frozen=True)
class ExecutionResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool
    duration_ms: int
    memory_exceeded: bool = False

    @property
    def error_kind(self) -> str | None:
        if self.memory_exceeded:
            return "memory_limit"
        if self.timed_out:
            return "timeout"
        if self.returncode == 0:
            return None
        if self.returncode == 65:
            return "not_allowed_or_syntax"
        if self.returncode == 67:
            return "output_limit"
        if self.returncode == 124:
            return "timeout"
        return "runtime"


@dataclass(frozen=True)
class TestOutcome:
    passed: int
    total: int
    error_kind: str | None
    duration_ms: int
    first_failure: dict[str, object] | None = None
    failed_tests: tuple[int, ...] = ()
    error_message: str | None = None
    stdout: str = ""

    @property
    def solved(self) -> bool:
        return self.passed == self.total


def _brief(text: str, limit: int = 320) -> str:
    cleaned = (text or "").replace("\r\n", "\n").strip("\n")
    if len(cleaned) > limit:
        return cleaned[:limit] + "\n…"
    return cleaned


def _error_line(stderr: str) -> str | None:
    lines = [line.strip() for line in stderr.splitlines() if line.strip()]
    if not lines:
        return None
    return _brief(lines[-1], 180)


def _failure(
    number: int,
    reason: str,
    case: dict[str, str],
    actual: str,
    message: str | None = None,
) -> dict[str, object]:
    return {
        "number": number,
        "reason": reason,
        "input": _brief(case["input"]),
        "expected": _brief(case["output"]),
        "actual": _brief(actual),
        "message": message,
    }


def runner_command() -> list[str]:
    override = os.environ.get("EXAM_RUNNER", "").strip()
    if override:
        return [override]
    if getattr(sys, "frozen", False):
        bundle = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        suffix = ".exe" if os.name == "nt" else ""
        candidates = [
            bundle / RUNNER_NAME / f"{RUNNER_NAME}{suffix}",
            bundle / f"{RUNNER_NAME}{suffix}",
        ]
        runner = next((item for item in candidates if item.exists()), None)
        if runner is None:
            raise RuntimeError("exam-runner helper is missing from the bundle")
        try:
            runner.chmod(0o755)
        except OSError:
            pass
        return [str(runner)]
    return [sys.executable, "-I", str(Path(__file__).with_name("sandbox_runner.py"))]


@lru_cache(maxsize=1)
def _bwrap_path() -> str | None:
    """Optional OS-level isolation for frozen Linux builds.

    Off by default; set EXAM_BWRAP=1 on a machine with bubblewrap. If the
    one-shot smoke test fails (user namespaces disabled), the runner is used
    without bwrap so the exam remains usable.
    """
    if os.name != "posix" or os.environ.get("EXAM_BWRAP", "").lower() not in {
        "1",
        "true",
        "yes",
    }:
        return None
    executable = shutil.which("bwrap")
    if not executable:
        return None
    try:
        subprocess.run(
            [executable, "--ro-bind", "/", "/", "/bin/true"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return executable


def _sandbox_command(command: list[str], workdir: Path) -> list[str]:
    executable = _bwrap_path()
    if executable is None or not getattr(sys, "frozen", False):
        return command
    runner_dir = Path(command[0]).resolve().parent
    args = [
        executable,
        "--die-with-parent",
        "--unshare-net",
        "--unshare-pid",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--tmpfs",
        "/home",
    ]
    for path in ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc"):
        if Path(path).exists():
            args.extend(["--ro-bind", path, path])
    args.extend(
        [
            "--ro-bind",
            str(runner_dir),
            str(runner_dir),
            "--bind",
            str(workdir),
            str(workdir),
            "--chdir",
            str(workdir),
            *command,
        ]
    )
    return args


def _minimal_env(workdir: Path) -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "HOME": str(workdir),
        "TMPDIR": str(workdir),
        "TMP": str(workdir),
        "TEMP": str(workdir),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "PYTHONHASHSEED": "0",
    }
    if os.name == "nt":
        for key in ("SYSTEMROOT", "WINDIR", "COMSPEC"):
            if key in os.environ:
                env[key] = os.environ[key]
    return env


def _kill(process: subprocess.Popen[bytes]) -> None:
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
    except OSError:
        try:
            process.kill()
        except OSError:
            pass


def execute_code(
    code: str,
    input_data: str,
    settings: Settings,
    timeout: float | None = None,
    language: str = "python",
    entry_point: str = "",
) -> ExecutionResult:
    timeout = settings.run_timeout_seconds if timeout is None else timeout
    command = runner_command()
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="exam-run-") as tmp:
        workdir = Path(tmp)
        command = _sandbox_command(command, workdir)
        suffix = ".js" if language == "javascript" else ".py"
        code_path = workdir / f"solution{suffix}"
        input_path = workdir / "input.txt"
        code_path.write_text(code, encoding="utf-8")
        input_path.write_text(input_data, encoding="utf-8")
        kwargs: dict[str, object] = {}
        if os.name == "posix":
            kwargs["start_new_session"] = True
        elif hasattr(subprocess, "CREATE_NEW_PROCESS_GROUP"):
            flags = subprocess.CREATE_NEW_PROCESS_GROUP
            flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
            kwargs["creationflags"] = flags
        if language == "javascript":
            mode = (
                ["--js-function", entry_point]
                if entry_point
                else ["--js"]
            )
        else:
            mode = []
        process = subprocess.Popen(
            [*command, *mode, str(code_path), str(input_path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=workdir,
            env=_minimal_env(workdir),
            **kwargs,
        )
        job = (
            attach_kill_job(process.pid, settings.runner_memory_mb)
            if os.name == "nt"
            else None
        )
        memory_exceeded = False
        monitor_stop = threading.Event()

        def watch_memory() -> None:
            nonlocal memory_exceeded
            try:
                import psutil
            except ImportError:
                return
            try:
                monitored = psutil.Process(process.pid)
            except psutil.Error:
                return
            limit = max(64, settings.runner_memory_mb) * 1024 * 1024
            while not monitor_stop.wait(0.05):
                try:
                    if monitored.memory_info().rss > limit:
                        memory_exceeded = True
                        _kill(process)
                        return
                except psutil.Error:
                    return

        monitor = threading.Thread(target=watch_memory, daemon=True)
        monitor.start()
        timed_out = False
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill(process)
            stdout, stderr = process.communicate()
        finally:
            monitor_stop.set()
            monitor.join(timeout=0.2)
            close_job(job)
        duration_ms = int((time.monotonic() - started) * 1000)
    return ExecutionResult(
        returncode=process.returncode,
        stdout=stdout.decode("utf-8", errors="replace")[: settings.max_output_chars],
        stderr=stderr.decode("utf-8", errors="replace")[: settings.max_output_chars],
        timed_out=timed_out,
        duration_ms=duration_ms,
        memory_exceeded=memory_exceeded,
    )


def run_tests(
    code: str,
    tests: Iterable[dict[str, str]],
    settings: Settings,
    timeout_seconds: float | None = None,
    budget_seconds: float | None = None,
    extract_result: Callable[[str], str] | None = None,
    language: str = "python",
    entry_point: str = "",
) -> TestOutcome:
    cases = list(tests)
    total = len(cases)
    passed = 0
    error_kind: str | None = None
    error_message: str | None = None
    first_failure: dict[str, object] | None = None
    failed_tests: list[int] = []
    last_stdout = ""
    per_test_timeout = timeout_seconds or settings.run_timeout_seconds
    budget = budget_seconds or settings.run_budget_seconds
    started = time.monotonic()
    for index, case in enumerate(cases, start=1):
        elapsed = time.monotonic() - started
        remaining_budget = budget - elapsed
        if remaining_budget <= 0.05:
            error_kind = "timeout"
            error_message = "Исчерпан общий лимит времени на запуск."
            failed_tests.extend(range(index, total + 1))
            if first_failure is None:
                first_failure = _failure(index, "timeout", case, "", error_message)
            break
        result = execute_code(
            code,
            case["input"],
            settings,
            timeout=min(per_test_timeout, remaining_budget),
            language=language,
            entry_point=entry_point,
        )
        if result.timed_out:
            error_kind = "timeout"
            error_message = "Превышено время выполнения одного теста."
            failed_tests.extend(range(index, total + 1))
            first_failure = first_failure or _failure(
                index, "timeout", case, result.stdout, error_message
            )
            break
        last_stdout = result.stdout
        if result.returncode != 0:
            error_kind = result.error_kind
            error_message = _error_line(result.stderr)
            failed_tests.extend(range(index, total + 1))
            first_failure = first_failure or _failure(
                index, "error", case, result.stdout, error_message
            )
            break
        actual = (
            extract_result(result.stdout)
            if extract_result is not None
            else result.stdout
        )
        if compare_output(
            case["output"], actual, json_mode=extract_result is not None
        ):
            passed += 1
        else:
            error_kind = error_kind or "wrong_answer"
            failed_tests.append(index)
            first_failure = first_failure or _failure(
                index, "wrong_answer", case, actual
            )
    duration_ms = int((time.monotonic() - started) * 1000)
    return TestOutcome(
        passed=passed,
        total=total,
        error_kind=error_kind,
        duration_ms=duration_ms,
        first_failure=first_failure,
        failed_tests=tuple(failed_tests),
        error_message=error_message,
        stdout=last_stdout,
    )


def function_harness(code: str, entry_point: str) -> str:
    """Append a hidden caller for a CodeWars-style return-value task."""
    if not entry_point.isidentifier():
        raise ValueError(f"invalid entry point: {entry_point!r}")
    return (
        f"{code.rstrip()}\n\n"
        "import json as _exam_json\n"
        "_exam_args = _exam_json.loads(dataset.read())\n"
        f"_exam_result = {entry_point}(*_exam_args)\n"
        "print('__EXAM_RESULT__' + _exam_json.dumps("
        "_exam_result, ensure_ascii=False, sort_keys=True, separators=(',', ':')))\n"
    )


def _extract_function_result(stdout: str) -> str:
    marker = "__EXAM_RESULT__"
    position = stdout.rfind(marker)
    if position < 0:
        return stdout
    return stdout[position + len(marker) :].strip()


def _function_debug_output(stdout: str) -> str:
    marker = "__EXAM_RESULT__"
    position = stdout.rfind(marker)
    if position < 0:
        return stdout
    return stdout[:position].rstrip()


def run_function_tests(
    code: str, task: Task, settings: Settings, language: str = "python"
) -> TestOutcome:
    """Run hidden calls against a function that must return a value."""
    if language == "javascript":
        outcome = run_tests(
            code,
            task.tests,
            settings,
            timeout_seconds=task.time_limit_seconds,
            budget_seconds=task.budget_seconds,
            extract_result=_extract_function_result,
            language="javascript",
            entry_point=task.entry_point,
        )
        return replace(outcome, stdout=_function_debug_output(outcome.stdout))
    outcome = run_tests(
        function_harness(code, task.entry_point),
        task.tests,
        settings,
        timeout_seconds=task.time_limit_seconds,
        budget_seconds=task.budget_seconds,
        extract_result=_extract_function_result,
    )
    return replace(outcome, stdout=_function_debug_output(outcome.stdout))


def run_notebook(code: str, task: Task, settings: Settings) -> TestOutcome:
    """Run a Kaggle Learn exercise with its hidden learntools check."""
    timeout = task.time_limit_seconds or 15.0
    command = [
        *runner_command(),
        "--notebook",
        "",  # replaced with the absolute task path below
    ]
    started = time.monotonic()
    memory_exceeded = False
    with tempfile.TemporaryDirectory(prefix="exam-notebook-") as tmp:
        root = Path(tmp)
        workdir = root / "run"
        workdir.mkdir()
        input_dir = root / "input"
        assets = resource_path("app", "content", "kaggle_learn", "assets")
        if assets.is_dir():
            shutil.copytree(assets, input_dir, dirs_exist_ok=True)
        task_path = workdir / "task.json"
        task_path.write_text(
            json.dumps(
                {
                    "setup": task.setup_code,
                    "student": code,
                    "check": task.check_code,
                    "qname": task.question_var,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        command[-1] = str(task_path)
        kwargs: dict[str, object] = {}
        if os.name == "posix":
            kwargs["start_new_session"] = True
        elif hasattr(subprocess, "CREATE_NEW_PROCESS_GROUP"):
            flags = subprocess.CREATE_NEW_PROCESS_GROUP
            flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
            kwargs["creationflags"] = flags
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=workdir,
            env=_minimal_env(workdir),
            **kwargs,
        )
        job = (
            attach_kill_job(process.pid, settings.runner_memory_mb)
            if os.name == "nt"
            else None
        )
        timed_out = False
        monitor_stop = threading.Event()

        def watch_memory() -> None:
            nonlocal memory_exceeded
            try:
                import psutil
            except ImportError:
                return
            try:
                monitored = psutil.Process(process.pid)
            except psutil.Error:
                return
            limit = max(64, settings.runner_memory_mb) * 1024 * 1024
            while not monitor_stop.wait(0.05):
                try:
                    if monitored.memory_info().rss > limit:
                        memory_exceeded = True
                        _kill(process)
                        return
                except psutil.Error:
                    return

        monitor = threading.Thread(target=watch_memory, daemon=True)
        monitor.start()
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill(process)
            stdout, stderr = process.communicate()
        finally:
            monitor_stop.set()
            monitor.join(timeout=0.2)
            close_job(job)
        duration_ms = int((time.monotonic() - started) * 1000)
    message = ""
    passed = False
    debug_output = ""
    if memory_exceeded:
        message = "Превышен лимит памяти при проверке задания."
    elif timed_out:
        message = "Превышено время проверки задания."
    else:
        try:
            payload = json.loads(stdout.decode("utf-8", errors="replace"))
            passed = bool(payload.get("passed"))
            message = str(payload.get("message") or "")
            debug_output = str(payload.get("stdout") or "")[-4000:]
        except (ValueError, TypeError):
            message = _brief(
                stderr.decode("utf-8", errors="replace")
                or stdout.decode("utf-8", errors="replace")
                or "Проверка не вернула результат."
            )
    failure = None
    if not passed:
        failure = {
            "number": 1,
            "reason": "wrong_answer",
            "input": "—",
            "expected": "q.check() == PASS",
            "actual": message or "Проверка не пройдена.",
            "message": message or None,
        }
    if memory_exceeded:
        error_kind = "memory_limit"
    elif timed_out:
        error_kind = "timeout"
    else:
        error_kind = "wrong_answer"
    return TestOutcome(
        passed=1 if passed else 0,
        total=1,
        error_kind=None if passed else error_kind,
        duration_ms=duration_ms,
        first_failure=failure,
        failed_tests=() if passed else (1,),
        error_message=None if passed else message,
        stdout=debug_output,
    )


def find_runner() -> Path | None:
    """Expose the resolved helper path for diagnostics and tests."""
    parts = runner_command()
    if len(parts) == 1:
        return Path(parts[0])
    return Path(parts[-1])
