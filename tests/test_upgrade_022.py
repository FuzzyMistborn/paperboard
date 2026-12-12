"""Upgrade from 0.2.2 (Sprint 07, B-131): the stored config of a real 0.2.2 install loads.

The shape below is copied from a 0.2.2 hub as Home Assistant stored it (config entry 1.1,
2026-11-30): the same option keys, the same role keys and value types, and a screen subentry
with `profile: auto` and a user schedule layout. Entity ids and the token are made up.
"""

from http import HTTPStatus

import pytest
from homeassistant.config_entries import ConfigEntryState, ConfigSubentryData
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.paperboard.const import DOMAIN, SUBENTRY_SCREEN

ROLES_022 = {
    "battery_power": "sensor.battery_power", "battery_soc": "sensor.battery_soc",
    "calendars": ["calendar.family", "calendar.work", "calendar.holidays"],
    "feels_like": "sensor.feels_like", "grid_export_positive": True,
    "grid_power": "sensor.grid_power", "house_energy_today": "sensor.house_energy_today",
    "house_power": "sensor.house_power", "indoor_temp": "sensor.indoor_temp",
    "outdoor_humidity": "sensor.outdoor_humidity", "outdoor_temp": "sensor.outdoor_temp",
    "price": "sensor.price", "rain_today": "sensor.rain_today",
    "rooms": [f"sensor.room_{i}" for i in range(9)],
    "solar_forecast_today": "sensor.solar_today", "solar_power": "sensor.solar_power",
    "sun": "sun.sun", "weather": "weather.home",
}
OPTIONS_022 = {"base_url": "http://ha.example:8123", "refresh_rate": 900, "roles": ROLES_022}
SCREEN_022 = {"image_token": "img-token-upgrade-0123456789abcdef", "layout": "hall",
              "name": "Hall", "profile": "auto", "refresh_rate": 900}
SCHEDULE = """name: hall
default: tidslinjen
schedule:
  - {layout: tavlan, from: "06:30", to: "08:00", days: weekdays}
"""


@pytest.mark.parametrize("with_states", [True, False], ids=["states", "restart-order"])
async def test_022_entry_loads_and_serves(hass, hass_client_no_auth, tmp_path, with_states,
                                          socket_enabled) -> None:
    """`restart-order`: at HA start the bound entities may not exist yet."""
    layout_dir = hass.config.path(DOMAIN)
    await hass.async_add_executor_job(_write_layout, layout_dir)
    if with_states:
        for value in ROLES_022.values():
            for entity in [value] if isinstance(value, str) else []:
                hass.states.async_set(entity, "3.5", {"unit_of_measurement": "°C"})
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN, version=1, minor_version=1, title="Paperboard", options=OPTIONS_022,
        subentries_data=[ConfigSubentryData(data=SCREEN_022, subentry_type=SUBENTRY_SCREEN,
                                            title="Hall", unique_id=None,
                                            subentry_id="hall1")])
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.version == 1 and entry.minor_version == 1  # no migration needed or done

    screen = entry.runtime_data.screens["hall1"]
    assert screen.frame is not None, screen.last_error
    client = await hass_client_no_auth()
    resp = await client.get(f"/api/paperboard/image/hall1/{SCREEN_022['image_token']}/x.png")
    assert resp.status == HTTPStatus.OK
    assert (await resp.read())[:8] == b"\x89PNG\r\n\x1a\n"

    # The options the new version added (the history role) are absent, not required.
    assert "chart_sensor" not in entry.options["roles"]
    assert entry.runtime_data.history is None or not entry.runtime_data.history.points


def _write_layout(path: str) -> None:
    from pathlib import Path

    Path(path).mkdir(parents=True, exist_ok=True)
    (Path(path) / "hall.yaml").write_text(SCHEDULE, encoding="utf-8")
