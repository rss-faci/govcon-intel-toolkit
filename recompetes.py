"""Recompete watch: awards whose period of performance ends soon.

A contract that ends in the next 18 to 24 months is usually being planned
for its next round now. This pulls recent awards and keeps the ones whose
current end date falls inside the window, sorted by end date.

Example:
    python recompetes.py --naics 541330 --agency "Department of Defense" \
        --window-months 24 --min-amount 1000000 --out output/recompetes.csv
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta

from govcon import output, usaspending


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find contract awards coming up for recompete.")
    parser.add_argument("--naics", nargs="*", help="NAICS codes")
    parser.add_argument("--psc", nargs="*", help="Product and Service Codes")
    parser.add_argument("--agency", help='Awarding agency, e.g. "Department of Defense"')
    parser.add_argument("--recipient", help="Incumbent name search text")
    parser.add_argument("--lookback-years", type=int, default=5, help="Years of award activity to scan (default 5)")
    parser.add_argument("--window-months", type=int, default=24, help="End-date window from today (default 24)")
    parser.add_argument("--min-amount", type=float, default=0, help="Skip awards below this value")
    parser.add_argument("--max", type=int, default=2000, help="Maximum awards to scan (default 2000)")
    parser.add_argument("--out", default="output/recompetes.csv", help="CSV output path")
    args = parser.parse_args(argv)

    if not any([args.naics, args.psc, args.agency, args.recipient]):
        parser.error("add at least one filter: --naics, --psc, --agency or --recipient")

    today = date.today()
    filters = usaspending.build_filters(
        since=date(today.year - args.lookback_years, today.month, 1).isoformat(),
        until=today.isoformat(),
        naics=args.naics,
        psc=args.psc,
        agency=args.agency,
        recipient=args.recipient,
    )
    records, capped = usaspending.search_awards(filters, max_records=args.max)
    records = [r for r in records if r["amount"] >= args.min_amount]
    window_end = today + timedelta(days=round(args.window_months * 30.44))
    upcoming = usaspending.ending_within(records, today, window_end)

    for rec in upcoming:
        rec["months_to_end"] = round((date.fromisoformat(rec["end_date"][:10]) - today).days / 30.44, 1)

    path = output.write_csv(upcoming, args.out)
    print(f"Scanned {len(records)} awards. {len(upcoming)} end within {args.window_months} months.")
    if capped:
        print("Note: the scan was capped. Narrow the filters or raise --max.")
    for rec in upcoming[:15]:
        print(f"  {rec['end_date']}  {output.money(rec['amount']):>10}  {rec['recipient'][:40]:<40}  {rec['award_id']}")
    print("\nEnd dates are current as reported. Options and extensions can move them.")
    print(f"Saved {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
