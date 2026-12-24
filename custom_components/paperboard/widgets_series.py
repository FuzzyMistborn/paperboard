"""Time-series widgets that share one TimeAxis: price bars, expected solar, night shading.

Owner rules (vault, 2026-11-08): series that share time share one x-axis, stacked; prices as
hourly bars, the cheapest window filled and the rest outlined (from mockup 04), a bracket over
the cheapest window; figures never on lines.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise

from . import fmt, i18n
from .layouts import Snapshot
from .prices import PriceSeries
from .style import Theme
from .svg import Svg
from .text import Measurer
from .timeaxis import TimeAxis
from .widgets import Rect, unit_of


def _label(svg: Svg, r: Rect, title: str, unit: str, theme: Theme) -> None:
    """Series label in the left gutter: bold title, unit below."""
    svg.text(r.x, r.y + theme.px(12), title, theme.text("xs", bold=True))
    if unit:
        svg.text(r.x, r.y + theme.px(25), unit, theme.text("xs"))


def price_chart(svg: Svg, r: Rect, snap: Snapshot, measure: Measurer, theme: Theme,
                axis: TimeAxis, cheapest_hours: int = 2, label: str | None = None) -> bool:
    series: PriceSeries = snap.prices.series() if snap.prices else PriceSeries()
    hourly = [p for p in series.hourly() if axis.contains(p.start)]
    if not hourly:
        return False
    currency = series.unit.split("/")[0] if series.unit else ""
    unit = {"SEK": "kr", "NOK": "kr", "DKK": "kr", "EUR": "€"}.get(currency, currency.lower())
    _label(svg, r, label or i18n.t(snap.lang, "chart.price"), unit, theme)
    px = theme.px
    top, bottom = r.y + px(16), r.y + r.h
    vmin, vmax = min(p.value for p in hourly), max(p.value for p in hourly)
    # Baseline below the minimum (not at zero) so the day's variation is readable; bars
    # still never touch the floor, so the cheapest hours keep a visible height.
    lo = max(0.0, vmin - (vmax - vmin) * 0.6) if vmin >= 0 else vmin * 1.1
    hi = vmax + (vmax - lo) * 0.08 or 1
    scale = (bottom - top) / (hi - lo)

    def y(v: float) -> float:
        return bottom - (v - lo) * scale

    best = (series.cheapest_window(cheapest_hours, axis.start, axis.end)
            if cheapest_hours else None)
    cheap = set()
    if best:
        cheap = {best[0] + dt.timedelta(hours=i) for i in range(cheapest_hours)}
    for p in hourly:
        x0, x1 = axis.x(p.start), axis.x(p.end)
        if p.start in cheap:
            svg.rect(x0 + 1, y(p.value), x1 - x0 - 2, bottom - y(p.value), theme.ink)
        else:
            svg.rect(x0 + 2, y(p.value) + 1, x1 - x0 - 4, bottom - y(p.value) - 1, theme.paper,
                     stroke=theme.ink, stroke_width=1.5)
    if best:
        bx0, bx1 = axis.x(best[0]), axis.x(best[0] + dt.timedelta(hours=cheapest_hours))
        by = min(y(p.value) for p in hourly if p.start in cheap) - px(8)
        svg.path(f"M{bx0 + 1:.1f},{by + px(5):.1f}V{by:.1f}H{bx1 - 1:.1f}V{by + px(5):.1f}",
                 width=2)
        text = f"{best[0]:%H}–{(best[0] + dt.timedelta(hours=cheapest_hours)):%H} " \
               f"{fmt.number(best[1], 2, snap.lang)}"
        tw = measure.width(text, theme.text("xs", bold=True))
        svg.rect((bx0 + bx1) / 2 - tw / 2 - px(2), by - px(15), tw + px(4), px(13), theme.paper)
        svg.text((bx0 + bx1) / 2, by - px(4), text, theme.text("xs", bold=True), "middle")
    last_end = max(p.end for p in hourly)
    line1 = i18n.t(snap.lang, "chart.tomorrow_prices")
    line2 = i18n.t(snap.lang, "chart.tomorrow_due")  # unformatted: {at} is filled below
    w = max(measure.width(line1, theme.text("xs")),
            measure.width(line2.format(at=series.tomorrow_expected_at or ""), theme.text("xs")))
    free = axis.x1 - axis.x(last_end)
    if last_end < axis.end and series.tomorrow_expected_at and free >= w + px(10):
        nx = axis.x1 - px(2)
        svg.rect(nx - w - px(4), top - px(2), w + px(6), px(30), theme.paper)
        svg.text(nx, top + px(10), line1, theme.text("xs"), "end")
        svg.text(nx, top + px(24), line2.format(at=series.tomorrow_expected_at), theme.text("xs"),
                 "end")
    svg.line(axis.x0, bottom, axis.x1, bottom, 2)
    return True


def axis_labels(svg: Svg, axis: TimeAxis, y: float, theme: Theme, lang: str,
                every: int = 3, now: dt.datetime | None = None) -> None:
    """Hour ticks under the stack; the tick at now (default: the first) reads 'nu'/'now'."""
    at = now.replace(minute=0, second=0, microsecond=0) if now else axis.start
    for x, t in axis.ticks(every):
        svg.line(x, y, x, y + theme.px(5), 2)
        first = t == at
        svg.text(x, y + theme.px(18), i18n.t(lang, "chart.now") if first else f"{t:%H}",
                 theme.text("xs", bold=first), "middle")


def now_marker(svg: Svg, axis: TimeAxis, y0: float, y1: float,
               now: dt.datetime | None = None) -> None:
    x = axis.x(now) if now else axis.x0 + 1  # the real time: history ends exactly here
    svg.line(x, y0, x, y1, 2, dash="3 3")





def solar_chart(svg: Svg, r: Rect, snap: Snapshot, measure: Measurer, theme: Theme,
                axis: TimeAxis, label: str | None = None) -> bool:
    """Expected production per forecast interval as hatched bars."""
    hours = snap.solar.wh_at() if snap.solar else {}
    shown = {t: wh for t, wh in hours.items() if axis.contains(t) and wh > 0}
    if not shown:
        return False
    _label(svg, r, label or i18n.t(snap.lang, "chart.solar"), "kWh", theme)
    p = theme.px
    top, bottom = r.y + p(18), r.y + r.h
    peak = max(max(shown.values()), 200.0)  # flat days do not blow up to full height
    # Solcast supplies Wh per half hour. Use the full series, including zeros and
    # off-screen points, so a gap in production doesn't widen the bars.
    interval = dt.timedelta(hours=1)
    for start, end in pairwise(sorted(hours)):
        interval = min(interval, end - start)
    for t, wh in shown.items():
        x0, x1 = axis.x(t), axis.clamp(axis.x(t + interval))
        h = (bottom - top) * wh / peak
        svg.rect(x0 + 1, bottom - h, x1 - x0 - 2, h, theme.estimate, stroke=theme.ink,
                 stroke_width=1)
    total = snap.solar.today_kwh if snap.solar else None
    if total is not None:
        caption = i18n.t(snap.lang, "chart.solar_caption",
                         total=fmt.with_unit(total, "kWh", 1, snap.lang))
        today = snap.now.date()
        left_wh = sum(wh for t, wh in hours.items() if t >= snap.now and t.astimezone(
            snap.now.tzinfo).date() == today)
        if hours:
            caption += i18n.t(snap.lang, "chart.solar_left",
                              left=fmt.number(left_wh / 1000, 1, snap.lang))
        style = theme.text("xs", bold=True)
        w = measure.width(caption, style)
        svg.rect(axis.x1 - w - p(6), r.y, w + p(6), p(15), theme.paper)
        svg.text(axis.x1 - p(2), r.y + p(11), caption, style, "end")
    svg.line(axis.x0, bottom, axis.x1, bottom, 1)
    return True


def nights(snap: Snapshot) -> list[tuple[dt.datetime, dt.datetime]]:
    """Night intervals near now from the sun entity's next_setting/next_rising (UTC ISO)."""
    sun = snap.role_state("sun") or snap.states.get("sun.sun")
    attrs = (sun or {}).get("attributes", {})
    try:
        setting = dt.datetime.fromisoformat(str(attrs["next_setting"]))
        rising = dt.datetime.fromisoformat(str(attrs["next_rising"]))
    except (KeyError, ValueError):
        return []
    day = dt.timedelta(days=1)
    if setting < rising:  # daytime now
        return [(setting, rising), (setting + day, rising + day)]
    return [(snap.now - day, rising), (setting, rising + day)]  # night now


def night_shading(svg: Svg, snap: Snapshot, theme: Theme, axis: TimeAxis, top: float,
                  bottom: float, lang: str) -> None:
    """Dotted tint behind the stack where the sun is down, with set/rise times."""
    style = theme.text("xs")
    p = theme.px
    tz = snap.now.tzinfo
    for x0, x1 in axis.spans(nights(snap)):
        svg.rect(x0, top, x1 - x0, bottom - top, theme.tint)
    for a, b in nights(snap):
        if axis.contains(a):
            text = f"{i18n.t(lang, 'chart.sunset')} {a.astimezone(tz):%H:%M}"
            if axis.x(a) + p(76) <= axis.x1:
                svg.rect(axis.x(a) + p(1), top + p(1), p(74), p(14), theme.paper)
                svg.text(axis.x(a) + p(4), top + p(12), text, style)
            else:  # too close to the right edge: label on the day side, as for sunrise
                svg.rect(axis.x(a) - p(76), top + p(1), p(74), p(14), theme.paper)
                svg.text(axis.x(a) - p(3), top + p(12), text, style, "end")
        if axis.contains(b):
            text = f"{i18n.t(lang, 'chart.sunrise')} {b.astimezone(tz):%H:%M}"
            svg.rect(axis.x(b) - p(72), top + p(1), p(70), p(14), theme.paper)
            svg.text(axis.x(b) - p(3), top + p(12), text, style, "end")


# ---------------------------------------------------------------- series sources (B-121)

Draw = Callable[[Svg, Rect, Snapshot, Measurer, Theme, TimeAxis, dict], bool]


@dataclass(frozen=True)
class SeriesSource:
    """One kind of data the timeline can stack: its share of the height, and how to draw it."""

    weight: float
    available: Callable[[Snapshot], bool]
    draw: Draw


SOURCES: dict[str, SeriesSource] = {}


def series_source(name: str, weight: float, available: Callable[[Snapshot], bool]
                  ) -> Callable[[Draw], Draw]:
    def register(fn: Draw) -> Draw:
        SOURCES[name] = SeriesSource(weight, available, fn)
        return fn
    return register


@series_source("price", 0.58, lambda s: bool(s.prices and s.prices.points))
def _price(svg: Svg, r: Rect, snap: Snapshot, m: Measurer, t: Theme, axis: TimeAxis,
           o: dict) -> bool:
    return price_chart(svg, r, snap, m, t, axis, int(o.get("cheapest_hours", 2)))


@series_source("solar_forecast", 0.42, lambda s: bool(s.solar and s.solar.hours))
def _solar(svg: Svg, r: Rect, snap: Snapshot, m: Measurer, t: Theme, axis: TimeAxis,
           o: dict) -> bool:
    return solar_chart(svg, r, snap, m, t, axis)


def hourly_forecast(snap: Snapshot, key: str) -> list[tuple[dt.datetime, float]]:
    """(start, value) from the weather role's hourly forecast, sorted; unusable rows skipped."""
    out = []
    for row in snap.forecasts.get("hourly") or []:
        try:
            when = dt.datetime.fromisoformat(str(row["datetime"]))
            value = float(row[key])
        except (KeyError, TypeError, ValueError):
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=snap.now.tzinfo)
        out.append((when, value))
    return sorted(out)


def _caption(svg: Svg, r: Rect, axis: TimeAxis, measure: Measurer, theme: Theme,
             text: str) -> None:
    """Bold caption top-right of a band, on paper so it never sits on a line or bar."""
    style = theme.text("xs", bold=True)
    w = measure.width(text, style)
    svg.rect(axis.x1 - w - theme.px(6), r.y, w + theme.px(6), theme.px(15), theme.paper)
    svg.text(axis.x1 - theme.px(2), r.y + theme.px(11), text, style, "end")


def line_series(svg: Svg, r: Rect, axis: TimeAxis, theme: Theme,
                points: list[tuple[dt.datetime, float]], top_pad: float) -> tuple[float, float]:
    """A 2 px line through hour centres (or the given times), scaled to the band; (min, max)."""
    vmin, vmax = min(v for _, v in points), max(v for _, v in points)
    span = max(vmax - vmin, 2.0)  # a flat day stays a flat line in the middle, not a zigzag
    mid = (vmin + vmax) / 2
    lo, hi = mid - span * 0.6, mid + span * 0.6
    top, bottom = r.y + top_pad, r.y + r.h - theme.px(2)

    def y(v: float) -> float:
        return bottom - (v - lo) / (hi - lo) * (bottom - top)

    d = "".join(f"{'M' if i == 0 else 'L'}{axis.clamp(axis.x(t)):.1f},{y(v):.1f}"
                for i, (t, v) in enumerate(points))
    svg.path(d, width=2.5)
    if lo < 0 < hi:  # the freezing line matters in a Nordic winter
        svg.line(axis.x0, y(0), axis.x1, y(0), 1, dash="2 4")
    return vmin, vmax


@series_source("temperature", 0.5, lambda s: bool(hourly_forecast(s, "temperature")))
def temperature_chart(svg: Svg, r: Rect, snap: Snapshot, measure: Measurer, theme: Theme,
                      axis: TimeAxis, o: dict | None = None) -> bool:
    """Forecast temperature per hour as a line, from now; min and max in the caption."""
    now = snap.now.replace(minute=0, second=0, microsecond=0)
    pts = [(t + dt.timedelta(minutes=30), v) for t, v in hourly_forecast(snap, "temperature")
           if axis.contains(t) and t >= now]
    if not pts:
        return False
    _label(svg, r, i18n.t(snap.lang, "chart.temperature"), "°", theme)
    vmin, vmax = line_series(svg, r, axis, theme, pts, theme.px(18))
    _caption(svg, r, axis, measure, theme, i18n.t(
        snap.lang, "chart.temperature_caption", low=fmt.with_unit(vmin, "°", 0, snap.lang),
        high=fmt.with_unit(vmax, "°", 0, snap.lang)))
    svg.line(axis.x0, r.y + r.h, axis.x1, r.y + r.h, 1)
    return True


@series_source("precipitation", 0.35, lambda s: bool(hourly_forecast(s, "precipitation")))
def precipitation_chart(svg: Svg, r: Rect, snap: Snapshot, measure: Measurer, theme: Theme,
                        axis: TimeAxis, o: dict | None = None) -> bool:
    """Forecast precipitation per hour as filled bars; a dry stretch says so in words."""
    now = snap.now.replace(minute=0, second=0, microsecond=0)
    hours = [(t, v) for t, v in hourly_forecast(snap, "precipitation")
             if axis.contains(t) and t >= now]
    if not hours:
        return False
    rain_unit = unit_of(snap, "precipitation")
    _label(svg, r, i18n.t(snap.lang, "chart.precipitation"), rain_unit, theme)
    p = theme.px
    top, bottom = r.y + p(18), r.y + r.h
    total = sum(v for _, v in hours)
    if total <= 0:
        mid = (axis.x0 + axis.x1) / 2
        svg.text(mid, (top + bottom) / 2 + p(4), i18n.t(snap.lang, "chart.no_rain"),
                 theme.text("xs"), "middle")
    else:
        # drizzle stays low, not full height (2 mm, or its equivalent in inches)
        peak = max(max(v for _, v in hours), 2.0 / (25.4 if rain_unit == "in" else 1.0))
        for t, v in hours:
            if v <= 0:
                continue
            x0, x1 = axis.x(t), axis.x(t + dt.timedelta(hours=1))
            h = max((bottom - top) * min(v, peak) / peak, p(2))
            svg.rect(x0 + 2, bottom - h, x1 - x0 - 4, h, theme.ink)
        _caption(svg, r, axis, measure, theme, i18n.t(
            snap.lang, "chart.precipitation_caption",
            total=fmt.with_unit(total, rain_unit, 2 if rain_unit == "in" else 1,
                                snap.lang)))
    svg.line(axis.x0, bottom, axis.x1, bottom, 1)
    return True


def history_points(snap: Snapshot) -> list[tuple[dt.datetime, float]]:
    out = []
    for when, value in snap.history:
        try:
            out.append((dt.datetime.fromisoformat(when), float(value)))
        except (TypeError, ValueError):
            continue
    return sorted(out)


@series_source("history", 0.5, lambda s: len(history_points(s)) >= 1)
def history_chart(svg: Svg, r: Rect, snap: Snapshot, measure: Measurer, theme: Theme,
                  axis: TimeAxis, o: dict | None = None) -> bool:
    """The chart_sensor's recorded values up to now, as a line; its name and value as caption."""
    pts = history_points(snap)
    inside = [(t, v) for t, v in pts if axis.start <= t <= snap.now]
    before = [v for t, v in pts if t < axis.start]
    if before:  # the value held when the axis starts
        inside.insert(0, (axis.start, before[-1]))
    if not inside:
        return False
    inside.append((snap.now, inside[-1][1]))  # it still holds now
    if inside[-1][0] <= axis.start:
        return False
    st = snap.role_state("chart_sensor") or {}
    attrs = st.get("attributes", {})
    unit = str(attrs.get("unit_of_measurement") or "")
    name = str(attrs.get("friendly_name") or snap.roles.get("chart_sensor") or "")
    style = theme.text("xs", bold=True)
    title = measure.truncate(name.upper(), style, axis.x0 - r.x - theme.px(2))
    _label(svg, r, title, unit, theme)
    line_series(svg, r, axis, theme, inside, theme.px(18))
    _caption(svg, r, axis, measure, theme,
             f"{name} {fmt.with_unit(inside[-1][1], unit, 1, snap.lang)}".strip())
    svg.line(axis.x0, r.y + r.h, axis.x1, r.y + r.h, 1)
    return True
