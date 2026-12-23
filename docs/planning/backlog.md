# Backlog — paperboard

Open work only. Finished and dropped rows are in [backlog-done.md](backlog-done.md).

Next ID: **B-139**

**Sources:**
      Measured 18:05 on ha-host: a **warm** render takes **1,149 ms** (the max was 3,674 ms
      just after a restart), against ~80 ms on dev-host. That matters more now: a button
      press waits for one render before the panel gets its answer (B-089).
- R = `docs/research/HACS e-ink dashboard renderer.md` (deep research 2026-11-08), § = section.
- N = research notes in `<the maintainer's HA repo> e-ink dashboard renderer/`.
- V = vault page `servers/trmnl-dashboard/trmnl-dashboard.md` (owner feedback per mockup, design rules).
- M = mockup HTML `<the maintainer's notes>`.

## Last grooming 2026-11-08

This is the first refinement pass of the 6-phase plan (R §phases).

- **Order:** research tickets that de-risk a later choice come before the code that depends on
  them.
- **Splits:** every row is 1–6 h.
- **`decision:` rows:** physical-device switches and production deploys belong to the owner.
- **Goal of each phase:**
  - Phase 0: prove the stack.
  - Phase 1: the OG is served from HA.
  - Phase 2: the main mockup runs on real data.
  - Phase 3: all 8 mockups plus a schedule.
  - Phase 4: other panels.
  - Phase 5: public HACS release.

---

## Phase 5 — Publish (goal: a public HACS install another home can configure with no code)

- [ ] **B-072 · Upstream offer to cryptomilk** · 1h · prio P3 · needs: B-071 · src: R §build new
      Claude drafts an issue offering the device-API views; the owner posts it.

## Next — Pre-release testing (goal: the repo version is proven on the owner's real data and HA version before the owner releases it)

- [ ] **B-138 · Bento's forecast row clips the low temperatures on a 400x240 panel** · 1h · prio P3 · src: B-136
      Playdate only: the bottom row is too short for icon + high + low at scale 0.5; the font is not the cause.

## Cross-cutting

- [ ] **B-090 · Upstream: resvg-py releases the GIL** · 1h · prio P3 · src: B-088 · parked by the owner 2026-11-09
      The issue is drafted in `docs/upstream/resvg-py-release-gil.md`; the owner posts it. If upstream
      releases the GIL, the worker process can go.
