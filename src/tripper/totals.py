"""Bundle totals: never let the model do the arithmetic.

Input (trips/<slug>/bundles.json):
{
  "travellers": 1,
  "bundles": {
    "cheapest": {"items": [
      {"kind": "flight", "label": "BUD→LIS W6 1234", "price": 89, "currency": "EUR",
       "per": "person", "status": "live", "source": "kiwi", "url": "https://..."},
      {"kind": "stay", "label": "Lisbon, 3 nights, Casa X", "price": 240, "currency": "EUR",
       "per": "group", "status": "live", "source": "airbnb", "url": "..."}
    ]},
    "best_value": {...}, "comfort": {...}
  }
}
per: "person" (multiply by travellers) or "group" (already the total).
status: "live" | "estimated".
"""
from __future__ import annotations

from typing import Callable

REQUIRED = ("kind", "label", "price", "currency", "per", "status", "source")


def validate(doc: dict) -> list[str]:
    errs = []
    for bname, b in doc.get("bundles", {}).items():
        for i, it in enumerate(b.get("items", [])):
            for k in REQUIRED:
                if k not in it:
                    errs.append(f"{bname}[{i}] missing {k}")
            if it.get("per") not in ("person", "group"):
                errs.append(f"{bname}[{i}] per must be person|group")
            if it.get("status") not in ("live", "estimated"):
                errs.append(f"{bname}[{i}] status must be live|estimated")
            if it.get("status") == "live" and not it.get("url"):
                errs.append(f"{bname}[{i}] live price without url")
    return errs


def compute(doc: dict, currency: str, convert: Callable[[float, str, str], float]) -> dict:
    n = int(doc.get("travellers", 1))
    out = {}
    for bname, b in doc["bundles"].items():
        group_total = 0.0
        estimated = 0.0
        by_kind: dict[str, float] = {}
        for it in b["items"]:
            amount = convert(float(it["price"]), it["currency"], currency)
            if it["per"] == "person":
                amount *= n
            group_total += amount
            by_kind[it["kind"]] = by_kind.get(it["kind"], 0.0) + amount
            if it["status"] == "estimated":
                estimated += amount
        out[bname] = {
            "group_total": round(group_total, 2),
            "per_person": round(group_total / n, 2),
            "by_kind": {k: round(v, 2) for k, v in by_kind.items()},
            "estimated_share": round(estimated / group_total, 2) if group_total else 0,
            "currency": currency,
        }
    return out
