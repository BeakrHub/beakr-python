"""``client.usage``: ``GET /v1/usage`` with combined dimensions, paging and CSV."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx
import respx

from beakr_sdk import Beakr

BASE = "https://api.test"


def _client() -> Beakr:
    client = Beakr(api_key="bk_live_test", base_url=BASE)
    client._sleep = lambda _seconds: None
    return client


def test_report_sends_the_dimensions_comma_separated_and_the_window():
    with respx.mock(base_url=BASE) as router:
        route = router.get("/v1/usage").mock(
            return_value=httpx.Response(
                200, json={"data": [], "next_cursor": None, "has_more": False, "total": {}}
            )
        )
        client = _client()
        client.usage.report(
            group_by=["user", "project", "day"],
            start=datetime(2026, 12, 1, tzinfo=timezone.utc),
            scope="org",
            project_id="p1",
        )
    params = route.calls[0].request.url.params
    assert params["group_by"] == "user,project,day"
    assert params["from"] == "2026-12-01T00:00:00+00:00"
    assert params["scope"] == "org"
    assert params["project_id"] == "p1"
    assert "format" not in params


def test_rows_follow_the_cursor():
    pages = [
        {"data": [{"day": "2026-12-01"}], "next_cursor": "c2", "has_more": True, "total": {}},
        {"data": [{"day": "2026-12-02"}], "next_cursor": None, "has_more": False, "total": {}},
    ]
    with respx.mock(base_url=BASE) as router:
        router.get("/v1/usage").mock(side_effect=[httpx.Response(200, json=p) for p in pages])
        rows = list(_client().usage.rows(group_by="day"))
    assert [row["day"] for row in rows] == ["2026-12-01", "2026-12-02"]


def test_export_csv_returns_the_text():
    body = "user,user_name\r\nu1,Ada\r\n"
    with respx.mock(base_url=BASE) as router:
        route = router.get("/v1/usage").mock(
            return_value=httpx.Response(200, text=body, headers={"content-type": "text/csv"})
        )
        text = _client().usage.export_csv(group_by="user", scope="org")
    assert text == body
    assert route.calls[0].request.url.params["format"] == "csv"


def test_an_end_date_includes_its_day():
    from datetime import date

    with respx.mock(base_url=BASE) as router:
        route = router.get("/v1/usage").mock(
            return_value=httpx.Response(
                200, json={"data": [], "next_cursor": None, "has_more": False, "total": {}}
            )
        )
        _client().usage.report(start=date(2026, 12, 7), end=date(2026, 12, 7))
    params = route.calls[0].request.url.params
    assert (params["from"], params["to"]) == ("2026-12-07", "2026-12-08")


def test_a_day_string_end_includes_its_day_and_a_time_end_is_sent_as_is():
    from datetime import datetime, timezone

    sent = []
    with respx.mock(base_url=BASE) as router:
        route = router.get("/v1/usage").mock(
            return_value=httpx.Response(
                200, json={"data": [], "next_cursor": None, "has_more": False, "total": {}}
            )
        )
        client = _client()
        client.usage.report(start="2026-12-07", end="2026-12-07")
        client.usage.report(end=datetime(2026, 12, 7, 15, tzinfo=timezone.utc))
        client.usage.report(end="2026-12-07T15:00:00Z")
        sent = [call.request.url.params.get("to") for call in route.calls]
    assert sent == ["2026-12-08", "2026-12-07T15:00:00+00:00", "2026-12-07T15:00:00Z"]
