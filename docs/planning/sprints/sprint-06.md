# Sprint 06 — Charts without solar or an hourly price
**Status:** done (closed 2026-11-30)
**Current ticket:** —
**Last completed:** T-08
**Budget:** 21h estimated. Below the band on purpose: it is the whole of B-119, the owner's P1.

## Goal
A home without solar, a battery or an hourly electricity price still gets a useful timeline
chart: temperature, precipitation or any numeric sensor's history, on the same shared time axis.

## Demo
- Goldens: temperature + precipitation stacked, a sensor's past 12 h plus the next 12 h,
  and a no-rain day.
- The empty-house fixture with only a weather entity renders a temperature/rain chart where
  it rendered nothing before; the owner goldens (price + solar) are byte-identical.

## Tickets
| ID | Title | Est h | Deps | From | Status | Notes |
|---|---|---|---|---|---|---|
| T-01 | Design note: chart series sources | 2 | — | B-120 | done | `fc6e44b` |
| T-02 | Series-source registry | 4 | T-01 | B-121 | done | `62a98b2`, goldens unchanged |
| T-03 | Temperature forecast series | 3 | T-02 | B-122 | done | `3deb732` |
| T-04 | Precipitation forecast series | 3 | T-02 | B-123 | done | `3deb732`, dry day in words |
| T-05 | Sensor history series + past hours on the axis | 4 | T-02 | B-124 | done | `5e6cea1`, recorder read in its executor |
| T-06 | Mixed units in one stack | 1 | T-03, T-04 | B-125 | done | `5e6cea1` + price/temperature golden |
| T-07 | Fallback series and the chart-sensor role | 3 | T-03, T-04, T-05 | B-126 | done | fallback `3deb732`, role `5e6cea1` |
| T-08 | Docs and changelog | 1 | all | B-127 | done | README, layout schema, CHANGELOG Unreleased |

## Scope changes

## Retro
**Shipped (8/8):** timeline series come from a registry. New series: `temperature`,
`precipitation` (a dry stretch says so in words) and `history` (any numeric sensor, through
the new `chart_sensor` role, read from the recorder off the event loop, with a `past_hours`
axis). A timeline with no price or solar falls back to the weather. 337 tests pass; every
earlier golden is byte-identical; 5 new goldens checked by eye.
**Changed in grooming:** "two units on one axis" needed no dual scales: the stack already
gives each unit its own band (3 h → 1 h).
**For the owner:** release (version bump, tag, HACS) is yours. To try it on the hall panel,
bind **Chart sensor (history)** and add `history` to a layout's `series`.
