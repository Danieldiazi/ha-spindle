# Working on ha-spindle

This guide applies to the whole repository. The maintainer's explicit instructions set the scope of each task. Ask for clarification when a change would expand that scope or change a privacy default.

## Project and scope

Spindle is a read-only, local-polling Home Assistant hub for listening statistics from a self-hosted Spindle server. Each config entry represents a server and each selected listener has a device. The runtime package lives in `custom_components/spindle/`. HACS installation and the current sensor inventory are documented in the English and Spanish README.

Work in the agreed order: basic integration, complete entities and configuration flows, polish, dashboard with existing cards, then an optional custom card. The maintainer validates each phase in Home Assistant before the next begins. A custom card requires explicit approval. Treat planned capabilities below as requirements for their respective phases.

## Network access, credentials and privacy

- Use GET requests to the configured Spindle read API only. Keep the client asynchronous, use Home Assistant's shared aiohttp session, retain TLS certificate verification, disable redirects and apply a 10-second timeout. Accept only HTTP(S) base URLs without embedded credentials, query strings or fragments.
- Request the optional read token through a password selector. Keep it in the config entry and send it as a bearer header only when nonempty. Never include it in logs, exceptions, entity states or attributes, image URLs, events, service responses, diagnostics or frontend card configuration.
- When implementing diagnostics, use `async_redact_data` for at least `token` and `url`. Use a minimal allowlist of diagnostic fields and test that neither value nor private listening data appears in the serialized result.
- An authenticated cover proxy must serve only supported IDs found in the authorized user's current coordinator data. Validate the entire ID (letters, digits, underscores and hyphens), use a fixed upstream cover route and reject unknown IDs before issuing a request. Never accept an arbitrary URL or path from a client.
- Use the default user as the initial selection. In default and selected modes persist the accounts authorized at setup. Only all-users mode authorizes future accounts automatically. Keep the configuration notice about Home Assistant recording what each selected user listens to and when. Apply this scope to sensors, events, diagnostics, services and images.
- Require maintainer approval before adding a runtime dependency. Document its purpose and pin the approved version.
- Use synthetic usernames, listening histories, track IDs, timestamps and images in tests, docs and CI. Preserve upstream response structure in fixtures. Use `http://<HOST-SPINDLE>:3590` in user examples and a reserved test host such as `spindle.invalid` in tests. Keep real addresses, paths, credentials, diagnostic dumps, and AI session links or trailers out of commits, PRs, issues and logs.
- Report a suspected vulnerability through GitHub's private vulnerability reporting if enabled. Otherwise ask the maintainer for a private reporting channel. Share technical details only through that channel.

## Data flow and stable interfaces

- Keep transport and parsing in `api.py`, with typed methods, frozen dataclasses and distinct authentication, connection and unexpected-response errors. An invalid optional field becomes unknown; an invalid response envelope is an API error. Confirm undocumented upstream semantics against a specific Spindle revision or a sanitized response before relying on them, including range boundaries, limits, heatmap timezone handling and cover ID formats.
- Store the typed coordinator on `ConfigEntry.runtime_data`. Use one coordinator per entry, query the user list each cycle and bound concurrent requests (currently four). Preserve successful resources on partial failure; make affected resources unavailable. Raise `UpdateFailed` on total failure. Route 401/403 to the reauth flow by raising `ConfigEntryAuthFailed`, never with the token in the message.
- Keep an entry without a unique ID while the server has no stable identifier. Detect duplicate normalized URLs during setup. Preserve device identifiers and entity unique IDs of the form `{entry_id}:{user}:{period_or_current}:{key}`, including during URL reconfiguration. Preserve config-entry data, option keys and documented public attributes across upgrades, with migrations and tests for unavoidable changes.
- A listener temporarily absent from Spindle keeps its device, entities and history; the entities become unavailable. In the options phase, explicitly deselecting a user removes that user's registered entities, device and stored event state. Removing a range removes only its entities.
- Treat documented names, types and units of dashboard attributes as public interfaces. Exclude large attributes such as top lists and hourly distributions from Recorder via `_unrecorded_attributes`. Confirm timezone and daylight-saving behavior before exposing local-time aggregates.

## Entity behavior and usability

- Poll every five minutes by default. Expose seven- and thirty-day ranges initially. When options are implemented, enforce a one-minute minimum interval. The planned listening-now threshold defaults to ten minutes.
- Use `has_entity_name`, translation keys, typed native values and concise names with the range in parentheses. Keep secondary sensors such as distinct tracks disabled by default.
- Numeric rolling-window counts and durations use `measurement` for window trends. Use `total_increasing` for supported lifetime counters with cumulative semantics. Text, timestamps and binary states carry no numeric state class. Confirm semantics before assigning a class to a new metric.
- Duration uses native seconds with hours and one decimal suggested for display. Counters have translated units. Keep the README note about the effect of a system-language change on long-term statistics.
- Write code, identifiers and comments in English. Keep `strings.json` and `translations/en.json` identical and maintain matching keys in `translations/es.json` and `translations/gl.json`. Check key parity when editing translations. Translate form errors and abort reasons, explaining the corrective action. Update both README language sections for user-visible changes.
- Empty histories and absent optional metadata are expected. Use debug logging for parse details without exposing values. Report transitions into and out of unavailability once instead of repeating warnings each poll.

## Tests and completion criteria

Use the Python version in CI (currently 3.14) and `pip install -r requirements-test.txt`. Before committing run `ruff check custom_components tests`, `ruff format --check custom_components tests` and `python -m pytest -q --cov=custom_components/spindle --cov-fail-under=95`; CI enforces all three. Mock the API client or HTTP boundary (`aioclient_mock` for transport tests). Use real Home Assistant setup and registries in platform tests and keep all listening data synthetic. Third-party GitHub Actions are pinned to commit SHAs and updated by Dependabot.

| Area | Coverage to maintain as features are added |
| --- | --- |
| Config flows | Successful setup, all selection modes, duplicates, network/authentication errors and malformed responses. |
| Coordinator | Partial and total failure, rejected token, account authorization, dynamic arrivals, disappearances and recovery. |
| API parsing | Representative responses for each supported endpoint, absent or mistyped fields, empty history and UTC timestamps. |
| Entities | Full setup/unload, stable IDs, devices, availability, enabled defaults, state classes, units and timestamps. |
| Phase 2 | Options cleanup, reauth/reconfigure, diagnostics redaction, event deduplication by user and `(id, playedAt)`, silent first start and restart persistence. |

Aim for at least 95% line coverage of the integration; claim coverage only when measured. Before calling a change complete, check the following as applicable:

- Add a regression test for behavior changes and verify pytest, hassfest and HACS validation. Report failed or unexecuted checks. Do not weaken tests to obtain a passing build.
- Verify translations, privacy, compatibility and migrations, update user-facing documentation, and describe how to confirm the behavior in Home Assistant.
- End each phase with actual verification results and instructions for the maintainer's installation test.

## Commits, CI and releases

- Use concise imperative English commit subjects and group one logical change per commit.
- Keep `domain` and `name` first in `manifest.json`, with all other keys alphabetical. Follow semantic versioning: patch for fixes, minor for backward-compatible features, major for breaking interfaces. Record user-visible changes in `CHANGELOG.md` before the next release, creating it on the first such change.
- CI checks every push and pull request. Publication follows successful CI on a push to `main`. For an installable release, increment the stable manifest version. The release tag is `vX.Y.Z`; HACS expects `spindle.zip` with the component manifest at the archive root.
- Verify the GitHub release and asset before reporting publication. Documentation-only changes do not require a new version.
