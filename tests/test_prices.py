"""Price adapters: owner's HACS nordpool shape, bare floats, ENTSO-e, core service, garbage."""

import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from custom_components.paperboard.prices import PriceSnapshot, from_service, from_state

TZ = ZoneInfo("Europe/Stockholm")
NOW = dt.datetime(2026, 11, 8, 12, 15, tzinfo=TZ)
FIXTURE = Path(__file__).parent / "fixtures/states/owner_2026-11-08.json"


def _owner_state() -> dict:
    return json.loads(FIXTURE.read_text())["states"]["sensor.nordpool_kwh_se3_sek_2_10_025"]


def test_owner_nordpool_raw_today() -> None:
    series = from_state(_owner_state(), NOW)
    assert len(series.points) == 96
    assert series.points[0].start == dt.datetime(2026, 11, 8, 0, 0, tzinfo=TZ)
    assert series.unit == "SEK/kWh" and series.includes_fees is True
    hourly = series.hourly()
    assert len(hourly) == 24 and hourly[0].end - hourly[0].start == dt.timedelta(hours=1)
    start, mean = series.cheapest_window(2, NOW)
    assert start >= NOW.replace(minute=0) and 0 < mean < 5


def test_bare_floats_and_cents() -> None:
    state = {"state": "150", "attributes": {"today": [100.0] * 24, "tomorrow": [],
                                            "price_in_cents": True}}
    series = from_state(state, NOW)
    assert len(series.points) == 24 and series.points[0].value == 1.0
    assert series.current == 1.5


def test_entsoe_shape() -> None:
    state = {"state": "0.3", "attributes": {"prices_today": [
        {"time": "2026-11-08T00:00:00+01:00", "price": 0.2},
        {"time": "2026-11-08T01:00:00+01:00", "price": 0.3}]}}
    series = from_state(state, NOW)
    assert [p.value for p in series.points] == [0.2, 0.3]
    assert series.points[1].end - series.points[1].start == dt.timedelta(hours=1)


def test_entsoe_price_now_is_the_hour_covering_now_not_the_day_average() -> None:
    """Issue #6: ENTSO-e's list sits on its average sensor; the state is not the price now."""
    state = {"state": "0.25", "attributes": {"prices_today": [
        {"time": "2026-11-08 11:00:00+01:00", "price": 0.2},
        {"time": "2026-11-08 12:00:00+01:00", "price": 0.4},
        {"time": "2026-11-08 13:00:00+01:00", "price": 0.15}]}}
    assert from_state(state, NOW).current == 0.4


def test_entsoe_price_now_falls_back_to_the_state_without_a_covering_hour() -> None:
    state = {"state": "0.25", "attributes": {"prices_today": [
        {"time": "2026-11-08T00:00:00+01:00", "price": 0.2}]}}
    assert from_state(state, NOW).current == 0.25


def test_core_service_mwh_to_kwh() -> None:
    resp = {"SE3": [{"start": "2026-11-08T00:00:00+01:00", "end": "2026-11-08T01:00:00+01:00",
                     "price": 1234.0}]}
    series = from_service(resp, "SE3", "SEK")
    assert series.points[0].value == 1.234 and series.includes_fees is False


def test_garbage_never_raises() -> None:
    for state in (None, {}, {"state": "unavailable", "attributes": {"raw_today": "x"}},
                  {"state": "1", "attributes": {"today": [1, None, "a"]}},
                  {"state": "1", "attributes": {"raw_today": [{"start": "bad", "value": 1}]}}):
        series = from_state(state, NOW)
        assert series.cheapest_window(2, NOW) is None or series.points


def test_snapshot_roundtrip() -> None:
    series = from_state(_owner_state(), NOW)
    assert PriceSnapshot.of(series).series() == series


async def test_core_nordpool_provider(hass, freezer) -> None:
    from homeassistant.core import SupportsResponse
    from homeassistant.helpers import entity_registry as er
    from pytest_homeassistant.common import MockConfigEntry

    from custom_components.paperboard.data import PriceProvider

    freezer.move_to(NOW)
    np_entry = MockConfigEntry(domain="nordpool", data={"currency": "SEK", "areas": ["SE3"]})
    np_entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create("sensor", "nordpool", "se3_price",
                                           config_entry=np_entry,
                                           suggested_object_id="se3_price")
    calls = []

    async def handler(call):
        calls.append(call.data)
        day = dt.datetime.fromisoformat(call.data["date"]).replace(tzinfo=dt.UTC)
        step = dt.timedelta(minutes=15)
        return {"SE3": [{"start": (day + i * step).isoformat(),
                         "end": (day + (i + 1) * step).isoformat(), "price": price}
                        for i, price in enumerate((2000, 1000, 3000, 4000) * 24)]}

    hass.services.async_register("nordpool", "get_prices_for_date", handler,
                                 supports_response=SupportsResponse.ONLY)
    provider = PriceProvider(hass, "sensor.se3_price")
    await provider.async_refresh()
    series = provider.series()
    assert calls == [
        {"config_entry": np_entry.entry_id, "date": "2026-11-08"},
        {"config_entry": np_entry.entry_id, "date": "2026-11-09"},
    ]
    assert len(series.points) == 192
    assert series.points[0].value == 2.0 and series.unit == "SEK/kWh"
    assert [point.value for point in series.hourly()] == [2.5] * 48


async def test_hacs_nordpool_with_config_entry_reads_attributes(hass) -> None:
    """The owner's HACS nordpool: platform "nordpool" with a config entry, prices in
    raw_today. Found live on 2026-11-08: it was taken for core and drew no price bars."""
    from homeassistant.helpers import entity_registry as er
    from pytest_homeassistant.common import MockConfigEntry

    from custom_components.paperboard.data import PriceProvider

    np_entry = MockConfigEntry(domain="nordpool", data={})
    np_entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create("sensor", "nordpool", "hacs_se3",
                                           config_entry=np_entry,
                                           suggested_object_id="hacs_se3")
    owner = _owner_state()
    hass.states.async_set("sensor.hacs_se3", owner["state"], owner["attributes"])
    provider = PriceProvider(hass, "sensor.hacs_se3")
    await provider.async_refresh()  # no core service registered: must not be needed
    assert len(provider.series().points) == 96


def test_cheapest_window_stays_inside_the_chart() -> None:
    """2026-11-16 17:54: tomorrow's 22-00 was the cheapest pair, past the 24 h axis; the
    bracket then had no bar under it, price_chart raised and the whole timeline vanished."""
    day = dt.datetime(2026, 11, 16, tzinfo=TZ)
    rows = [{"start": (day + dt.timedelta(hours=h)).isoformat(),
             "end": (day + dt.timedelta(hours=h + 1)).isoformat(),
             "value": 1.0 if h >= 46 else 3.0} for h in range(48)]
    series = from_state({"state": "3.0", "attributes": {"raw_today": rows}}, day)
    now = day.replace(hour=17)
    assert series.cheapest_window(2, now)[0].hour == 22  # unbounded: tomorrow 22:00
    start, _ = series.cheapest_window(2, now, now + dt.timedelta(hours=24))
    assert start + dt.timedelta(hours=2) <= now + dt.timedelta(hours=24)
