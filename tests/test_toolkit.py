import json
from datetime import date
from pathlib import Path

import pytest

from govcon import output, sam, usaspending

FIXTURES = Path(__file__).parent / "fixtures"


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.calls = []

    def post(self, url, json=None, timeout=None):
        self.calls.append(("POST", url, json))
        return FakeResponse(self.payloads.pop(0))

    def get(self, url, params=None, timeout=None):
        self.calls.append(("GET", url, params))
        return FakeResponse(self.payloads.pop(0))


def load(name):
    return json.loads((FIXTURES / name).read_text())


# USAspending -----------------------------------------------------------------

def test_build_filters_uses_contract_types_and_agency():
    f = usaspending.build_filters("2023-10-01", "2026-09-30", naics=["541330"], agency="Department of Defense")
    assert f["award_type_codes"] == ["A", "B", "C", "D"]
    assert f["naics_codes"] == ["541330"]
    assert f["agencies"][0] == {"type": "awarding", "tier": "toptier", "name": "Department of Defense"}


def test_build_filters_clamps_to_earliest_date():
    f = usaspending.build_filters("2001-01-01", "2026-09-30")
    assert f["time_period"][0]["start_date"] == "2007-10-01"


def test_search_awards_normalizes_records():
    session = FakeSession([load("usaspending_page.json")])
    records, capped = usaspending.search_awards({}, session=session, pause=0)
    assert capped is False
    assert len(records) == 3
    first = records[0]
    assert first["naics"] == "541330"
    assert first["psc"] == "R425"
    assert first["url"].startswith("https://www.usaspending.gov/award/CONT_AWD_SAMPLE0001")
    assert session.calls[0][2]["limit"] == 100


def test_search_awards_reports_cap():
    page = load("usaspending_page.json")
    page["page_metadata"]["hasNext"] = True
    session = FakeSession([page])
    records, capped = usaspending.search_awards({}, max_records=2, session=session, pause=0)
    assert len(records) == 2
    assert capped is True


def test_ending_within_window_sorted():
    records, _ = usaspending.search_awards({}, session=FakeSession([load("usaspending_page.json")]), pause=0)
    upcoming = usaspending.ending_within(records, date(2026, 12, 5), date(2028, 12, 5))
    assert [r["award_id"] for r in upcoming] == ["SAMPLE0001"]


def test_top_recipients_groups_by_name():
    records, _ = usaspending.search_awards({}, session=FakeSession([load("usaspending_page.json")]), pause=0)
    top = output.top_recipients(records)
    assert top[0][0] == "EXAMPLE SYSTEMS INC"
    assert top[0][1] == pytest.approx(51_650_000)
    assert top[0][2] == 2


# SAM.gov ----------------------------------------------------------------------

def test_build_params_dates_and_codes():
    p = sam.build_params(days=30, naics="541330", types=["r", "o"], today=date(2026, 12, 5))
    assert p["postedFrom"] == "11/05/2026"
    assert p["postedTo"] == "12/05/2026"
    assert p["ncode"] == "541330"
    assert p["ptype"] == "r,o"
    assert p["limit"] == 1000


def test_build_params_caps_range_under_one_year():
    p = sam.build_params(days=900, today=date(2026, 12, 5))
    assert p["postedFrom"] == "12/06/2025"


@pytest.mark.parametrize(
    "notice_type,title,stage",
    [
        ("Sources Sought", "Anything", "Shape"),
        ("Special Notice", "Sample RFI: Data Platform", "Shape"),
        ("Special Notice", "Industry Day for Base Energy", "Prepare"),
        ("Presolicitation", "Anything", "Prepare"),
        ("Solicitation", "Anything", "Respond"),
        ("Combined Synopsis/Solicitation", "Anything", "Respond"),
        ("Award Notice", "Anything", "Closed"),
        ("Special Notice", "Anything else", "Watch"),
    ],
)
def test_stage_for(notice_type, title, stage):
    assert sam.stage_for(notice_type, title) == stage


def test_search_and_normalize_opportunities():
    session = FakeSession([load("sam_page.json")])
    rows = sam.search_opportunities({"offset": 0}, api_key="TEST", session=session)
    assert session.calls[0][2]["api_key"] == "TEST"
    recs = [sam.normalize(r, today=date(2026, 12, 5)) for r in rows]
    by_id = {r["notice_id"]: r for r in recs}
    assert by_id["sample-0001"]["stage"] == "Shape"
    assert by_id["sample-0001"]["days_left"] == 7
    assert by_id["sample-0001"]["contact"] == "Sample Contracting Officer"
    assert by_id["sample-0002"]["stage"] == "Prepare"
    # Handles the API's alternate "reponseDeadLine" and "fullname" spellings.
    assert by_id["sample-0003"]["response_deadline"] == "2026-12-09"
    assert by_id["sample-0003"]["contact"] == "Sample Buyer"
    assert by_id["sample-0004"]["stage"] == "Shape"
    assert by_id["sample-0004"]["days_left"] < 0


def test_missing_api_key_exits(monkeypatch):
    monkeypatch.delenv("SAM_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        sam.search_opportunities({}, session=FakeSession([]))


def test_write_csv(tmp_path):
    path = output.write_csv([{"a": 1, "b": "x"}], tmp_path / "out.csv")
    assert path.read_text().splitlines() == ["a,b", "1,x"]


def test_money_format():
    assert output.money(48_250_000) == "$48.2M"
    assert output.money(1_500_000_000) == "$1.5B"
    assert output.money(950) == "$950"
