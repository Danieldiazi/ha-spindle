"""Configure a read-only Spindle connection."""
import voluptuous as vol
from yarl import URL

from homeassistant import config_entries
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SpindleApiClient, SpindleApiError, SpindleAuthError, SpindleConnectionError
from .const import DOMAIN


def normalize_url(value: str) -> str:
    url = URL(value.strip())
    if (url.scheme not in {"http", "https"} or not url.host or url.user is not None
            or url.password is not None or url.query_string or url.fragment):
        raise ValueError("Invalid server URL")
    return str(url).rstrip("/")


class SpindleFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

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
        schema = vol.Schema({
            vol.Required("url"): str,
            vol.Optional("token"): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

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
        schema = vol.Schema({vol.Required("mode", default="default"): selector.SelectSelector(
            selector.SelectSelectorConfig(options=["default", "selected", "all"], translation_key="mode")
        )})
        return self.async_show_form(step_id="users", data_schema=schema, errors=errors)

    async def async_step_accounts(self, user_input=None):
        errors = {}
        if user_input is not None:
            names = user_input["accounts"]
            if names and set(names).issubset(self.users.names):
                return self._finish("selected", names)
            errors["accounts"] = "choose_accounts"
        defaults = [self.users.default] if self.users.default else []
        schema = vol.Schema({vol.Required("accounts", default=defaults): selector.SelectSelector(
            selector.SelectSelectorConfig(options=list(self.users.names), multiple=True)
        )})
        return self.async_show_form(step_id="accounts", data_schema=schema, errors=errors)
