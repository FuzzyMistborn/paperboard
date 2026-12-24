"""Unit systems: metric, imperial, and following Home Assistant."""

import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from custom_components.paperboard import units
from custom_components.paperboard.fonts import load_fonts
from custom_components.paperboard.layouts import Snapshot
from custom_components.paperboard.style import Theme
from custom_components.paperboard.svg import Svg
from custom_components.paperboard.text import Measurer
from custom_components.paperboard.widgets import Rect, _wind, now_block
from custom_components.paperboard.widgets_weather import daily, hourly_table

TZ = ZoneInfo("Europe/Stockholm")
NOW = dt.datetime(2026, 11, 8, 12, 15, tzinfo=TZ)
FIXTURE = Path(__file__).parent / "fixtures/states/owner_2026-11-08.json"


@pytest.mark.parametrize(("value", "quantity", "source", "system", "expected", "label"), [
    (20, "temperature", "°C", "imperial", 68.0, "°F"),
    (68, "temperature", "°F", "metric", 20.0, "°C"),
    (36, "wind", "km/h", "metric", 10.0, "m/s"),
    (10, "wind", "m/s", "imperial", 22.369, "mph"),
    (5, "wind", "mph", "metric", 2.2352, "m/s"),
    (25.4, "precipitation", "mm", "imperial", 1.0, "in"),
    (1, "precipitation", "in", "metric", 25.4, "mm"),
    (1013.25, "pressure", "hPa", "imperial", 29.921, "inHg"),
])
def test_convert(value, quantity, source, system, expected, label) -> None:
    got, unit = units.convert(value, quantity, source, system)
    assert unit == label
    assert got == pytest.approx(expected, rel=1e-3)


def test_same_unit_is_untouched() -> None:
    assert units.convert(3.2, "temperature", "°C", "metric") == (3.2, "°C")


def test_unknown_unit_is_passed_through_not_guessed() -> None:
    assert units.convert(7, "wind", "furlongs/fortnight", "imperial") == \
        (7, "furlongs/fortnight")
    assert units.convert("unknown", "temperature", "°C", "imperial")[0] == "unknown"


def test_auto_follows_home_assistant() -> None:
    assert units.resolve("auto", ha_is_metric=True) == "metric"
    assert units.resolve("auto", ha_is_metric=False) == "imperial"
    assert units.resolve("imperial", ha_is_metric=True) == "imperial"
    assert units.resolve("nonsense", ha_is_metric=True) == "metric"


def _snapshot(system: str, **extra) -> Snapshot:
    fx = json.loads(FIXTURE.read_text())
    return Snapshot(
        lang="en", now=NOW, width=800, height=480, screen_name="x", unit_system=system,
        states={"weather.forecast_home": fx["states"]["weather.forecast_home"]},
        roles={"weather": "weather.forecast_home"},
        forecasts={"daily": fx["weather_forecasts"]["weather.forecast_home"]["daily"],
                   "hourly": fx["weather_forecasts"]["weather.forecast_home"]["hourly"]},
        **extra)


def test_snapshot_imperial_converts_everything() -> None:
    snap = _snapshot("imperial")
    attrs = snap.states["weather.forecast_home"]["attributes"]
    assert attrs["temperature_unit"] == "°F"
    assert attrs["temperature"] == pytest.approx(3.2 * 9 / 5 + 32)
    assert attrs["wind_speed_unit"] == "mph"
    assert attrs["wind_speed"] == pytest.approx(5.4 / 1.609344, rel=1e-3)
    assert attrs["pressure_unit"] == "inHg"
    assert attrs["precipitation_unit"] == "in"
    day = snap.forecasts["daily"][0]
    assert day["temperature"] == pytest.approx(4.3 * 9 / 5 + 32)
    assert day["wind_speed"] == pytest.approx(8.6 / 1.609344, rel=1e-3)


def test_snapshot_metric_shows_ms_and_mm() -> None:
    attrs = _snapshot("metric").states["weather.forecast_home"]["attributes"]
    assert attrs["wind_speed_unit"] == "m/s"
    assert attrs["wind_speed"] == pytest.approx(5.4 / 3.6)
    assert attrs["temperature_unit"] == "°C"
    assert attrs["temperature"] == 3.2


def test_snapshot_does_not_mutate_its_input() -> None:
    fx = json.loads(FIXTURE.read_text())["states"]["weather.forecast_home"]
    before = json.dumps(fx, sort_keys=True)
    Snapshot(lang="en", now=NOW, width=800, height=480, screen_name="x",
             unit_system="imperial", states={"weather.forecast_home": fx},
             roles={"weather": "weather.forecast_home"})
    assert json.dumps(fx, sort_keys=True) == before


def test_wind_text_follows_system() -> None:
    for system, unit in (("metric", "m/s"), ("imperial", "mph")):
        attrs = _snapshot(system).states["weather.forecast_home"]["attributes"]
        assert _wind(attrs, "en").endswith(f" {unit}")


def test_now_block_and_forecast_widgets_render_imperial() -> None:
    snap = _snapshot("imperial")
    svg = Svg(800, 480)
    assert now_block(svg, Rect(0, 0, 400, 300), snap, Measurer(load_fonts()), "en", Theme())
    out = str(svg)
    assert "mph" in out and "inHg" in out
    assert "m/s" not in out and "hPa" not in out
    assert "°" in out
    table = Svg(800, 480)
    assert hourly_table(table, Rect(0, 0, 800, 300), snap, Measurer(load_fonts()), Theme())
    assert "mph" in str(table) and "m/s" not in str(table)


def test_rain_threshold_is_unit_independent() -> None:
    """A 12 mm day is a warning day in either unit system."""
    rows = [{"datetime": "2026-11-08T11:00:00+00:00", "condition": "pouring",
             "temperature": 8, "templow": 4, "precipitation": 12.0, "wind_speed": 3.0}]
    base = json.loads(FIXTURE.read_text())["states"]["weather.forecast_home"]
    out = {}
    for system in ("metric", "imperial"):
        snap = Snapshot(lang="en", now=NOW, width=800, height=480, screen_name="x",
                        unit_system=system, states={"weather.forecast_home": base},
                        roles={"weather": "weather.forecast_home"}, forecasts={"daily": rows})
        svg = Svg(800, 480)
        assert daily(svg, Rect(0, 0, 400, 154), snap, Measurer(load_fonts()), Theme())
        out[system] = str(svg)
    assert " mm" in out["metric"] and " in" in out["imperial"]
    assert "rect" in out["metric"] and out["metric"].count("<rect") == out["imperial"].count(
        "<rect")


def test_garbage_never_raises() -> None:
    for junk in (None, "x", 5, [], [None, 3, "a"], {"hourly": None}, {"daily": [None, 1]}):
        snap = Snapshot(lang="en", now=NOW, width=10, height=10, screen_name="x",
                        unit_system="imperial",
                        states={"weather.x": {"attributes": {"temperature": junk,
                                                             "wind_speed": junk}}},
                        roles={"weather": "weather.x"},
                        forecasts=junk if isinstance(junk, dict) else {"daily": junk})
        assert snap is not None
