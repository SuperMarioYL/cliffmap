"""Validate context padding hits the target token length within tolerance (m2)."""

from __future__ import annotations

import pytest

from cliffmap.context_padder import (
    count_tokens,
    load_corpus,
    pad_to_tokens,
)

TASK_PROMPT = (
    "Implement def add(a, b) that returns the sum of two integers. "
    "Respond with ONLY a fenced ```python code block."
)


@pytest.fixture(scope="module")
def corpus():
    chunks = load_corpus()
    assert chunks, "bundled distractor corpus must be non-empty"
    return chunks


def test_count_tokens_is_word_based():
    assert count_tokens("one two three") == 3
    assert count_tokens("") == 0


def test_pad_hits_target_within_tolerance(corpus):
    target = 1000
    padded = pad_to_tokens(TASK_PROMPT, target_tokens=target, corpus=corpus, tolerance=0.05)
    n = count_tokens(padded)
    assert target * 0.95 <= n <= target * 1.05


def test_pad_large_target_within_tolerance(corpus):
    target = 8192
    padded = pad_to_tokens(TASK_PROMPT, target_tokens=target, corpus=corpus, tolerance=0.05)
    n = count_tokens(padded)
    assert target * 0.95 <= n <= target * 1.05


def _assert_within_tolerance(corpus, target):
    padded = pad_to_tokens(TASK_PROMPT, target_tokens=target, corpus=corpus, tolerance=0.05)
    n = count_tokens(padded)
    assert n >= target * 0.95
    assert n <= target * 1.05


def test_pad_various_targets_small(corpus):
    _assert_within_tolerance(corpus, 200)


def test_pad_various_targets_mid(corpus):
    _assert_within_tolerance(corpus, 512)


def test_pad_various_targets_large(corpus):
    _assert_within_tolerance(corpus, 4096)


def test_pad_various_targets_xlarge(corpus):
    _assert_within_tolerance(corpus, 16384)



def test_pad_preserves_task_prompt(corpus):
    padded = pad_to_tokens(TASK_PROMPT, target_tokens=500, corpus=corpus)
    assert padded.startswith(TASK_PROMPT)


def test_pad_no_overshoot_beyond_tolerance(corpus):
    # Tight tolerance: must not overshoot.
    padded = pad_to_tokens(TASK_PROMPT, target_tokens=2048, corpus=corpus, tolerance=0.02)
    assert count_tokens(padded) <= 2048 * 1.02


def test_pad_returns_prompt_unchanged_when_target_below_base(corpus):
    base = count_tokens(TASK_PROMPT)
    padded = pad_to_tokens(TASK_PROMPT, target_tokens=base // 2, corpus=corpus)
    assert padded == TASK_PROMPT


def test_pad_is_deterministic_with_seed(corpus):
    a = pad_to_tokens(TASK_PROMPT, target_tokens=2048, corpus=corpus, seed=42)
    b = pad_to_tokens(TASK_PROMPT, target_tokens=2048, corpus=corpus, seed=42)
    assert a == b
