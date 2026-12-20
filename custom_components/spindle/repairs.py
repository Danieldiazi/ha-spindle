"""Repair issues: offer to enable listeners that appeared after setup."""

from __future__ import annotations

from homeassistant import data_entry_flow
from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from .const import CONF_ACCOUNTS, CONF_MODE, DOMAIN, MODE_ALL, MODE_SELECTED
from .settings import entry_settings

KNOWN_USERS = "known_users"


def issue_id(entry_id: str, user: str) -> str:
    return f"new_user_{entry_id}_{user}"


@callback
def async_update_new_user_issues(hass: HomeAssistant, entry, server_users: tuple[str, ...]) -> None:
    """Create an issue for each listener that appeared after setup and is not authorised.

    The first time an entry sees the user list it only records it, so existing
    accounts (such as admin) are never reported. The new user is not queried
    until the administrator enables it. Ignoring the issue is remembered.
    """
    settings = entry_settings(entry)
    known = entry.data.get(KNOWN_USERS)
    if known is None:
        hass.config_entries.async_update_entry(entry, data={**entry.data, KNOWN_USERS: sorted(server_users)})
        return
    known_set = set(known)
    for user in known_set | set(server_users):
        if settings.mode == MODE_ALL or settings.authorises(user) or user not in server_users:
            ir.async_delete_issue(hass, DOMAIN, issue_id(entry.entry_id, user))
    for user in server_users:
        if user in known_set or settings.mode == MODE_ALL or settings.authorises(user):
            continue
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id(entry.entry_id, user),
            is_fixable=True,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="new_user",
            translation_placeholders={"user": user},
            data={"entry_id": entry.entry_id, "user": user},
        )
    if set(server_users) - known_set:
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, KNOWN_USERS: sorted(known_set | set(server_users))}
        )


class EnableUserFlow(ConfirmRepairFlow):
    """Enable the new listener in the entry's options when confirmed."""

    def __init__(self, entry_id: str, user: str) -> None:
        super().__init__()
        self._entry_id = entry_id
        self._user = user

    async def async_step_confirm(self, user_input=None) -> data_entry_flow.FlowResult:
        if user_input is not None:
            entry = self.hass.config_entries.async_get_entry(self._entry_id)
            if entry is not None:
                settings = entry_settings(entry)
                options = {
                    **entry.options,
                    CONF_MODE: MODE_SELECTED,
                    CONF_ACCOUNTS: sorted({*settings.accounts, self._user}),
                    "ranges": list(settings.ranges),
                    "interval": settings.interval,
                    "listening_threshold": settings.threshold,
                }
                self.hass.config_entries.async_update_entry(entry, options=options)
                self.hass.config_entries.async_schedule_reload(entry.entry_id)
            return self.async_create_entry(data={})
        return self.async_show_form(step_id="confirm", description_placeholders={"user": self._user})


async def async_create_fix_flow(hass: HomeAssistant, issue_id: str, data: dict | None) -> RepairsFlow:
    return EnableUserFlow(data["entry_id"], data["user"])
