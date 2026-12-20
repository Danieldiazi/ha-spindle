"""Configure a read-only Spindle connection."""

from collections.abc import Mapping
from typing import Any

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import voluptuous as vol
from yarl import URL

from .api import SpindleApiClient, SpindleApiError, SpindleAuthError, SpindleConnectionError
from .const import (
    ALL_RANGES,
    CONF_ACCOUNTS,
    CONF_INTERVAL,
    CONF_MODE,
    CONF_RANGES,
    CONF_THRESHOLD,
    DOMAIN,
    MAX_INTERVAL,
    MAX_THRESHOLD,
    MIN_INTERVAL,
    MIN_THRESHOLD,
    MODE_ALL,
    MODE_DEFAULT,
    MODE_SELECTED,
    MODES,
)
from .settings import entry_settings


def normalize_url(value: str) -> str:
    url = URL(value.strip())
    if (
        url.scheme not in {"http", "https"}
        or not url.host
        or url.user is not None
        or url.password is not None
        or url.query_string
        or url.fragment
    ):
        raise ValueError("Invalid server URL")
    return str(url).rstrip("/")


class SpindleFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> "SpindleOptionsFlow":
        return SpindleOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                url = normalize_url(user_input["url"])
                self._async_abort_entries_match({"url": url})
                token = user_input.get("token", "").strip()
                api = SpindleApiClient(url, token, async_get_clientsession(self.hass))
                self.users = await api.users()
            except ValueError:
                errors["url"] = "invalid_url"
            except SpindleAuthError:
                errors["base"] = "invalid_auth"
            except SpindleConnectionError:
                errors["base"] = "cannot_connect"
            except SpindleApiError:
                errors["base"] = "unknown"
            else:
                self.connection = {"url": url, "token": token}
                return await self.async_step_users()
        schema = vol.Schema(
            {
                vol.Required("url"): str,
                vol.Optional("token"): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]):
        """Start reauthentication when Spindle rejects the read token."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        entry = self._get_reauth_entry()
        errors = {}
        if user_input is not None:
            token = user_input.get("token", "").strip()
            api = SpindleApiClient(entry.data["url"], token, async_get_clientsession(self.hass))
            try:
                await api.users()
            except SpindleAuthError:
                errors["base"] = "invalid_auth"
            except SpindleConnectionError:
                errors["base"] = "cannot_connect"
            except SpindleApiError:
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(entry, data_updates={"token": token})
        schema = vol.Schema(
            {
                vol.Optional("token"): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(step_id="reauth_confirm", data_schema=schema, errors=errors)

    async def async_step_reconfigure(self, user_input=None):
        """Change the Spindle URL (and optionally the token) of an existing entry."""
        entry = self._get_reconfigure_entry()
        errors = {}
        if user_input is not None:
            try:
                url = normalize_url(user_input["url"])
            except ValueError:
                errors["url"] = "invalid_url"
            else:
                if any(
                    other.entry_id != entry.entry_id and other.data.get("url") == url
                    for other in self._async_current_entries(include_ignore=False)
                ):
                    errors["url"] = "already_configured"
                else:
                    # An empty field keeps the stored token; use reauth to clear it.
                    token = user_input.get("token", "").strip() or entry.data.get("token", "")
                    api = SpindleApiClient(url, token, async_get_clientsession(self.hass))
                    try:
                        await api.users()
                    except SpindleAuthError:
                        errors["base"] = "invalid_auth"
                    except SpindleConnectionError:
                        errors["base"] = "cannot_connect"
                    except SpindleApiError:
                        errors["base"] = "unknown"
                    else:
                        return self.async_update_reload_and_abort(entry, data_updates={"url": url, "token": token})
        suggested = user_input["url"] if user_input else entry.data["url"]
        schema = vol.Schema(
            {
                vol.Required("url", default=suggested): str,
                vol.Optional("token"): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)

    def _finish(self, mode, accounts=()):
        self._async_abort_entries_match({"url": self.connection["url"]})
        data = {**self.connection, "mode": mode}
        if mode != "all":
            data["accounts"] = list(accounts)
        return self.async_create_entry(title="Spindle", data=data)

    async def async_step_users(self, user_input=None):
        errors = {}
        if user_input:
            mode = user_input["mode"]
            if mode == "selected":
                return await self.async_step_accounts()
            if mode == "all":
                return self._finish(mode)
            if self.users.default:
                return self._finish(mode, [self.users.default])
            errors["mode"] = "missing_default"
        schema = vol.Schema(
            {
                vol.Required("mode", default="default"): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=["default", "selected", "all"], translation_key="mode")
                )
            }
        )
        return self.async_show_form(step_id="users", data_schema=schema, errors=errors)

    async def async_step_accounts(self, user_input=None):
        errors = {}
        if user_input is not None:
            names = user_input["accounts"]
            if names and set(names).issubset(self.users.names):
                return self._finish("selected", names)
            errors["accounts"] = "choose_accounts"
        defaults = [self.users.default] if self.users.default else []
        schema = vol.Schema(
            {
                vol.Required("accounts", default=defaults): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=list(self.users.names), multiple=True)
                )
            }
        )
        return self.async_show_form(step_id="accounts", data_schema=schema, errors=errors)


def _number(minimum: int, maximum: int) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=1,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement="min",
        )
    )


class SpindleOptionsFlow(config_entries.OptionsFlowWithReload):
    """Change polling, ranges and which listeners are authorised."""

    def __init__(self) -> None:
        self._pending: dict = {}
        self._users = None

    async def _fetch_users(self, errors: dict) -> bool:
        api = SpindleApiClient(
            self.config_entry.data["url"], self.config_entry.data.get("token", ""), async_get_clientsession(self.hass)
        )
        try:
            self._users = await api.users()
        except SpindleAuthError:
            errors["base"] = "invalid_auth"
        except SpindleConnectionError:
            errors["base"] = "cannot_connect"
        except SpindleApiError:
            errors["base"] = "unknown"
        else:
            return True
        return False

    def _save(self, mode: str, accounts=()):
        options = {**self._pending, CONF_MODE: mode}
        if mode != MODE_ALL:
            options[CONF_ACCOUNTS] = list(accounts)
        return self.async_create_entry(data=options)

    async def async_step_init(self, user_input=None):
        current = entry_settings(self.config_entry)
        errors: dict[str, str] = {}
        if user_input is not None:
            ranges = [r for r in ALL_RANGES if r in user_input[CONF_RANGES]]
            if not ranges:
                errors[CONF_RANGES] = "choose_ranges"
            else:
                self._pending = {
                    CONF_RANGES: ranges,
                    CONF_INTERVAL: int(user_input[CONF_INTERVAL]),
                    CONF_THRESHOLD: int(user_input[CONF_THRESHOLD]),
                }
                mode = user_input[CONF_MODE]
                if mode == MODE_ALL:
                    return self._save(mode)
                if mode == MODE_DEFAULT and current.mode == MODE_DEFAULT:
                    # Keep the account the administrator authorised at setup.
                    return self._save(mode, current.accounts)
                if await self._fetch_users(errors):
                    if mode == MODE_SELECTED:
                        return await self.async_step_accounts()
                    if self._users.default:
                        return self._save(mode, [self._users.default])
                    errors[CONF_MODE] = "missing_default"
            defaults = user_input
        else:
            defaults = {
                CONF_MODE: current.mode,
                CONF_RANGES: list(current.ranges),
                CONF_INTERVAL: current.interval,
                CONF_THRESHOLD: current.threshold,
            }
        schema = vol.Schema(
            {
                vol.Required(CONF_MODE, default=defaults[CONF_MODE]): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=list(MODES), translation_key="mode")
                ),
                vol.Required(CONF_RANGES, default=defaults[CONF_RANGES]): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=list(ALL_RANGES), multiple=True, translation_key="range")
                ),
                vol.Required(CONF_INTERVAL, default=defaults[CONF_INTERVAL]): _number(MIN_INTERVAL, MAX_INTERVAL),
                vol.Required(CONF_THRESHOLD, default=defaults[CONF_THRESHOLD]): _number(MIN_THRESHOLD, MAX_THRESHOLD),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)

    async def async_step_accounts(self, user_input=None):
        errors: dict[str, str] = {}
        names = list(self._users.names)
        if user_input is not None:
            chosen = user_input[CONF_ACCOUNTS]
            if chosen and set(chosen).issubset(names):
                return self._save(MODE_SELECTED, chosen)
            errors[CONF_ACCOUNTS] = "choose_accounts"
        current = [n for n in entry_settings(self.config_entry).accounts if n in names]
        if not current and self._users.default:
            current = [self._users.default]
        schema = vol.Schema(
            {
                vol.Required(CONF_ACCOUNTS, default=current): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=names, multiple=True)
                )
            }
        )
        return self.async_show_form(step_id="accounts", data_schema=schema, errors=errors)
