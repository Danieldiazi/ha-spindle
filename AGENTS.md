# Working on ha-spindle

These instructions apply throughout the repository.

## Scope and privacy

- Work on the current phase. Continue to the next phase after the maintainer validates the current one in Home Assistant. The dashboard starts with existing cards. A custom card requires explicit approval.
- Keep the integration read-only. Use Spindle's GET endpoints with Home Assistant's shared aiohttp session. Treat the read token as optional and omit the Authorization header when it is empty.
- Fetch listening data only for accounts authorized by the entry. Add future users automatically only in all-users mode.
- Use synthetic users, tracks, timestamps and IDs in examples and tests. Use `http://<HOST-SPINDLE>:3590` in user-facing examples. Keep real installation URLs, tokens, listening history, local paths and raw diagnostic dumps out of commits, CI logs, PRs and issues. Omit AI session links from project contributions.

## Compatibility

- Preserve existing entity unique IDs, device identifiers, config-entry data and documented attribute names across upgrades. Include a migration when a change requires one.
- Use the coordinator for polling and store runtime objects on the config entry. Keep API parsing isolated in `api.py`.
- Write code and comments in English. Update `strings.json`, English and Spanish UI translations, and both README sections when a user-facing change affects them.

## Verification and releases

- Run `python -m pytest -q` with the Home Assistant test dependencies. Add focused regression tests for changes in behavior. Use mocked Spindle responses when exercising the real Home Assistant platform.
- Keep `domain` and `name` first in `manifest.json`, then sort the remaining keys alphabetically.
- For an installable release, increment the stable version in the manifest. The release workflow on `main` runs hassfest and pytest, builds `spindle.zip` from the tracked integration files, and publishes it for HACS. Check the workflow result and the release asset before reporting publication.
- Documentation-only edits do not need a release. Keep HACS installation steps and the current sensor inventory in the README.
