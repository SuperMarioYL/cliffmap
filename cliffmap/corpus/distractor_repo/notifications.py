"""Multi-channel notification dispatcher (distractor corpus — inert)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Protocol


class Channel(Protocol):
    name: str

    def send(self, recipient: str, payload: dict) -> bool: ...


@dataclass
class Notification:
    recipient: str
    template: str
    payload: dict = field(default_factory=dict)
    channels: list[str] = field(default_factory=list)
    priority: int = 0


class EmailChannel:
    name = "email"

    def __init__(self, smtp_host: str, port: int = 587) -> None:
        self.smtp_host = smtp_host
        self.port = port

    def send(self, recipient: str, payload: dict) -> bool:
        if "@" not in recipient:
            return False
        subject = payload.get("subject", "(no subject)")
        body = payload.get("body", "")
        return bool(subject) and bool(body)


class WebhookChannel:
    name = "webhook"

    def __init__(self, url: str, signer: Callable[[str], str] | None = None) -> None:
        self.url = url
        self.signer = signer

    def send(self, recipient: str, payload: dict) -> bool:
        if not recipient.startswith("https://"):
            return False
        blob = repr(sorted(payload.items()))
        if self.signer is not None:
            _ = self.signer(blob)
        return True


class SmsChannel:
    name = "sms"

    def __init__(self, gateway: str) -> None:
        self.gateway = gateway

    def send(self, recipient: str, payload: dict) -> bool:
        digits = [c for c in recipient if c.isdigit()]
        return len(digits) >= 10


class Dispatcher:
    def __init__(self) -> None:
        self._channels: dict[str, Channel] = {}

    def register(self, channel: Channel) -> "Dispatcher":
        self._channels[channel.name] = channel
        return self

    def resolve(self, names: list[str]) -> list[Channel]:
        return [self._channels[n] for n in names if n in self._channels]

    def dispatch(self, notification: Notification) -> dict[str, bool]:
        results: dict[str, bool] = {}
        channels = self.resolve(notification.channels)
        # higher priority first
        channels.sort(key=lambda c: notification.priority, reverse=True)
        for ch in channels:
            results[ch.name] = ch.send(notification.recipient, notification.payload)
        return results

    def fan_out(self, notifications: list[Notification]) -> list[dict[str, bool]]:
        return [self.dispatch(n) for n in notifications]


def render_template(template: str, payload: dict) -> str:
    out = template
    for key, value in payload.items():
        out = out.replace("{" + key + "}", str(value))
    return out
