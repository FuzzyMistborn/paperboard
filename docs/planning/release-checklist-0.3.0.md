# Release checklist: the next version after 0.2.2

Written 2026-11-30 at the end of Sprint 07 (pre-release testing). Releasing is the owner's
step; this page says what was proven, what was not, and what to check when tagging.

## What changed since 0.2.2

New chart series (temperature, precipitation, any sensor's history through the new
**Chart sensor (history)** role), a weather fallback for timelines with no price or solar,
`past_hours`, a quieter start (no missing-weather warning), and pixel fonts that scale on
big panels. Details: `CHANGELOG.md` under Unreleased. A minor version (0.3.0) fits: new
features, no breaking change.

## What was tested, with results

| Test | Result |
|---|---|
| Whole suite on the HA version in production (2026.11.3) and on the pinned 2026.11.0 | 337/337 on both before this sprint; 493 now |
| Every bundled layout plus the owner's schedule, rendered from the owner's live states: 7 layouts × 58 panel models × EN/SV | 812 frames, 0 exceptions, 0 widgets left out; p50 141 ms, max 608 ms (budget 2000 ms); largest PNG 9 % of its byte limit |
| One role at a time goes bad (missing, unavailable, unknown, empty, nan, inf, huge, negative, text), bad attributes, empty providers | 149 tests, 0 exceptions, 0 widgets left out |
| A 0.2.2 config entry (shape copied from a real install) loads in the new code | Loads with no migration and serves a PNG, also when the entities do not exist yet at start |
| 30-min soak on a real HA 2026.11.3 with the new code, a fake TRMNL polling every 10 s, 5 parallel image fetches every 30 s, sensors changing every 5 s | 180/180 polls status 0, 174 images, 300/300 fetches 200 (max 5 ms), 337 frames, 0 render errors, 0 warnings, no blocking-call reports |
| Coverage | 96 % of lines and branches |

## Defects found and fixed in this sprint

1. **Pixel fonts did not scale on big panels.** On a TRMNL X or a Kindle, every small label
   stayed at 21 px, 45 % of its intended size. Fixed; one golden (TRMNL X) changed.
2. **The history series missed its newest point** for up to 10 min after a change. Never
   released.

## Known and not fixed

- Panels smaller than 800×480 (e.g. Playdate 400×240): labels truncate and some rows
  overlap, because pixel fonts cannot go below 12 px. Backlog B-136, P3.

## Not tested

- A real TRMNL device on the new code (the owner's hall panel still runs 0.2.2).
- The history series against a recorder with months of data (tested with 48 h windows).
- HACS's own install path (download, restart) for this version.

## When tagging

1. Bump `manifest.json` `version` to 0.3.0; move CHANGELOG Unreleased under `[0.3.0]` with the date.
2. `pytest` and `ruff check` pass; the hygiene hooks pass on the commit.
3. Tag `v0.3.0`, push (owner), and let HACS pick up the release.
4. On the owner's HA: update through HACS, restart, then check:
   - the hall panel shows a new frame within its refresh interval (15 min);
   - the HA log has no paperboard warnings after the start;
   - the "render errors" sensor on the screen stays `none` for a day.
5. Rollback: in HACS, redownload 0.2.2 and restart. The config entry needs no migration
   either way.
