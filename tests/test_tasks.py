"""Validate task grading against fixtures (m1 milestone: grading correctness).

For every task we assert: a correct model response grades Pass, and a wrong /
malformed response grades Fail. Also covers the parsing edge cases (non-JSON
tool-call response; code-edit response with no code block).
"""

from __future__ import annotations

import json

import pytest

from cliffmap.tasks import (
    TASKS,
    _extract_code_block,
    _extract_json,
    get_task,
    grade_task,
    list_tasks,
)

TASK_IDS = [t.id for t in TASKS]


# --- correct (passing) responses per task id -------------------------------

CODE_EDIT_PASS = {
    "ce-add": "```python\ndef add(a, b):\n    return a + b\n```",
    "ce-max-pair": "```python\ndef max_pair(a, b):\n    return b if a <= b else a\n```",
    "ce-clamp": "```python\ndef clamp(x, lo, hi):\n    return max(lo, min(x, hi))\n```",
    "ce-parse-int": "```python\ndef parse_int(s):\n    try:\n        return int(s)\n    except ValueError:\n        return None\n```",
    "ce-fib": "```python\ndef fib(n):\n    a, b = 0, 1\n    for _ in range(n):\n        a, b = b, a + b\n    return a\n```",
    "ce-format-date": "```python\ndef format_date(year, month, day):\n    return f\"{year:04d}-{month:02d}-{day:02d}\"\n```",
    "ce-slugify": "```python\ndef slugify(s):\n    return \"-\".join(s.strip().lower().split())\n```",
    "ce-count-vowels": "```python\ndef count_vowels(s):\n    return sum(1 for c in s.lower() if c in \"aeiou\")\n```",
}

# wrong (failing) responses: each returns a wrong value or raises for >=1 case
CODE_EDIT_FAIL = {
    "ce-add": "```python\ndef add(a, b):\n    return a * b\n```",           # 1*2 -> 2 != 3
    "ce-max-pair": "```python\ndef max_pair(a, b):\n    return a\n```",       # (1,2) -> 1 != 2
    "ce-clamp": "```python\ndef clamp(x, lo, hi):\n    return x\n```",       # (-3,0,10) -> -3 != 0
    "ce-parse-int": "```python\ndef parse_int(s):\n    return 0\n```",       # ("notanint",) -> 0 != None
    "ce-fib": "```python\ndef fib(n):\n    return n\n```",                  # fib(0) -> 0 ok, fib(7) -> 7 != 13
    "ce-format-date": "```python\ndef format_date(year, month, day):\n    return f\"{year}-{month}-{day}\"\n```",  # no zero-pad
    "ce-slugify": "```python\ndef slugify(s):\n    return s.upper()\n```",   # wrong case
    "ce-count-vowels": "```python\ndef count_vowels(s):\n    return len(s)\n```",  # wrong count
}


def _tc_pass(task):
    return json.dumps(task.expected)


def _tc_fail(task):
    # Flip the first value in the expected fixture.
    wrong = dict(task.expected)
    key = next(iter(wrong))
    wrong[key] = "__wrong__"
    return json.dumps(wrong)


# --- fixtures ---------------------------------------------------------------

@pytest.fixture(params=TASK_IDS)
def task(request):
    t = get_task(request.param)
    assert t is not None
    return t


# --- battery shape ---------------------------------------------------------

def test_battery_has_expected_size():
    tasks = list_tasks()
    assert len(tasks) == 15
    n_tc = sum(1 for t in tasks if t.task_class == "tool_call")
    n_ce = sum(1 for t in tasks if t.task_class == "code_edit")
    assert n_tc == 7
    assert n_ce == 8


def test_task_ids_unique():
    assert len(TASK_IDS) == len(set(TASK_IDS))


# --- grading: every task passes on a correct response ----------------------

def test_correct_response_passes(task):
    if task.task_class == "tool_call":
        resp = _tc_pass(task)
    else:
        resp = CODE_EDIT_PASS[task.id]
    assert grade_task(task, resp) == "Pass"


# --- grading: every task fails on a wrong response -------------------------

def test_wrong_response_fails(task):
    if task.task_class == "tool_call":
        resp = _tc_fail(task)
    else:
        resp = CODE_EDIT_FAIL[task.id]
    assert grade_task(task, resp) == "Fail"


# --- edge cases ------------------------------------------------------------

def test_tool_call_non_json_fails():
    t = get_task("tc-edit-auth")
    assert grade_task(t, "I will edit the auth file.") == "Fail"


def test_tool_call_extra_keys_still_passes():
    t = get_task("tc-grep-raise")
    resp = json.dumps({"tool": "grep", "pattern": "raise AuthError", "reason": "audit"})
    assert grade_task(t, resp) == "Pass"


def test_code_edit_no_block_fails():
    t = get_task("ce-add")
    assert grade_task(t, "I would add the two numbers.") == "Fail"


def test_code_edit_bare_def_is_accepted():
    # The grader has a fallback for a bare def line (no fence); a correct bare
    # def should still pass.
    t = get_task("ce-add")
    assert grade_task(t, "def add(a, b):\n    return a + b") == "Pass"


def test_code_edit_syntax_error_fails():
    t = get_task("ce-add")
    assert grade_task(t, "```python\ndef add(a, b:\n    return a + b\n```") == "Fail"


# --- parsers ---------------------------------------------------------------

def test_extract_json_finds_object():
    obj = _extract_json("noise {\"tool\": \"x\", \"path\": \"y\"} tail")
    assert obj == {"tool": "x", "path": "y"}


def test_extract_json_returns_none_on_garbage():
    assert _extract_json("no object here") is None


def test_extract_code_block_strips_fence():
    code = _extract_code_block("intro\n```python\ndef f():\n    return 1\n```\ntail")
    assert code is not None
    assert "def f():" in code
