"""CSV output and console summaries."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path


def write_csv(records: list[dict], path: str) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if not records:
        out.write_text("")
        return out
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)
    return out


def money(value: float) -> str:
    for unit, size in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(value) >= size:
            return f"${value / size:,.1f}{unit}"
    return f"${value:,.0f}"


def top_recipients(records: list[dict], n: int = 10) -> list[tuple[str, float, int]]:
    totals: dict[str, float] = defaultdict(float)
    counts: Counter = Counter()
    for rec in records:
        totals[rec["recipient"]] += rec["amount"]
        counts[rec["recipient"]] += 1
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:n]
    return [(name, total, counts[name]) for name, total in ranked]


def print_award_summary(records: list[dict], capped: bool) -> None:
    total = sum(r["amount"] for r in records)
    print(f"{len(records)} awards, {money(total)} total obligated value")
    if capped:
        print("Note: results were capped. Narrow the filters or raise --max for a full pull.")
    print("\nTop recipients by value:")
    for name, value, count in top_recipients(records):
        print(f"  {money(value):>10}  {count:>4} awards  {name}")
