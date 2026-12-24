"""Unit systems: convert the weather data in a snapshot once, so every widget agrees.

``metric`` shows °C, m/s, mm and hPa. ``imperial`` shows °F, mph, in and inHg. ``auto`` picks
whichever Home Assistant's own unit system is. Conversion happens per value from the unit
the entity reports (its ``*_unit`` attribute), so any mix of source units works.
"""

from __future__ import annotations

from typing import Any

METRIC = "metric"
IMPERIAL = "imperial"
AUTO = "auto"
SYSTEMS = (AUTO, METRIC, IMPERIAL)

# What each system displays, per quantity.
TARGET = {
    METRIC: {"temperature": "°C", "wind": "m/s", "precipitation": "mm", "pressure": "hPa"},
    IMPERIAL: {"temperature": "°F", "wind": "mph", "precipitation": "in", "pressure": "inHg"},
}

# Factors to a base unit: m/s, mm, hPa. Temperature is handled separately (offset).
_WIND = {"m/s": 1.0, "km/h": 1 / 3.6, "mph": 0.44704, "kn": 0.514444, "ft/s": 0.3048}
_LENGTH = {"mm": 1.0, "cm": 10.0, "in": 25.4}
_PRESSURE = {"hPa": 1.0, "mbar": 1.0, "kPa": 10.0, "Pa": 0.01, "inHg": 33.8639, "mmHg": 1.33322}

_FACTORS = {"wind": _WIND, "precipitation": _LENGTH, "pressure": _PRESSURE}

# Weather attribute -> (quantity, attribute that holds its unit)
WEATHER_ATTRS: dict[str, tuple[str, str]] = {
    "temperature": ("temperature", "temperature_unit"),
    "templow": ("temperature", "temperature_unit"),
    "apparent_temperature": ("temperature", "temperature_unit"),
    "dew_point": ("temperature", "temperature_unit"),
    "wind_speed": ("wind", "wind_speed_unit"),
    "wind_gust_speed": ("wind", "wind_speed_unit"),
    "precipitation": ("precipitation", "precipitation_unit"),
    "pressure": ("pressure", "pressure_unit"),
}
UNIT_ATTRS = {"temperature": "temperature_unit", "wind": "wind_speed_unit",
              "precipitation": "precipitation_unit", "pressure": "pressure_unit"}
# HA defaults when an entity omits the unit attribute (its metric defaults).
_ASSUMED = {"temperature": "°C", "wind": "km/h", "precipitation": "mm", "pressure": "hPa"}


def resolve(setting: str | None, ha_is_metric: bool) -> str:
    """'auto' follows Home Assistant's unit system."""
    if setting in (METRIC, IMPERIAL):
        return str(setting)
    return METRIC if ha_is_metric else IMPERIAL


def _num(value: Any) -> float | None:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if num == num else None  # NaN


def convert(value: Any, quantity: str, source: str | None, system: str) -> tuple[Any, str]:
    """(converted value, target unit label). An unknown source unit is passed through
    unchanged, labelled as it came, rather than guessed at."""
    target = TARGET[system][quantity]
    src = source or _ASSUMED[quantity]
    num = _num(value)
    if num is None or src == target:
        return value, src
    if quantity == "temperature":
        if src == "°C" and target == "°F":
            return num * 9 / 5 + 32, target
        if src == "°F" and target == "°C":
            return (num - 32) * 5 / 9, target
        return value, src
    factors = _FACTORS[quantity]
    if src not in factors or target not in factors:
        return value, src
    return num * factors[src] / factors[target], target


def to_base(value: Any, quantity: str, source: str | None) -> float | None:
    """Value in m/s, mm or hPa, for thresholds. None when unusable or the unit is unknown."""
    num = _num(value)
    factors = _FACTORS.get(quantity)
    src = source or _ASSUMED[quantity]
    if num is None or factors is None or src not in factors:
        return None
    return num * factors[src]


def convert_weather(attrs: dict[str, Any], system: str) -> dict[str, Any]:
    """A copy of a weather entity's attributes (or a forecast row) in ``system``.

    Rows of a forecast carry no unit attributes; they use the entity's. Pass the entity's
    attributes as ``units`` through ``convert_forecast`` for those.
    """
    out = dict(attrs)
    for key, (quantity, unit_key) in WEATHER_ATTRS.items():
        if key in out and out[key] is not None:
            out[key], _ = convert(out[key], quantity, attrs.get(unit_key), system)
    for quantity, unit_key in UNIT_ATTRS.items():
        # The unit attribute itself counts: forecast-only values (rain) have no attribute
        # on the entity, but their rows are converted with the entity's unit.
        if unit_key in attrs or any(k in attrs for k, (q, _u) in WEATHER_ATTRS.items()
                                    if q == quantity):
            out[unit_key] = TARGET[system][quantity]
    return out


def convert_forecast(rows: list[dict[str, Any]], units: dict[str, Any], system: str
                     ) -> list[dict[str, Any]]:
    """Forecast rows use the weather entity's units (``units`` = its attributes)."""
    out: list[Any] = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            out.append(row)
            continue
        new = dict(row)
        for key, (quantity, unit_key) in WEATHER_ATTRS.items():
            if key in new and new[key] is not None:
                new[key], _ = convert(new[key], quantity, units.get(unit_key), system)
        out.append(new)
    return out


def convert_sensor(state: dict[str, Any], quantity: str, system: str) -> dict[str, Any]:
    """A snapshot state dict for a sensor, value and unit attribute converted."""
    attrs = dict(state.get("attributes", {}))
    value, unit = convert(state.get("state"), quantity, attrs.get("unit_of_measurement"),
                          system)
    if value is state.get("state"):
        return state
    attrs["unit_of_measurement"] = unit
    return {**state, "state": f"{value:.2f}" if isinstance(value, float) else str(value),
            "attributes": attrs}


_TEMP_ROLES = ("outdoor_temp", "indoor_temp", "feels_like")


def localize(states: dict[str, dict[str, Any]], forecasts: dict[str, list[dict[str, Any]]],
             roles: dict[str, Any], system: str
             ) -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """The snapshot's weather states, forecasts and role sensors in ``system``.

    Garbage in is passed through untouched: a unit problem must never stop a render."""
    try:
        return _localize(states, forecasts, roles, system)
    except (AttributeError, KeyError, TypeError, ValueError):
        return states, forecasts


def _localize(states: dict[str, dict[str, Any]], forecasts: dict[str, list[dict[str, Any]]],
              roles: dict[str, Any], system: str
              ) -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    if system not in TARGET or not isinstance(states, dict) or not isinstance(roles, dict):
        return states, forecasts
    states = dict(states)
    weather_id = roles.get("weather")
    if not isinstance(weather_id, str) or weather_id not in states:
        weather_id = next((k for k in states if k.startswith("weather.")), None)
    if weather_id is not None:
        original = states[weather_id].get("attributes", {})
        states[weather_id] = {**states[weather_id],
                              "attributes": convert_weather(original, system)}
        if isinstance(forecasts, dict):
            forecasts = {k: convert_forecast(v, original, system) for k, v in forecasts.items()}
    for role, quantity in (*((r, "temperature") for r in _TEMP_ROLES),
                           ("rain_today", "precipitation")):
        entity_id = roles.get(role)
        if isinstance(entity_id, str) and entity_id in states:
            states[entity_id] = convert_sensor(states[entity_id], quantity, system)
    for entity_id in roles.get("rooms") or []:
        if entity_id in states:
            states[entity_id] = convert_sensor(states[entity_id], "temperature", system)
    return states, forecasts


def decimals(unit: str, metric_places: int) -> int:
    """Inches need one more decimal than millimetres to say the same thing."""
    return metric_places + 1 if unit == "in" else metric_places
