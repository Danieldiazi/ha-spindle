# Roadmap

ha-spindle is delivered in phases. Each phase ends with passing CI, updated
documentation in English and Spanish, a release and the maintainer's
validation in a real Home Assistant installation. The next phase starts only
after that validation (see `AGENTS.md`).

Progress is tracked in [GitHub milestones](https://github.com/Danieldiazi/ha-spindle/milestones)
and issues; this file gives the overview.

| Phase | Milestone | Goal | Status |
|---|---|---|---|
| 1 | Phase 1 – Functional skeleton | API client, config flow, coordinator, totals and last-track sensors | ✅ Released (v0.1.0–v0.1.2) and validated in Home Assistant |
| 2 | Phase 2 – Complete entities | Tops, peak hour, sessions, listening now, new-play events, options, reauth, reconfigure, diagnostics | ✅ Released (v0.2.0–v0.3.0) and validated in Home Assistant |
| 3 | Phase 3 – Polish and HACS | Cover proxy, `get_stats` service, new-user repairs, CI hardening, documentation | ✅ Complete by v0.6.0; default HACS catalog inclusion is separate |
| 4 | Phase 4 – Dashboard | Lovelace dashboard with existing cards and a gap analysis | ✅ Complete (#16); example dashboard shipped in v0.5.0 |
| 5 | Phase 5 – Custom card | `spindle-card`, only for gaps approved after phase 4 | Not planned (#17 closed) |

## Phase 1 – Functional skeleton ✅

- Read-only async client with typed errors and defensive parsing.
- Config flow: URL, optional read token, user selection (default user, selected users, all users).
- Coordinator scoped to authorised users; partial failure handling; dynamic users in "all" mode.
- Per user: plays, listening time, distinct artists, albums and tracks (7d, 30d), last track, last listen.
- CI (pytest, hassfest, HACS validation), automated releases, local brand icon, `AGENTS.md`.

## Phase 2 – Complete entities ✅

- #1 Options flow: polling interval, user selection, ranges (`7d`, `30d`, `90d`, `year`, `all`), listening-now threshold; registry cleanup.
- #2 Reauthentication flow; #3 reconfiguration flow.
- #4 Top artist, track and album per range with top-5 attributes.
- #5 Peak hour with `hourly_plays` and `weekday_plays` in local time.
- #6 Sessions (7d).
- #7 "Listening now" binary sensor.
- #8 `spindle_new_play` bus event and per-user event entity, deduplicated and restart-safe.
- #9 Diagnostics with redaction; server status and last-update diagnostic entities.

## Phase 3 – Polish and HACS ✅

- #10 Authenticated cover proxy and `entity_picture` (shipped in v0.5.0; still requires the Spindle server to provide cover art).
- #11 `spindle.get_stats` response service.
- #12 Fixable repair issue for new Spindle users outside "all" mode.
- #13 CI hardening: pinned actions, Dependabot, pip cache, coverage gate.
- #14 README: attribute contract, token setup, automation example and synthetic screenshots (completed in v0.6.0).
- #15 Galician translation (shipped in v0.4.0).

## Phase 4 – Dashboard with existing cards ✅

- #16 YAML dashboard using native cards and ApexCharts.
- Gap table: what works well, what is mediocre, what existing cards cannot do.

## Phase 5 – Custom card (not planned)

- #17 was closed as not planned. Revisit only if a concrete dashboard gap is identified and the maintainer approves it.

## Later additions in v0.6.0

- **Today's plays and listening time** measure activity since local midnight.
- **Listening streak** counts consecutive local days with at least one play.
- **Listening sessions calendar** shows each listener's sessions as read-only calendar events.
- **Weekly listening matrix** (`weekday_hourly_plays`) exposes 7 days × 24 hours, Monday first. The data is available for a heatmap; the custom card remains outside the plan (#17).

These additions shipped after the original phase scope. The [v0.6.0 CI run](https://github.com/Danieldiazi/ha-spindle/actions/runs/50653145551) passed. This roadmap records Home Assistant validation for phases 1 and 2; validation of these four additions in the maintainer's installation is not recorded here. [Release notes](https://github.com/Danieldiazi/ha-spindle/releases/tag/v0.6.0)

## HACS distribution

- The integration can already be installed using a HACS custom repository. [Inclusion in the default HACS catalog](https://www.hacs.xyz/docs/publish/include/) is optional and requires a separate upstream PR.

## Known external dependencies

- **Spindle cover art** depends on Spindle's own Navidrome connection
  settings; without them ha-spindle simply shows no pictures.
- **Spindle API** is not formally versioned. Behaviour relied upon is
  documented in `AGENTS.md` and must be rechecked against the Spindle revision
  in use.
