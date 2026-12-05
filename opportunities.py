"""Active layer: open SAM.gov notices, staged as a pipeline.

Needs a SAM.gov public API key in the SAM_API_KEY environment variable.

Example:
    python opportunities.py --naics 541330 --days 30 --types r p o k s \
        --out output/notices.csv
"""

from __future__ import annotations

import argparse
from collections import Counter

from govcon import output, sam


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pull SAM.gov notices and stage them as a pipeline.")
    parser.add_argument("--naics", help="One NAICS code")
    parser.add_argument("--psc", help="One Product and Service Code")
    parser.add_argument("--days", type=int, default=30, help="Posted in the last N days (max 364)")
    parser.add_argument(
        "--types",
        nargs="*",
        default=["r", "p", "o", "k", "s"],
        choices=sorted(sam.NOTICE_TYPES),
        help="Notice type codes (default: r p o k s)",
    )
    parser.add_argument("--set-aside", help="Set-aside code, e.g. SBA, 8A, SDVOSBC, WOSB")
    parser.add_argument("--organization", help="Department or sub-tier name")
    parser.add_argument("--include-past", action="store_true", help="Keep notices whose deadline has passed")
    parser.add_argument("--out", default="output/notices.csv", help="CSV output path")
    args = parser.parse_args(argv)

    params = sam.build_params(
        days=args.days,
        naics=args.naics,
        psc=args.psc,
        types=args.types,
        set_aside=args.set_aside,
        organization=args.organization,
    )
    rows = [sam.normalize(r) for r in sam.search_opportunities(params)]
    if not args.include_past:
        rows = [r for r in rows if r["days_left"] == "" or r["days_left"] >= 0]

    order = {name: i for i, (name, _) in enumerate(sam.STAGES)}
    rows.sort(key=lambda r: (order.get(r["stage"], 99), r["days_left"] if r["days_left"] != "" else 9999))

    path = output.write_csv(rows, args.out)
    counts = Counter(r["stage"] for r in rows)
    print(f"{len(rows)} notices")
    for name, meaning in sam.STAGES:
        if counts.get(name):
            print(f"  {name:<8} {counts[name]:>4}  {meaning}")
    due = [r for r in rows if r["days_left"] != "" and r["days_left"] <= 14]
    if due:
        print(f"\nDue in the next 14 days: {len(due)}")
        for r in due[:10]:
            print(f"  {r['response_deadline']}  {r['notice_type'][:24]:<24}  {r['title'][:60]}")
    print(f"\nSaved {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
