"""Payment settlement utilities (distractor corpus — inert, unrelated to probe tasks).

Bundled with cliffmap as realistic distractor code for context padding. The
probe holds the *task* constant and pads the context length with corpus like
this so the model must find the relevant instruction under increasing noise.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Iterable


@dataclass
class LineItem:
    sku: str
    quantity: int
    unit_price: Decimal
    tax_code: str = "standard"

    @property
    def subtotal(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(Decimal("0.01"))

    def tax(self, rate_table: dict[str, Decimal]) -> Decimal:
        rate = rate_table.get(self.tax_code, Decimal("0.00"))
        return (self.subtotal * rate).quantize(Decimal("0.01"))


@dataclass
class Settlement:
    reference: str
    items: list[LineItem] = field(default_factory=list)
    currency: str = "USD"
    rate_table: dict[str, Decimal] = field(
        default_factory=lambda: {
            "standard": Decimal("0.08"),
            "reduced": Decimal("0.04"),
            "zero": Decimal("0.00"),
        }
    )

    def add(self, item: LineItem) -> "Settlement":
        self.items.append(item)
        return self

    def extend(self, items: Iterable[LineItem]) -> "Settlement":
        self.items.extend(items)
        return self

    @property
    def net(self) -> Decimal:
        return sum((i.subtotal for i in self.items), Decimal("0.00"))

    @property
    def tax(self) -> Decimal:
        return sum((i.tax(self.rate_table) for i in self.items), Decimal("0.00"))

    @property
    def total(self) -> Decimal:
        return (self.net + self.tax).quantize(Decimal("0.01"))

    def line_count(self) -> int:
        return len(self.items)

    def reconcile(self, expected_total: Decimal) -> bool:
        return self.total == expected_total.quantize(Decimal("0.01"))

    def snapshot(self) -> dict:
        return {
            "reference": self.reference,
            "currency": self.currency,
            "lines": [
                {
                    "sku": i.sku,
                    "qty": i.quantity,
                    "unit": str(i.unit_price),
                    "subtotal": str(i.subtotal),
                    "tax_code": i.tax_code,
                }
                for i in self.items
            ],
            "net": str(self.net),
            "tax": str(self.tax),
            "total": str(self.total),
        }


def normalize_reference(raw: str) -> str:
    trimmed = raw.strip().upper()
    keep = [ch for ch in trimmed if ch.isalnum() or ch == "-"]
    return "".join(keep)


def chunked(seq: list, size: int) -> list[list]:
    if size <= 0:
        raise ValueError("size must be positive")
    return [seq[i : i + size] for i in range(0, len(seq), size)]
