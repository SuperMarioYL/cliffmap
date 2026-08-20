"""Realistic distractor padding — hold the task constant, vary the context.

The cliff signal is produced by asking the *same* agentic-coding task at
increasing context lengths, with realistic-but-irrelevant code padded around
the task's minimal context. If the model answers correctly at 8k but fails at
96k (relevant info buried under distractors, attention degraded), that delta
is the cliff.

Token counting is a word-level heuristic (``len(text.split())``): the real
tokenizer lives in the llama.cpp server, so :mod:`cliffmap.probe` also records
``prompt_token_count`` from the server's ``usage`` field when available. The
padder's own counter is what targets the requested length (and what
``tests/test_context_padder.py`` asserts against).
"""

from __future__ import annotations

import random
from pathlib import Path

# Default corpus shipped with the package.
DEFAULT_CORPUS_DIR = Path(__file__).resolve().parent / "corpus" / "distractor_repo"


def count_tokens(text: str) -> int:
    """Approximate token count (word-level heuristic; 1 word ~= 1 token)."""
    return len(text.split())


def load_corpus(corpus_dir: Path | str | None = None) -> list[str]:
    """Load distractor chunks (one per source file) from the corpus dir.

    Returns a list of text chunks; the padder concatenates/cycles them to reach
    a target length. Each chunk is realistic-looking but inert code.
    """
    cdir = Path(corpus_dir) if corpus_dir else DEFAULT_CORPUS_DIR
    chunks: list[str] = []
    if not cdir.exists():
        return chunks
    for path in sorted(cdir.glob("*.py")):
        if path.name == "__init__.py":
            continue
        try:
            chunks.append(path.read_text(encoding="utf-8"))
        except OSError:
            continue
    return chunks


def pad_to_tokens(
    task_prompt: str,
    target_tokens: int,
    corpus: list[str] | None = None,
    tolerance: float = 0.05,
    seed: int = 0,
) -> str:
    """Pad ``task_prompt`` with distractor corpus to ~``target_tokens`` tokens.

    The task prompt is kept intact at the top (the question the model must
    answer); distractor code is appended under a clearly-separated, commented
    "context" block so it is inert but realistic. The result's token count lands
    within ``tolerance`` of ``target_tokens`` (default +-5%).
    """
    corpus = corpus if corpus is not None else load_corpus()
    base = count_tokens(task_prompt)
    if base >= target_tokens:
        return task_prompt

    rng = random.Random(seed)
    pool = list(corpus)
    rng.shuffle(pool)
    if not pool:
        # No corpus: fall back to a generic inert comment filler so the contract
        # (hit target length) still holds for tests without the corpus on disk.
        pool = ["# no distractor corpus available"]

    header = "\n\n# --- begin distractor context (unrelated to the task) ---\n"
    parts: list[str] = []
    current = base
    i = 0
    target_low = target_tokens * (1 - tolerance)
    while current < target_low and pool:
        chunk = pool[i % len(pool)]
        parts.append(chunk)
        current = count_tokens(task_prompt + header + "\n".join(parts))
        i += 1

    body = task_prompt + header + "\n".join(parts)

    # Trim the final chunk if we overshot beyond tolerance.
    if count_tokens(body) > target_tokens * (1 + tolerance):
        body = _trim_to_target(body, target_tokens, tolerance)
    return body


def _trim_to_target(text: str, target_tokens: int, tolerance: float) -> str:
    """Trim trailing words until the count is within tolerance of target."""
    upper = int(target_tokens * (1 + tolerance))
    words = text.split()
    if len(words) <= upper:
        return text
    return " ".join(words[:upper])
