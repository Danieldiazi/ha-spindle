# Changelog

## [0.6.1](https://github.com/Danieldiazi/ha-spindle/releases/tag/v0.6.1) · 2026-12-29

- Spindle is now included in the default HACS catalog. Update Spanish and English installation instructions to search for Spindle directly in HACS / Marketplace, without adding a custom repository.
- Retain manual installation options and update the documentation with a description of Spindle and generic examples.
- CI: migrate tests to the official Home Assistant pytest harness.

## [0.6.0](https://github.com/Danieldiazi/ha-spindle/releases/tag/v0.6.0) · 2026-12-20

- Add "Plays (today)" and "Listening time (today)" sensors per user. They reset at local midnight and use `total_increasing`, so statistics cards can show daily plays.
- Add a "Listening streak" sensor: consecutive local days with plays, with a `listened_today` attribute.
- Add a read-only "Listening sessions" calendar per user. Events are titled with the session's artists and list its tracks. The calendar is on while a session is in progress.
- Add the `weekday_hourly_plays` attribute (7 × 24, Monday first) to the peak hour sensors, for day × hour heatmaps.
- Add entity icons, translated coordinator errors and a shared base entity.
- Declare the quality scale rules in `quality_scale.yaml`.
- CI: weekly scheduled run to catch breaking changes from new Home Assistant releases.
- README: use cases, known limitations and removal instructions.
- README: screenshots of the example dashboard, the user selection step and a user's sensors, taken with synthetic data from the new `tools/demo_spindle.py` fake server.
- Example dashboard: cover of the last track, artist picture and thumbnails in the top 5 tables.

## [0.5.0](https://github.com/Danieldiazi/ha-spindle/releases/tag/v0.5.0) · 2026-12-20

- Add cover art through an authenticated Home Assistant proxy: entity pictures for "Last track" and the top sensors, and `image` URLs in `top_5`. The read token never reaches the browser and only covers from current data are served (#10).
- Add an example dashboard built with native cards and apexcharts-card (phase 4, #16).
- Document requirements (Home Assistant 2026.2+, apexcharts-card for the example dashboard) and declare the minimum Home Assistant version in `hacs.json`.

## [0.4.1](https://github.com/Danieldiazi/ha-spindle/releases/tag/v0.4.1) · 2026-12-20

- Fix: plays detected by the first poll after a restart now also trigger the "New play" event entity, not only the `spindle_new_play` bus event.

## [0.4.0](https://github.com/Danieldiazi/ha-spindle/releases/tag/v0.4.0) · 2026-12-20

- Add a Galician translation (#15).
- README (ES/EN): read-token setup for Spindle's docker-compose and a troubleshooting section (#14, screenshots pending).
- CI: Ruff lint and format checks, a 95 % coverage gate, pip caching, GitHub Actions pinned to commit SHAs and Dependabot updates (#13).
- Show a fixable repair issue when a new Spindle user appears outside all-users mode; enabling it adds the user to the options, ignoring it is remembered (#12).
- Add the `spindle.get_stats` response action, limited to authorised users (#11).

## [0.3.0](https://github.com/Danieldiazi/ha-spindle/releases/tag/v0.3.0) · 2026-12-20

Completes phase 2.

- Add diagnostics without the token, URL, usernames or listening data, and a server device with "Server status" and "Last successful update" diagnostic entities (#9).
- Fire `spindle_new_play` for every new play and add a per-user "New play" event entity. Plays are deduplicated by track and time, no events are fired for existing history, and the last play seen survives restarts and reloads (#8).
- Add a "Listening now" binary sensor per user that turns off exactly when the configured threshold expires (#7).
- Add a sessions (7d) sensor with the average duration and the last session (#6).
- Add a peak hour sensor per range with `hourly_plays` (24 values, local time) and `weekday_plays` (Monday first), not recorded (#5).
- Add top artist, track and album sensors per range, with `plays`, `minutes`, `artist` and a `top_5` list (not recorded) for dashboards (#4).
- Add a reconfigure flow to change the Spindle URL (and optionally the token) while keeping devices, entities, options and history (#3).
- Ask for a new read token when Spindle rejects the current one (reauthentication), instead of leaving the entities unavailable. Error messages now point to `SPINDLE_READ_TOKEN` (#2).

## [0.2.0](https://github.com/Danieldiazi/ha-spindle/releases/tag/v0.2.0) · 2026-12-20

- Add an options flow: polling interval (minimum 1 minute), user selection, ranges (`7d`, `30d`, `90d`, last 365 days, all time) and the listening-now threshold. Deselected users and removed ranges have their devices and entities deleted (#1).
- Add a record icon for Home Assistant and HACS.
- Run pytest, hassfest and HACS validation on pushes and pull requests. Publish new versions after successful checks on the main branch.

## [0.1.2](https://github.com/Danieldiazi/ha-spindle/releases/tag/v0.1.2) · 2026-12-20

- Correct manifest key order for hassfest.
- Document how a change of system language can affect long-term statistics for translated counter units.

## [0.1.1](https://github.com/Danieldiazi/ha-spindle/releases/tag/v0.1.1) · 2026-12-20

- First HACS release with an installable archive. Read listening totals and recent plays for authorized users.
- Add a last-listen timestamp, optional distinct-track sensors and long-term statistics for rolling counts and durations.
