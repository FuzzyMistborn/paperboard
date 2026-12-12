"""YAML layout -> rendered SVG: grid areas, widget registry, collapse/reflow, shared axes.

Every widget call is isolated: an exception inside one widget is recorded as a render note and
treated as 'empty' (the area collapses), so one broken section can never blank the screen. The
renderer collects the notes (collect_notes) and shows them on the screen's render error sensor,
so a missing section is never silent. Widgets in the same area share it top-to-bottom in list order.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from typing import Any

from . import i18n
from .grid import Grid
from .layout_file import LayoutSpec
from .layouts import Layout, Snapshot
from .style import Theme
from .svg import Svg
from .text import Measurer
from .timeaxis import TimeAxis
from .widgets import Rect

_LOGGER = logging.getLogger(__name__)
WidgetFn = Callable[[Svg, Rect, Snapshot, Measurer, Theme, dict[str, Any]], bool]
REGISTRY: dict[str, WidgetFn] = {}
_COLLECTOR: ContextVar[list[str] | None] = ContextVar("paperboard_notes", default=None)


@contextmanager
def collect_notes() -> Iterator[list[str]]:
    """Gather the notes of every render_spec inside the block (widgets that failed)."""
    notes: list[str] = []
    token = _COLLECTOR.set(notes)
    try:
        yield notes
    finally:
        _COLLECTOR.reset(token)


def widget(name: str) -> Callable[[WidgetFn], WidgetFn]:
    def register(fn: WidgetFn) -> WidgetFn:
        REGISTRY[name] = fn
        return fn
    return register


def _inner(r: Rect, padding: list[int]) -> Rect:
    pv, ph = padding
    return Rect(r.x + ph, r.y + pv, max(0.0, r.w - 2 * ph), max(0.0, r.h - 2 * pv))


def _draw(fn: WidgetFn, rect: Rect, snap: Snapshot, measure: Measurer, theme: Theme,
          options: dict[str, Any], notes: list[str], name: str) -> str | None:
    """Draw into a scratch Svg; return its fragment, or None if empty/failed."""
    scratch = Svg(snap.width, snap.height)
    try:
        ok = fn(scratch, rect, snap, measure, theme, options)
    except Exception as err:  # one broken widget must not blank the screen
        _LOGGER.debug("Widget %s failed", name, exc_info=True)
        notes.append(f"{name}: {type(err).__name__}: {err}")
        return None
    return scratch.fragment() if ok else None


def render_spec(spec: LayoutSpec, snap: Snapshot, measure: Measurer, theme: Theme,
                notes: list[str] | None = None) -> str:
    if notes is None:
        notes = _COLLECTOR.get()
        notes = notes if notes is not None else []
    if spec.lang != "auto" and snap.lang != (pinned := i18n.resolve(spec.lang)):
        snap = replace(snap, lang=pinned)  # a layout may pin its language
    g = spec.grid
    # Layouts are designed on spec.canvas (800x480); bigger panels scale geometry and type.
    scale = min(snap.width / spec.canvas[0], snap.height / spec.canvas[1])
    if abs(scale - 1) > 0.01:
        theme = replace(theme, scale_factor=scale)

    def px(v: Any) -> Any:
        return v * scale if isinstance(v, int | float) else v

    margin = px(g.get("margin", 0))
    grid = Grid.build([px(c) for c in g["columns"]], [px(r) for r in g["rows"]], g["areas"],
                      snap.width - 2 * margin, snap.height - 2 * margin, px(g.get("gap", 0)))
    padding = [px(p) for p in g.get("padding", [8, 16])]
    frames: dict[str, str] = g.get("frames", {})
    paddings: dict[str, list[float]] = {a: [px(v) for v in p]
                                        for a, p in g.get("paddings", {}).items()}

    def outer(area: str) -> Rect:
        r = grid.rect(area)
        return Rect(r.x + margin, r.y + margin, r.w, r.h)
    by_area: dict[str, list[dict[str, Any]]] = {}
    for w in spec.widgets:
        by_area.setdefault(w["area"], []).append(w)

    # Pass 1: find empty areas (all widgets in it empty) and collapse them into neighbours.
    empty: list[str] = []
    for area in grid.names():
        widgets = by_area.get(area, [])
        rect = _inner(outer(area), paddings.get(area, padding))
        if not widgets or all(
            _draw(REGISTRY[w["type"]], rect, snap, measure, theme, w["options"], notes,
                  w["type"]) is None for w in widgets if w["type"] in REGISTRY):
            empty.append(area)
    absorbed: dict[str, list[dict[str, Any]]] = {}
    for area in empty:
        collapse = next((w.get("collapse") for w in by_area.get(area, []) if w.get("collapse")),
                        None)
        if (taker := grid.collapse(area, collapse)) is not None:
            absorbed.setdefault(taker, [])
        by_area.pop(area, None)

    # Pass 2: draw every remaining area into its (possibly grown) rectangle.
    svg = Svg(snap.width, snap.height)
    for area in grid.names():
        widgets = [w for w in by_area.get(area, []) if w["type"] in REGISTRY]
        if not widgets:
            continue
        frame = frames.get(area, "none")
        box = outer(area)
        if frame in ("box", "rounded"):
            svg.rect(box.x + 1, box.y + 1, box.w - 2, box.h - 2, "#fff", stroke="#000",
                     stroke_width=2, rx=12 if frame == "rounded" else 0)
        elif frame in ("inverted", "panel"):
            svg.rect(box.x, box.y, box.w, box.h, "#000", rx=12 if frame == "inverted" else 0)
        rect = _inner(box, paddings.get(area, padding))
        fixed = sum(px(w.get("height", 0)) for w in widgets)
        flexible = [w for w in widgets if not w.get("height")]
        share = (rect.h - fixed) / len(flexible) if flexible else 0
        y = rect.y
        for w in widgets:
            h = px(w.get("height")) or share
            sub = Rect(rect.x, y, rect.w, h) if len(widgets) > 1 else rect
            y += h
            frag = _draw(REGISTRY[w["type"]], sub, snap, measure, theme, w["options"], notes,
                         w["type"])
            if frag:
                if frame in ("inverted", "panel"):
                    frag = invert_colors(frag)
                svg.raw(frag)
                svg.adopt_patterns(frag)
    if g.get("rules", 2) and not g.get("gap", 0):
        for x1, y1, x2, y2 in grid.rules():
            svg.line(x1 + margin, y1 + margin, x2 + margin, y2 + margin,
                     max(1, round(g["rules"] * scale)))
    return str(svg)


def invert_colors(fragment: str) -> str:
    """Swap black and white in a drawn fragment (widgets in an inverted area)."""
    return (fragment.replace('"#000"', '"@INK@"').replace('"#fff"', '"#000"')
            .replace('"@INK@"', '"#fff"'))


def as_layout(spec: LayoutSpec, theme_for: Callable[[], Theme] | None = None) -> Layout:
    """Wrap a spec as a renderer Layout (entities come from the hub's roles)."""

    def build(snap: Snapshot, measure: Measurer) -> str:
        theme = theme_for() if theme_for else Theme()
        return render_spec(spec, snap, measure, theme)

    templates = tuple(w["options"]["template"] for w in spec.widgets
                      if w["type"] == "text" and isinstance(w["options"].get("template"), str))
    return Layout(build=build, clock_resolution=spec.clock_resolution, templates=templates)


def axis_for(snap: Snapshot, r: Rect, hours: int, gutter: float = 42, past: int = 0) -> TimeAxis:
    """`hours` in total; with `past` > 0 the axis starts that many hours before now."""
    axis = TimeAxis.from_now(snap.now, hours, r.x + gutter, r.x + r.w)
    if past > 0:
        axis = TimeAxis(axis.start - dt.timedelta(hours=min(past, hours - 1)), hours,
                        axis.x0, axis.x1)
    return axis


_ = dt  # re-exported for widget modules


def scheduled_layout(schedule: Any, resolve: Callable[[str], Layout]) -> Layout:
    """A Layout that delegates to the schedule's active layout at each render."""
    targets = {e.layout for e in schedule.entries} | {schedule.default}
    layouts = {name: resolve(name) for name in targets}

    def build(snap: Snapshot, measure: Measurer) -> str:
        return layouts[schedule.layout_at(snap.now, snap.states)].build(snap, measure)

    entities = tuple(dict.fromkeys(e for lay in layouts.values() for e in lay.entities))
    templates = tuple(dict.fromkeys(t for lay in layouts.values() for t in lay.templates))
    return Layout(build=build, entities=(*entities, *schedule.conditions),
                  clock_resolution=min(lay.clock_resolution for lay in layouts.values()),
                  templates=templates, schedule=schedule)
