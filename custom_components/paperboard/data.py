"""Service-backed data that is not in entity states: weather forecasts (and later prices).

Fetched in the event loop through HA services (never by importing integration internals),
cached, and copied into each render snapshot. Failures leave the cache empty or stale;
layouts render without the data. Never an exception toward a widget.
"""

from __future__ import annotations

import datetime as dt
import logging
from dataclasses import dataclass, field
from typing import Any

from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from .fmt import to_float
from .prices import PriceSeries, from_service, from_state

_LOGGER = logging.getLogger(__name__)
REFRESH = dt.timedelta(minutes=30)
FORECAST_TYPES = ("hourly", "daily")


class ForecastCache:
    """weather.get_forecasts for one weather entity, both types, cached."""

    def __init__(self, hass: HomeAssistant, weather_entity: str | None) -> None:
        self.hass, self.entity = hass, weather_entity
        self.forecasts: dict[str, list[dict[str, Any]]] = {}
        self.fetched: dt.datetime | None = None
        self._debouncer = Debouncer(hass, _LOGGER, cooldown=10, immediate=True,
                                    function=self.async_refresh)

    async def async_refresh(self) -> None:
        if not self.entity:
            return
        if self.hass.states.get(self.entity) is None:
            # Not loaded yet (HA start-up): asking now only logs "Referenced entities ...
            # are missing". The state listener refreshes once the entity appears.
            return
        for kind in FORECAST_TYPES:
            try:
                resp = await self.hass.services.async_call(
                    "weather", "get_forecasts", {"entity_id": self.entity, "type": kind},
                    blocking=True, return_response=True)
            except (HomeAssistantError, ValueError) as err:
                # Unsupported type, entity gone, service missing: no data of this kind.
                _LOGGER.debug("No %s forecast from %s: %s", kind, self.entity, err)
                self.forecasts.pop(kind, None)
                continue
            data = (resp or {}).get(self.entity, {})
            self.forecasts[kind] = list(data.get("forecast") or [])
        self.fetched = dt.datetime.now(dt.UTC)

    @callback
    def async_start(self) -> callback:
        if not self.entity:
            return lambda: None
        unsub_state = async_track_state_change_event(self.hass, [self.entity], self._changed)
        unsub_timer = async_track_time_interval(self.hass, self._tick, REFRESH)
        self.hass.async_create_background_task(self.async_refresh(), "paperboard forecasts")

        def _stop() -> None:
            unsub_state()
            unsub_timer()
        return _stop

    @callback
    def _changed(self, event: Event[EventStateChangedData]) -> None:
        """Append the new value from the event itself. Re-reading the recorder here returned
        the history without it: the recorder commits seconds later (Sprint 07 T-06)."""
        new = numeric_points([event.data["new_state"]] if event.data["new_state"] else [])
        if not new:
            return
        cutoff = (dt_util.utcnow() - HISTORY_WINDOW).isoformat()
        self.points = [p for p in self.points if p[0] >= cutoff and p[0] < new[0][0]] + new

    async def _tick(self, _now: dt.datetime) -> None:
        await self.async_refresh()


class PriceProvider:
    """The price role as a PriceSeries.

    Attribute-carrying sensors (HACS nordpool, ENTSO-e, ...) are parsed at snapshot time from
    the state. Core nordpool exposes no list on its entities, so its service is called for
    today and tomorrow and cached (refreshed every 30 min and on state changes).
    """

    def __init__(self, hass: HomeAssistant, entity_id: str | None) -> None:
        self.hass, self.entity = hass, entity_id
        self._service_series: PriceSeries | None = None
        self._core_entry: str | None = None
        if entity_id:
            entry = er.async_get(hass).async_get(entity_id)
            if entry is not None and entry.platform == "nordpool" and entry.config_entry_id:
                self._core_entry = entry.config_entry_id

    def _has_attr_prices(self) -> bool:
        """HACS nordpool shares core's platform name but carries its prices in attributes."""
        state = self.hass.states.get(self.entity) if self.entity else None
        return state is not None and "raw_today" in state.attributes

    def series(self) -> PriceSeries:
        if self._core_entry and not self._has_attr_prices():
            return self._service_series or PriceSeries()
        state = self.hass.states.get(self.entity) if self.entity else None
        if state is None:
            return PriceSeries()
        return from_state({"state": state.state, "attributes": dict(state.attributes)},
                          dt_util.now())

    async def async_refresh(self) -> None:
        if not self._core_entry or self._has_attr_prices():
            return
        today = dt_util.now().date()
        merged: dict[str, list[dict[str, Any]]] = {}
        currency = ""
        for day in (today, today + dt.timedelta(days=1)):
            try:
                resp = await self.hass.services.async_call(
                    "nordpool", "get_prices_for_date",
                    {"config_entry": self._core_entry, "date": day.isoformat(),
                     "resolution": 15}, blocking=True, return_response=True)
            except (HomeAssistantError, ValueError) as err:
                _LOGGER.debug("No Nord Pool prices for %s: %s", day, err)
                continue
            for area, rows in (resp or {}).items():
                merged.setdefault(area, []).extend(rows or [])
        entry = self.hass.config_entries.async_get_entry(self._core_entry)
        if entry is not None:
            currency = str(entry.data.get("currency", ""))
        area = next(iter(merged), None)
        self._service_series = from_service(merged, area, currency) if merged else None

    @callback
    def async_start(self) -> callback:
        if not self._core_entry:
            return lambda: None
        unsub = async_track_time_interval(self.hass, self._tick, REFRESH)
        self.hass.async_create_background_task(self.async_refresh(), "paperboard prices")
        return unsub

    async def _tick(self, _now: dt.datetime) -> None:
        await self.async_refresh()


@dataclass
class SolarSnapshot:
    """Plain-data expected solar for the render snapshot."""

    hours: list[tuple[str, float]] = field(default_factory=list)  # (iso start, Wh)
    today_kwh: float | None = None

    def wh_at(self) -> dict[dt.datetime, float]:
        return {dt.datetime.fromisoformat(s): wh for s, wh in self.hours}


class SolarProvider:
    """Expected solar from the energy platform of the bound sensor's own integration."""

    def __init__(self, hass: HomeAssistant, entity_id: str | None) -> None:
        self.hass, self.entity = hass, entity_id
        self._hours: list[tuple[str, float]] = []
        self._platform: str | None = None
        self._entry_id: str | None = None
        if entity_id and (reg := er.async_get(hass).async_get(entity_id)) is not None:
            self._platform, self._entry_id = reg.platform, reg.config_entry_id

    async def _get_forecast_fn(self) -> Any:
        if not self._platform:
            return None
        try:
            integration = await async_get_integration(self.hass, self._platform)
            module = await integration.async_get_platform("energy")
        except Exception:
            return None
        return getattr(module, "async_get_solar_forecast", None)

    async def async_refresh(self) -> None:
        fn = await self._get_forecast_fn()
        data = None
        if fn is not None and self._entry_id:
            try:
                data = await fn(self.hass, self._entry_id)
            except Exception as err:
                _LOGGER.debug("Solar forecast from %s failed: %s", self._platform, err)
        if data and isinstance(data.get("wh_hours"), dict):
            self._hours = sorted((str(k), float(v)) for k, v in data["wh_hours"].items()
                                 if to_float(v) is not None)
            return
        self._hours = self._from_attributes()

    def _from_attributes(self) -> list[tuple[str, float]]:
        """Solcast-style detailedHourly [{period_start, pv_estimate (kW)}] (unverified)."""
        state = self.hass.states.get(self.entity) if self.entity else None
        rows = state.attributes.get("detailedHourly") if state else None
        out = []
        for row in rows if isinstance(rows, list) else []:
            if isinstance(row, dict) and (kw := to_float(row.get("pv_estimate"))) is not None:
                out.append((str(row.get("period_start")), kw * 1000))
        return out

    def snapshot(self) -> SolarSnapshot:
        state = self.hass.states.get(self.entity) if self.entity else None
        total = to_float(state.state) if state else None
        if state is not None and str(state.attributes.get("unit_of_measurement")) == "Wh" \
                and total is not None:
            total /= 1000
        if total is None and self._hours:
            today = dt_util.now().date()
            total = sum(wh for s, wh in self._hours
                        if dt_util.as_local(dt.datetime.fromisoformat(s)).date() == today) / 1000
        return SolarSnapshot(hours=list(self._hours), today_kwh=total)

    @callback
    def async_start(self) -> callback:
        if not self.entity:
            return lambda: None
        unsub_timer = async_track_time_interval(self.hass, self._tick, REFRESH)
        unsub_state = async_track_state_change_event(self.hass, [self.entity], self._changed)
        self.hass.async_create_background_task(self.async_refresh(), "paperboard solar")

        def _stop() -> None:
            unsub_timer()
            unsub_state()
        return _stop

    @callback
    def _changed(self, _event: Event[EventStateChangedData]) -> None:
        self.hass.async_create_background_task(self.async_refresh(), "paperboard solar")

    async def _tick(self, _now: dt.datetime) -> None:
        await self.async_refresh()


class CalendarCache:
    """calendar.get_events for the bound calendars, next 7 days, plain dicts per calendar."""

    def __init__(self, hass: HomeAssistant, calendars: list[str] | None) -> None:
        self.hass = hass
        self.calendars = [c for c in (calendars or []) if isinstance(c, str)]
        self.events: dict[str, list[dict[str, Any]]] = {}

    async def async_refresh(self) -> None:
        if not self.calendars:
            return
        try:
            resp = await self.hass.services.async_call(
                "calendar", "get_events",
                {"entity_id": self.calendars, "duration": {"days": 7}},
                blocking=True, return_response=True)
        except (HomeAssistantError, ValueError) as err:
            _LOGGER.debug("No calendar events: %s", err)
            return
        out: dict[str, list[dict[str, Any]]] = {}
        for cal, data in (resp or {}).items():
            rows = []
            for ev in (data or {}).get("events", []) or []:
                start = str(ev.get("start", ""))
                all_day = len(start) == 10  # 'YYYY-MM-DD' = all-day event
                rows.append({"start": start, "end": str(ev.get("end", "")),
                             "summary": str(ev.get("summary", "")), "all_day": all_day,
                             "date": start[:10]})
            out[cal] = rows
        self.events = out

    @callback
    def async_start(self) -> callback:
        if not self.calendars:
            return lambda: None
        unsub = async_track_time_interval(self.hass, self._tick, dt.timedelta(minutes=15))
        self.hass.async_create_background_task(self.async_refresh(), "paperboard calendars")
        return unsub

    async def _tick(self, _now: dt.datetime) -> None:
        await self.async_refresh()


HISTORY_WINDOW = dt.timedelta(hours=48)
HISTORY_REFRESH = dt.timedelta(minutes=10)


class HistoryCache:
    """Past numeric states of the `chart_sensor` role, for `series: history` (B-124).

    Read through the recorder's own history API, in the recorder's executor (the database
    is never touched from the event loop). The one exception to "services only": core has
    no service that returns state history. Without the recorder the series is simply absent.
    """

    def __init__(self, hass: HomeAssistant, entity: str | None) -> None:
        self.hass, self.entity = hass, entity if isinstance(entity, str) else None
        self.points: list[tuple[str, float]] = []  # (ISO time, value), oldest first

    async def async_refresh(self) -> None:
        if not self.entity:
            return
        end = dt_util.utcnow()
        try:
            from homeassistant.components.recorder import get_instance, history
            instance = get_instance(self.hass)
            found = await instance.async_add_executor_job(
                history.state_changes_during_period, self.hass, end - HISTORY_WINDOW, end,
                self.entity, True, False, None, True)
        except (KeyError, ImportError, HomeAssistantError) as err:  # recorder not loaded
            _LOGGER.debug("No history for %s: %s", self.entity, err)
            return
        self.points = numeric_points(found.get(self.entity, []))

    @callback
    def async_start(self) -> callback:
        if not self.entity:
            return lambda: None
        unsub_state = async_track_state_change_event(self.hass, [self.entity], self._changed)
        unsub_timer = async_track_time_interval(self.hass, self._tick, HISTORY_REFRESH)
        self.hass.async_create_background_task(self.async_refresh(), "paperboard history")

        def _stop() -> None:
            unsub_state()
            unsub_timer()
        return _stop

    @callback
    def _changed(self, event: Event[EventStateChangedData]) -> None:
        """Append the new value from the event itself. Re-reading the recorder here returned
        the history without it: the recorder commits seconds later (Sprint 07 T-06)."""
        new = numeric_points([event.data["new_state"]] if event.data["new_state"] else [])
        if not new:
            return
        cutoff = (dt_util.utcnow() - HISTORY_WINDOW).isoformat()
        self.points = [p for p in self.points if p[0] >= cutoff and p[0] < new[0][0]] + new

    async def _tick(self, _now: dt.datetime) -> None:
        await self.async_refresh()


def numeric_points(states: list[Any]) -> list[tuple[str, float]]:
    """(ISO last_changed, value) for numeric states; unavailable/unknown/text skipped."""
    out = []
    for st in states:
        value = to_float(getattr(st, "state", None))
        when = getattr(st, "last_changed", None)
        if value is not None and when is not None:
            out.append((when.isoformat(), value))
    return out
