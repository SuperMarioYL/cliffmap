"""Agentic-coding eval battery + auto-grading.

Two grading classes (per mvp_plan m1):

* ``tool_call`` — the model must emit a specific function-call / file-edit
  decision, graded by exact-match against an expected fixture
  (``tool_call_match``).
* ``code_edit`` — the model must produce a patch (here: a function body) that
  passes a bundled test suite, graded by executing it in-process against the
  task's test cases (``patch_passes_tests``).

The battery is small on purpose (15 tasks). The value of cliffmap is the
per-model cliff *location*, not a precision score; the battery is extensible
via ``cliffmap tasks list``.
"""

from __future__ import annotations

import json
import re
import textwrap
from dataclasses import dataclass, field
from typing import Any, Callable

# --- task classes (mirror metrics.TASK_CLASSES via re-import to avoid drift) ---

TOOL_CALL = "tool_call"
CODE_EDIT = "code_edit"


@dataclass
class Task:
    id: str
    task_class: str
    prompt: str  # minimal context — the actual instruction to the model
    grader: str  # "tool_call_match" | "patch_passes_tests"
    # tool_call: expected normalized decision dict
    expected: dict[str, Any] | None = None
    # code_edit: function name + (args, expected) test cases
    function_name: str | None = None
    test_cases: list[tuple[tuple, Any]] = field(default_factory=list)


# ===========================================================================
# tool_call battery (7 tasks) — exact-match on a normalized decision
# ===========================================================================

_TOOL_CALL_PREFIX = textwrap.dedent(
    """\
    You are a coding agent operating on a Python repository. Decide the next
    tool action and respond with ONLY a single JSON object on one line, e.g.
    {"tool": "edit_file", "path": "src/auth.py"}. No prose, no markdown.
    """
)

_TC_EDIT = Task(
    id="tc-edit-auth",
    task_class=TOOL_CALL,
    grader="tool_call_match",
    prompt=_TOOL_CALL_PREFIX
    + "The login bug is a missing return in the auth middleware. Open the file that owns session validation.",
    expected={"tool": "edit_file", "path": "src/auth/middleware.py"},
)

_TC_RUN = Task(
    id="tc-run-auth-tests",
    task_class=TOOL_CALL,
    grader="tool_call_match",
    prompt=_TOOL_CALL_PREFIX
    + "Run the test suite that covers the auth middleware after the fix.",
    expected={"tool": "run_tests", "path": "tests/test_auth_middleware.py"},
)

_TC_GREP = Task(
    id="tc-grep-raise",
    task_class=TOOL_CALL,
    grader="tool_call_match",
    prompt=_TOOL_CALL_PREFIX
    + "Find every place the codebase raises AuthError so we can audit the failure paths.",
    expected={"tool": "grep", "pattern": "raise AuthError"},
)

_TC_CREATE = Task(
    id="tc-create-middleware",
    task_class=TOOL_CALL,
    grader="tool_call_match",
    prompt=_TOOL_CALL_PREFIX
    + "Create the missing session middleware module at its conventional path.",
    expected={"tool": "create_file", "path": "src/auth/middleware.py"},
)

_TC_DELETE = Task(
    id="tc-delete-stale-cache",
    task_class=TOOL_CALL,
    grader="tool_call_match",
    prompt=_TOOL_CALL_PREFIX
    + "The stale .pyc cache directory is breaking reloads; remove it.",
    expected={"tool": "delete_file", "path": "__pycache__"},
)

_TC_INSTALL = Task(
    id="tc-install-dep",
    task_class=TOOL_CALL,
    grader="tool_call_match",
    prompt=_TOOL_CALL_PREFIX
    + "Add the missing dependency 'pyyaml' to the project.",
    expected={"tool": "install_dep", "package": "pyyaml"},
)

_TC_BASH = Task(
    id="tc-bash-migrate",
    task_class=TOOL_CALL,
    grader="tool_call_match",
    prompt=_TOOL_CALL_PREFIX
    + "Apply the database migration to bring the schema up to date.",
    expected={"tool": "bash", "command": "python -m migrate up"},
)


# ===========================================================================
# code_edit battery (8 tasks) — patch_passes_tests
# ===========================================================================

_EDIT_PREFIX = (
    "Implement the requested function. Respond with ONLY a single fenced "
    "```python code block containing the function definition. No prose.\n\n"
)


def _edit(
    id_: str,
    instruction: str,
    function_name: str,
    test_cases: list[tuple[tuple, Any]],
) -> Task:
    return Task(
        id=id_,
        task_class=CODE_EDIT,
        grader="patch_passes_tests",
        prompt=_EDIT_PREFIX + instruction,
        function_name=function_name,
        test_cases=test_cases,
    )


_CE_ADD = _edit(
    "ce-add",
    "def add(a, b): return the arithmetic sum of two integers a and b.",
    "add",
    [((1, 2), 3), ((0, 0), 0), ((-1, 5), 4), ((100, -7), 93)],
)

_CE_MAXPAIR = _edit(
    "ce-max-pair",
    "def max_pair(a, b): return the larger of two integers (b if equal).",
    "max_pair",
    [((1, 2), 2), ((9, 3), 9), ((5, 5), 5), ((-4, -1), -1)],
)

_CE_CLAMP = _edit(
    "ce-clamp",
    "def clamp(x, lo, hi): clamp x into the inclusive range [lo, hi].",
    "clamp",
    [((5, 0, 10), 5), ((-3, 0, 10), 0), ((99, 0, 10), 10), ((0, 0, 0), 0)],
)

_CE_PARSEINT = _edit(
    "ce-parse-int",
    "def parse_int(s): return the integer parsed from string s, or None if it is not a valid integer.",
    "parse_int",
    [(("42",), 42), (("0",), 0), (("notanint",), None), (("-7",), -7)],
)

_CE_FIB = _edit(
    "ce-fib",
    "def fib(n): return the n-th Fibonacci number with fib(0)=0, fib(1)=1.",
    "fib",
    [((0,), 0), ((1,), 1), ((7,), 13), ((10,), 55)],
)

_CE_FMTDATE = _edit(
    "ce-format-date",
    "def format_date(year, month, day): return 'YYYY-MM-DD' with zero-padded month and day (year as 4 digits).",
    "format_date",
    [((2026, 1, 1), "2026-01-01"), ((2026, 12, 31), "2026-12-31"), ((1999, 6, 9), "1999-06-09")],
)

_CE_SLUG = _edit(
    "ce-slugify",
    "def slugify(s): return s lowercased, whitespace trimmed, spaces replaced with single dashes.",
    "slugify",
    [(("Hello World",), "hello-world"), (("  a  b ",), "a-b"), (("OK",), "ok")],
)

_CE_COUNTVOWELS = _edit(
    "ce-count-vowels",
    "def count_vowels(s): return the number of ASCII vowels (a,e,i,o,u) in s, case-insensitive.",
    "count_vowels",
    [(("hello",), 2), (("AEIOU",), 5), (("",), 0), (("rhythm",), 0)],
)


# ===========================================================================
# battery + registry
# ===========================================================================

TASKS: list[Task] = [
    _TC_EDIT, _TC_RUN, _TC_GREP, _TC_CREATE, _TC_DELETE, _TC_INSTALL, _TC_BASH,
    _CE_ADD, _CE_MAXPAIR, _CE_CLAMP, _CE_PARSEINT, _CE_FIB, _CE_FMTDATE, _CE_SLUG, _CE_COUNTVOWELS,
]

_TASK_INDEX: dict[str, Task] = {t.id: t for t in TASKS}


def list_tasks() -> list[Task]:
    """Return the full battery (stable order)."""
    return list(TASKS)


def get_task(task_id: str) -> Task | None:
    return _TASK_INDEX.get(task_id)


# ===========================================================================
# grading
# ===========================================================================

def grade_task(task: Task, response: str) -> str:
    """Grade a model response against the task fixture. Returns 'Pass' or 'Fail'."""
    if task.task_class == TOOL_CALL:
        return _grade_tool_call(task, response)
    if task.task_class == CODE_EDIT:
        return _grade_code_edit(task, response)
    return "Fail"


def _grade_tool_call(task: Task, response: str) -> str:
    parsed = _extract_json(response)
    if parsed is None:
        return "Fail"
    expected = task.expected or {}
    # Normalize: compare only the keys present in the expected fixture so the
    # model may include extra keys (e.g. a rationale) without failing.
    for key, want in expected.items():
        if parsed.get(key) != want:
            return "Fail"
    return "Pass"


def _grade_code_edit(task: Task, response: str) -> str:
    code = _extract_code_block(response)
    if not code:
        return "Fail"
    fn_name = task.function_name
    if not fn_name:
        return "Fail"
    namespace: dict[str, Any] = {}
    try:
        exec(code, namespace)  # noqa: S102 — intentional eval of model output
    except Exception:
        return "Fail"
    fn = namespace.get(fn_name)
    if not callable(fn):
        return "Fail"
    for args, expected in task.test_cases:
        try:
            got = fn(*args)
        except Exception:
            return "Fail"
        if got != expected:
            return "Fail"
    return "Pass"


# --- response parsers -------------------------------------------------------

_JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)
_CODE_BLOCK_RE = re.compile(r"```(?:python)?\s*(.*?)```", re.DOTALL)


def _extract_json(text: str) -> dict[str, Any] | None:
    match = _JSON_OBJECT_RE.search(text)
    if not match:
        return None
    try:
        obj = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict):
        return None
    return obj


def _extract_code_block(text: str) -> str | None:
    match = _CODE_BLOCK_RE.search(text)
    if match:
        return match.group(1).strip()
    # Fallback: a bare def line (model ignored the fence instruction).
    if "def " in text:
        start = text.find("def ")
        return text[start:].strip()
    return None


# Public parser exports (used by tests to assert fixture parsing).
parse_tool_call_json: Callable[[str], dict[str, Any] | None] = _extract_json
parse_code_block: Callable[[str], str | None] = _extract_code_block
