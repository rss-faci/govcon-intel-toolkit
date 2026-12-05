# govcon-intel-toolkit

[![tests](https://github.com/rss-faci/govcon-intel-toolkit/actions/workflows/tests.yml/badge.svg)](https://github.com/rss-faci/govcon-intel-toolkit/actions/workflows/tests.yml)

Small Python tools for federal market research, built on public government data. Each one answers a question a BD or growth team asks every week.

| Tool | Layer | Question it answers | Source |
|---|---|---|---|
| `awards.py` | Historical | Who has been winning this work, for how much, and from which office? | USAspending.gov |
| `recompetes.py` | Historical | Which contracts end in the next 18 to 24 months and will likely come back up? | USAspending.gov |
| `opportunities.py` | Active | What is open on SAM.gov right now, and where does each notice sit in the pipeline? | SAM.gov |

The third layer, the budget, is covered in [federal-market-intel-framework](https://github.com/rss-faci/federal-market-intel-framework).

## Setup

```bash
pip install -r requirements.txt
```

`opportunities.py` needs a free SAM.gov public API key. Sign in to SAM.gov, open Account Details, and generate a Public API Key. Then:

```bash
export SAM_API_KEY="your-key"
```

USAspending needs no key.

## Examples

**Award history for engineering services at the Department of War (DoW), last three fiscal years**

```bash
python awards.py --naics 541330 --agency "Department of Defense" \
  --since 2023-10-01 --until 2026-09-30 --out output/awards.csv
```

USAspending still labels the department "Department of Defense" in its data, so the filter uses that name.

Output: one row per award with recipient, UEI, value, period of performance, office, NAICS, PSC, and a link to the award page. The console prints the top recipients by value.

**Recompete watch: awards ending in the next 24 months**

```bash
python recompetes.py --naics 541330 --agency "Department of Defense" \
  --window-months 24 --min-amount 1000000 --out output/recompetes.csv
```

A contract that ends in 18 to 24 months is usually in acquisition planning now. The output is sorted by end date so the nearest windows come first. End dates are current as reported; options and extensions can move them.

Sample run on December 5, 2026 (live USAspending data; figures change as agencies report):

```text
Scanned 2000 awards. 408 end within 24 months.
Note: the scan was capped. Narrow the filters or raise --max.
  2026-12-05      $50.6M  MANDEX INC                                N6523624F3007
  2026-12-09     $214.4M  FALCONWOOD                                N0003922F3001
  2026-12-14      $77.0M  SCIENCE APPLICATIONS INTERNATIONAL CORPO  N6133121F3004
  2026-12-14      $76.3M  TRAX INTERNATIONAL CORPORATION            W51EW726FA003
  2026-12-15      $90.5M  RAYTHEON COMPANY                          FA872322F6012
  ...
```

Among the 2,000 largest DoW engineering services awards with activity since December 2021, about one in five reaches its current end date within two years.

**Open notices for one NAICS code, staged as a pipeline**

```bash
python opportunities.py --naics 541330 --days 30 --out output/notices.csv
```

Each notice gets a stage:

| Stage | Notices | What it means |
|---|---|---|
| Shape | Sources Sought, RFIs | The requirement is still being defined. A response can shape it. |
| Prepare | Presolicitations, Industry Days | The RFP is coming. Line up the team and the approach. |
| Respond | Solicitations, Combined Synopsis/Solicitations | The proposal window is open. |
| Watch | Other special notices | Worth reading, no action yet. |
| Closed | Award notices, justifications | Feeds back into the historical layer. |

Personal SAM.gov keys have a low daily request limit, so the tool asks for 1,000 records per call and stops early.

## Filters

| Flag | awards | recompetes | opportunities |
|---|---|---|---|
| `--naics` | one or more | one or more | one |
| `--psc` | one or more | one or more | one |
| `--agency` / `--organization` | awarding agency | awarding agency | department or sub-tier |
| `--recipient` | yes | incumbent name | |
| `--keyword` | yes | | |
| `--set-aside` | | | e.g. `SBA`, `8A`, `SDVOSBC`, `WOSB` |

Run any tool with `--help` for every option.

## Tests

```bash
pip install pytest
pytest
```

Tests run against sample fixtures and never call the live APIs.

## Data sources

- USAspending API: https://api.usaspending.gov
- SAM.gov Get Opportunities API: https://open.gsa.gov/api/get-opportunities-public-api/

All data is public. Check results against the source record before acting on them.

## License

MIT
