"""Text slots (mockup 02's headline): an HA template rendered in the event loop, or an
automatic weather headline built from the forecast - wrapped to the area by measured width."""

from __future__ import annotations

from . import fmt, i18n
from .layouts import Snapshot
from .style import SCALE, Theme
from .svg import Svg
from .text import Measurer
from .units import decimals, to_base
from .widgets import Rect, unit_of


def auto_headline(snap: Snapshot) -> str:
    days = [d for d in snap.forecasts.get("daily", []) if isinstance(d, dict)]
    if not days:
        return ""
    today = days[0]
    lang = snap.lang
    conditions = i18n.group(lang, "weather.prose.condition")
    parts = []
    if (cond := conditions.get(str(today.get("condition")))) is not None:
        parts.append(cond)
    rain = fmt.to_float(today.get("precipitation"))
    rain_unit = unit_of(snap, "precipitation")
    rain_mm = to_base(rain, "precipitation", rain_unit)
    parts.append(i18n.t(lang, "weather.prose.rain",
                        amount=fmt.number(rain, decimals(rain_unit, 0), lang), unit=rain_unit)
                 if rain_mm and rain_mm >= 1 else i18n.t(lang, "weather.prose.dry"))
    lo, hi = fmt.to_float(today.get("templow")), fmt.to_float(today.get("temperature"))
    if lo is not None and hi is not None:
        parts.append(i18n.t(lang, "weather.prose.degrees", lo=fmt.number(lo, 0, lang),
                            hi=fmt.number(hi, 0, lang)))
    head = i18n.t(lang, "weather.prose.join", a=parts[0], b=parts[1]) if len(parts) >= 2 \
        else "".join(parts[:1])
    text = ", ".join(p for p in [head, *parts[2:]] if p)
    return text[:1].upper() + text[1:]


def text_slot(svg: Svg, r: Rect, snap: Snapshot, measure: Measurer, theme: Theme,
              template: str | None = None, auto: str | None = None, size: str = "m",
              bold: bool = True, max_lines: int = 3, fit: bool = False) -> bool:
    if template is not None:
        content = snap.texts.get(template, "")
    elif auto == "headline":
        content = auto_headline(snap)
    else:
        content = ""
    content = " ".join(content.split())
    if not content:
        return False
    scale = list(SCALE)
    sizes = scale[scale.index(size)::-1] if fit and size in SCALE else [size]
    for candidate in sizes:
        style = theme.numeral(candidate) if candidate in ("l", "xl", "xxl", "hero") \
            else theme.text(candidate, bold)
        line_h = style.size * 1.15
        lines = measure.wrap(content, style, r.w, max(1, min(max_lines, int(r.h // line_h))))
        if " ".join(lines) == content:
            break
    for i, line in enumerate(lines):
        svg.text(r.x, r.y + style.size + i * line_h, line, style)
    return bool(lines)
