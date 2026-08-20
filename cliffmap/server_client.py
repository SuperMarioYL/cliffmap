"""Thin OpenAI-compatible client for a local llama.cpp server.

The harness owns no model weights; it is a pure HTTP client + eval grader. The
user starts their own server (e.g. ``llama-server -m <gguf> --port 8080 -c
262144``) and cliffmap points at it.

Note on ``n_ctx``: the context window is set at *server startup* via llama.cpp's
``-c`` flag, not per request — the OpenAI-compatible ``/v1/chat/completions``
endpoint has no per-request ``n_ctx`` parameter. So the harness pads each
probe to a target length and assumes the server's ``n_ctx`` is >= the largest
length being probed (the CLI surfaces this in its preflight note). What we *do*
read per request is ``usage.prompt_tokens`` — the real tokenizer's count of the
padded prompt — which is recorded on each :class:`~cliffmap.metrics.ProbeResult`.
"""

from __future__ import annotations

from typing import Any

try:
    import httpx
except ImportError:  # pragma: no cover - httpx is a hard dep, listed in pyproject
    httpx = None  # type: ignore[assignment]


class ServerClient:
    """Minimal OpenAI-compatible chat client (httpx-backed)."""

    def __init__(self, base_url: str, timeout: float = 120.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout) if httpx else None

    def health(self) -> bool:
        """Return True if the server answers /v1/models (preflight check)."""
        if self._client is None:
            return False
        try:
            resp = self._client.get("/v1/models")
        except Exception:
            return False
        return resp.status_code == 200

    def chat(
        self,
        messages: list[dict[str, str]],
        max_tokens: int = 512,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        """Send a chat completion; return {'content', 'prompt_tokens', 'raw'}.

        Raises :class:`ServerClientError` on transport/HTTP error so the probe
        can record a clean failure rather than a partial one.
        """
        if self._client is None:
            raise ServerClientError("httpx is not installed")
        payload = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        try:
            resp = self._client.post("/v1/chat/completions", json=payload)
        except Exception as exc:  # noqa: BLE001 - surface any transport error
            raise ServerClientError(f"request failed: {exc}") from exc
        if resp.status_code != 200:
            raise ServerClientError(
                f"server returned HTTP {resp.status_code}: {resp.text[:200]}"
            )
        data = resp.json()
        content = ""
        choices = data.get("choices") or []
        if choices:
            msg = choices[0].get("message") or {}
            content = msg.get("content") or ""
        usage = data.get("usage") or {}
        return {
            "content": content,
            "prompt_tokens": int(usage.get("prompt_tokens", 0) or 0),
            "raw": data,
        }

    def close(self) -> None:
        if self._client is not None:
            self._client.close()


class ServerClientError(RuntimeError):
    pass
