"""Degradation fuzz (Sprint 07, B-130): one role at a time goes bad on the owner's real data.

The empty-house gate covers "nothing at all" and one all-garbage snapshot. Real homes fail one
sensor at a time while everything else works, which exercises the branches in between: a
layout must still render, and no widget may fail with an exception (a note), for every role
and every way an entity goes bad.
"""

import copy
import dataclasses

import pytest

import custom_components.paperboard.widget_registry  # noqa: F401
from custom_components.paperboard.compose import render_spec
from custom_components.paperboard.data import SolarSnapshot
from custom_components.paperboard.fonts import FONT_DIR, load_fonts
from custom_components.paperboard.layout_file import load_all
from custom_components.paperboard.pipeline import PanelProfile, render
from custom_components.paperboard.prices import PriceSnapshot
from custom_components.paperboard.style import Theme
from custom_components.paperboard.text import Measurer
from tests.test_layout_tidslinjen import ENERGY_ROLES, owner_snapshot

MEASURE = Measurer(load_fonts())
LAYOUTS = {n: s for n, s in load_all(None).layouts.items() if hasattr(s, "grid")}
_OWNER = owner_snapshot()
BASE = dataclasses.replace(_OWNER, roles={**_OWNER.roles, **ENERGY_ROLES})

MISSING = object()
BAD_STATES = {
    "missing": MISSING, "unavailable": "unavailable", "unknown": "unknown", "empty": "",
    "nan": "nan", "inf": "inf", "huge": "1e308", "negative": "-99999", "text": "abc",
}


def entities(value):
    if isinstance(value, str):
        return [value]
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


ROLE_ENTITIES = sorted({(role, e) for role, v in BASE.roles.items() for e in entities(v)
                        if e in BASE.states})


def broken(role_entity: str, how: object):
    states = copy.deepcopy(BASE.states)
    if how is MISSING:
        states.pop(role_entity, None)
    else:
        states[role_entity]["state"] = how
    return dataclasses.replace(BASE, states=states)


def check(snap, layout: str) -> None:
    notes: list[str] = []
    render_spec(LAYOUTS[layout], snap, MEASURE, Theme(), notes)
    assert notes == [], notes


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
@pytest.mark.parametrize("how", sorted(BAD_STATES))
def test_one_role_goes_bad(layout: str, how: str) -> None:
    failures = []
    for role, entity in ROLE_ENTITIES:
        try:
            check(broken(entity, BAD_STATES[how]), layout)
        except Exception as err:  # collect them all, one assertion
            failures.append(f"{role}={entity}: {err!r}"[:200])
    assert failures == []


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_attributes_go_bad(layout: str) -> None:
    """Attributes vanish or turn to the wrong type (an integration update, a restore)."""
    for value in ({}, {"unit_of_measurement": None, "friendly_name": None},
                  {"temperature": "x", "raw_today": "x", "forecast": 5, "detailedHourly": {}}):
        states = {e: {**s, "attributes": dict(value)} for e, s in BASE.states.items()}
        check(dataclasses.replace(BASE, states=states), layout)


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
@pytest.mark.parametrize("field,value", [
    ("forecasts", {}), ("forecasts", {"hourly": [], "daily": []}),
    ("prices", None), ("prices", PriceSnapshot(points=[], unit=None)),
    ("solar", None), ("solar", SolarSnapshot()), ("sun", None), ("events", {}),
    ("history", []), ("battery", None), ("texts", {}),
], ids=lambda v: v if isinstance(v, str) else type(v).__name__)
def test_a_provider_has_nothing(layout: str, field: str, value) -> None:
    check(dataclasses.replace(BASE, **{field: value}), layout)


def test_worst_case_still_rasterizes() -> None:
    """Every role missing at once, through the whole pipeline, at both depths."""
    snap = dataclasses.replace(BASE, states={}, forecasts={}, prices=None, solar=None,
                               sun=None, events={}, history=[])
    for spec in LAYOUTS.values():
        for depth in (1, 2):
            svg = render_spec(spec, snap, MEASURE, Theme(bit_depth=depth))
            assert render(svg, PanelProfile(bit_depth=depth), FONT_DIR).png


def test_the_fuzz_covers_the_owner_roles() -> None:
    assert len(ROLE_ENTITIES) >= 20 and len(LAYOUTS) >= 7
