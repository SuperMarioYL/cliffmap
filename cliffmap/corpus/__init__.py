"""Bundled realistic distractor corpus for context padding.

Modules here are intentionally inert and unrelated to the probe tasks: they
exist so :func:`cliffmap.context_padder.pad_to_tokens` can grow a task's
minimal context to a target token length with realistic-looking code (the
probe holds the *task* constant and varies the *context length*).
"""
