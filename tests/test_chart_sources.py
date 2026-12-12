"""Timeline series beyond price and solar (B-119): temperature, precipitation, fallback."""

import datetime as dt
import math
from zoneinfo import ZoneInfo

import pytest

from custom_components.paperboard import widget_registry  # noqa: F401  (registers widgets)
from custom_components.paperboard.compose import REGISTRY
from custom_components.paperboard.fonts import FONT_DIR, load_fonts
from custom_components.paperboard.layouts import Snapshot
from custom_components.paperboard.pipeline import PanelProfile, render
from custom_components.paperboard.style import Theme
from custom_components.paperboard.svg import Svg
from custom_components.paperboard.text import Measurer
from custom_components.paperboard.widgets import Rect
from custom_components.paperboard.widgets_series import SOURCES, hourly_forecast
from tests.golden_util import assert_golden

TZ = ZoneInfo("Europe/Stockholm")
NOW = dt.datetime(2026, 11, 30, 12, 20, tzinfo=TZ)


def hourly(rain=True, hours=30):
    """A winter day: -4° at night to +3° mid-afternoon, a rain shower in the evening."""
    start = NOW.replace(minute=0)
    rows = []
    for h in range(-2, hours):
        t = start + dt.timedelta(hours=h)
        temp = -0.5 + 3.5 * math.cos((t.hour - 14) / 24 * 2 * math.pi)
        mm = (0.2, 1.4, 3.1, 0.6)[t.hour - 17] if rain and 17 <= t.hour <= 20 and h < 24 else 0
        rows.append({"datetime": t.astimezone(dt.UTC).isoformat(), "temperature": round(temp, 1),
                     "precipitation": mm, "condition": "cloudy"})
    return rows


@pytest.fixture(scope="module")
def measure() -> Measurer:
    return Measurer(load_fonts())


def timeline(snap: Snapshot, measure: Measurer, **options) -> tuple[bool, bytes]:
    svg, theme = Svg(800, 480), Theme()
    ok = REGISTRY["timeline"](svg, Rect(8, 120, 784, 300), snap, measure, theme, options)
    return ok, render(str(svg), PanelProfile(), FONT_DIR).png


def snap(forecast=None, lang="en", **kw) -> Snapshot:
    return Snapshot(now=NOW, width=800, height=480, screen_name="x", lang=lang,
                    forecasts={"hourly": forecast} if forecast is not None else {}, **kw)


def test_registry_knows_every_source():
    assert {"price", "solar_forecast", "temperature", "precipitation"} <= set(SOURCES)


def test_hourly_forecast_skips_bad_rows():
    rows = [{"datetime": "nope", "temperature": 1}, {"datetime": NOW.isoformat()},
            {"datetime": NOW.isoformat(), "temperature": "4.5"}]
    assert hourly_forecast(snap(rows), "temperature") == [(NOW, 4.5)]


def test_temperature_and_rain(measure):
    ok, png = timeline(snap(hourly()), measure, series=["temperature", "precipitation"],
                       night="none")
    assert ok
    assert_golden("chart_temperature_rain", png)


def test_dry_day_says_so(measure):
    ok, png = timeline(snap(hourly(rain=False), lang="sv"), measure,
                       series=["temperature", "precipitation"], night="none")
    assert ok
    assert_golden("chart_temperature_dry_sv", png)


def test_fallback_when_price_and_solar_are_absent(measure):
    """A home with weather but no price or solar: the default fallback draws a chart."""
    ok, png = timeline(snap(hourly()), measure, series=["solar_forecast", "price"], night="none")
    assert ok
    assert_golden("chart_fallback_weather", png)


def test_fallback_can_be_switched_off(measure):
    ok, _ = timeline(snap(hourly()), measure, series=["price"], fallback=[])
    assert not ok


def test_nothing_to_draw_drops_the_area(measure):
    ok, _ = timeline(snap(None), measure, series=["price", "temperature"])
    assert not ok


def test_unknown_series_is_ignored(measure):
    ok, _ = timeline(snap(hourly()), measure, series=["nonsense", "temperature"])
    assert ok


def history(hours=14):
    """Outdoor temperature, one reading per 20 min, falling from 3° to -1°."""
    start = NOW - dt.timedelta(hours=hours)
    return [((start + dt.timedelta(minutes=20 * i)).isoformat(), round(3 - i * 4 / (hours * 3), 2))
            for i in range(hours * 3)]


def history_snap(**kw) -> Snapshot:
    return snap(hourly(), history=history(),
                roles={"chart_sensor": "sensor.outdoor"},
                states={"sensor.outdoor": {"state": "-1.0", "attributes": {
                    "unit_of_measurement": "°C", "friendly_name": "Outdoor"}}}, **kw)


def test_history_then_forecast(measure):
    """Past 12 h of a sensor, then the forecast, on one axis; 'now' in the middle."""
    ok, png = timeline(history_snap(), measure, series=["history", "temperature"],
                       past_hours=12, night="none")
    assert ok
    assert_golden("chart_history_past12", png)


def test_history_needs_points(measure):
    ok, _ = timeline(snap(hourly()), measure, series=["history"], fallback=[])
    assert not ok


def test_numeric_points_skip_text_states():
    from types import SimpleNamespace as S

    from custom_components.paperboard.data import numeric_points
    t = NOW
    pts = numeric_points([S(state="1.5", last_changed=t), S(state="unavailable", last_changed=t),
                          S(state="unknown", last_changed=t), S(state="2", last_changed=t)])
    assert [v for _, v in pts] == [1.5, 2.0]


def test_price_and_temperature_mixed_units(measure):
    """Two units in one stack: each band keeps its own scale and unit (T-06)."""
    import json
    from pathlib import Path

    from custom_components.paperboard.prices import PriceSnapshot, from_state
    now = dt.datetime(2026, 11, 8, 12, 15, tzinfo=TZ)
    fixture = Path(__file__).parent / "fixtures/states/owner_2026-11-08.json"
    state = json.loads(fixture.read_text())["states"]["sensor.nordpool_kwh_se3_sek_2_10_025"]
    rows = [{"datetime": (now.replace(minute=0) + dt.timedelta(hours=h)).isoformat(),
             "temperature": 2 + 4 * math.sin(h / 4)} for h in range(26)]
    s = Snapshot(now=now, width=800, height=480, screen_name="x", lang="en",
                 forecasts={"hourly": rows}, prices=PriceSnapshot.of(from_state(state, now)))
    ok, png = timeline(s, measure, series=["price", "temperature"], night="none")
    assert ok
    assert_golden("chart_price_temperature", png)
