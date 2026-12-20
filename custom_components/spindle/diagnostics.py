"""Diagnostics with the token, URL and all listening data left out."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import SpindleEntry

TO_REDACT = {"token", "url", "accounts", "known_users"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: SpindleEntry) -> dict[str, Any]:
    coordinator = entry.runtime_data
    settings = coordinator.settings
    snapshots = coordinator.data or {}
    # Allowlist: only counts and health flags, never usernames, tracks or timestamps of plays.
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "settings": {
            "mode": settings.mode,
            "authorised_accounts": len(settings.accounts) if settings.mode != "all" else "all",
            "ranges": list(settings.ranges),
            "interval_minutes": settings.interval,
            "listening_threshold_minutes": settings.threshold,
        },
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "last_success": coordinator.last_success.isoformat() if coordinator.last_success else None,
            "server_ok": coordinator.server_ok,
            "active_users": len(snapshots),
            "users_with_recent_errors": sum(not s.recent_ok for s in snapshots.values()),
            "ranges_with_total_errors": sum(len(settings.ranges) - len(s.totals) for s in snapshots.values()),
            "ranges_with_heatmap_errors": sum(len(settings.ranges) - len(s.heatmaps) for s in snapshots.values()),
            "users_with_session_errors": sum(s.sessions is None for s in snapshots.values()),
        },
    }
