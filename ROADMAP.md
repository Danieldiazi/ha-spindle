# Roadmap

ha-spindle is delivered in phases. Each phase ends with passing CI, updated
documentation in English and Spanish, a release and the maintainer's
validation in a real Home Assistant installation. The next phase starts only
after that validation (see `AGENTS.md`).

Progress is tracked in [GitHub milestones](https://github.com/Danieldiazi/ha-spindle/milestones)
and issues; this file gives the overview.

| Phase | Milestone | Goal | Status |
|---|---|---|---|
| 1 | Phase 1 – Functional skeleton | API client, config flow, coordinator, totals and last-track sensors | ✅ Released (v0.1.0–v0.1.2), pending validation |
| 2 | Phase 2 – Complete entities | Tops, peak hour, sessions, listening now, new-play events, options, reauth, reconfigure, diagnostics | ✅ Released (v0.2.0–v0.3.0), pending validation |
| 3 | Phase 3 – Polish and HACS | Cover proxy, `get_stats` service, new-user repairs, CI hardening, documentation | 🟡 Released in v0.4.0 except cover art (#10, blocked) and screenshots (#14) |
| 4 | Phase 4 – Dashboard | Lovelace dashboard with existing cards and a gap analysis | Planned |
| 5 | Phase 5 – Custom card | `spindle-card`, only for gaps approved after phase 4 | Not needed for now |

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

## Phase 3 – Polish and HACS

- #10 Authenticated cover proxy and `entity_picture` (depends on Spindle serving covers).
- #11 `spindle.get_stats` response service.
- #12 Fixable repair issue for new Spindle users outside "all" mode.
- #13 CI hardening: pinned actions, Dependabot, pip cache, coverage gate.
- #14 README: attribute contract, token setup, automation example, synthetic screenshots.
- #15 Optional Galician translation.

## Phase 4 – Dashboard with existing cards

- #16 YAML dashboard using native cards plus Mushroom / ApexCharts where justified.
- Gap table: what works well, what is mediocre, what existing cards cannot do.

## Phase 5 – Custom card (approval required)

- #17 TypeScript + Lit card limited to the gaps approved after phase 4.
- **Decision (Dec 2026): not needed for now.** With cover art in 0.5.0 the
  example dashboard covers every gap with existing cards except a day × hour
  heatmap, which does not justify maintaining a frontend card. If it is wanted
  later, the first step is a new integration attribute with the day × hour
  matrix (documented in the attribute contract), then a card or existing chart.

## Known external dependencies

- **Spindle cover art**: `/api/cover/*` needs Spindle's `NAVIDROME_URL`,
  `NAVIDROME_USER` and `NAVIDROME_PASSWORD`; otherwise it returns
  `404 {"error":"no cover"}` and ha-spindle simply shows no pictures.
- **Spindle API** is not formally versioned. Behaviour relied upon is
  documented in `AGENTS.md` and must be rechecked against the Spindle revision
  in use.
