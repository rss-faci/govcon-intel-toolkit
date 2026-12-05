"""Historical layer: who won, how much, and from which office.

Example:
    python awards.py --naics 541330 --agency "Department of Defense" \
        --since 2023-10-01 --until 2026-09-30 --out output/awards.csv
"""

from __future__ import annotations

import argparse
from datetime import date

from govcon import output, usaspending


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pull federal contract awards from USAspending.gov.")
    parser.add_argument("--naics", nargs="*", help="NAICS codes, e.g. 541330 541715")
    parser.add_argument("--psc", nargs="*", help="Product and Service Codes, e.g. AC13 R425")
    parser.add_argument("--agency", help='Awarding agency, e.g. "Department of Defense"')
    parser.add_argument("--recipient", help="Recipient name search text")
    parser.add_argument("--keyword", nargs="*", help="Keywords in award descriptions")
    parser.add_argument("--since", default=f"{date.today().year - 3}-10-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--until", default=date.today().isoformat(), help="End date (YYYY-MM-DD)")
    parser.add_argument("--max", type=int, default=1000, help="Maximum awards to pull (default 1000)")
    parser.add_argument("--out", default="output/awards.csv", help="CSV output path")
    args = parser.parse_args(argv)

    if not any([args.naics, args.psc, args.agency, args.recipient, args.keyword]):
        parser.error("add at least one filter: --naics, --psc, --agency, --recipient or --keyword")

    filters = usaspending.build_filters(
        since=args.since,
        until=args.until,
        naics=args.naics,
        psc=args.psc,
        agency=args.agency,
        recipient=args.recipient,
        keywords=args.keyword,
    )
    records, capped = usaspending.search_awards(filters, max_records=args.max)
    path = output.write_csv(records, args.out)
    output.print_award_summary(records, capped)
    print(f"\nSaved {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
