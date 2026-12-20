"""spindle.get_stats: return Spindle's JSON for scripts and templates."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .api import TOP_KINDS, SpindleApiError, SpindleAuthError
from .const import ALL_RANGES, DOMAIN

SERVICE_GET_STATS = "get_stats"
STAT_TYPES = ("totals", "tops", "sessions", "heatmap")

SCHEMA = vol.Schema(
    {
        vol.Required("config_entry_id"): cv.string,
        vol.Required("user"): cv.string,
        vol.Optional("range", default="7d"): vol.In(ALL_RANGES),
        vol.Required("type"): vol.In(STAT_TYPES),
    }
)


def async_setup_services(hass: HomeAssistant) -> None:
    async def get_stats(call: ServiceCall) -> ServiceResponse:
        entry = hass.config_entries.async_get_entry(call.data["config_entry_id"])
        if entry is None or entry.domain != DOMAIN:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_found")
        if entry.state is not ConfigEntryState.LOADED:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
        coordinator = entry.runtime_data
        user, period, kind = call.data["user"], call.data["range"], call.data["type"]
        # Privacy: never query a listener this entry is not authorised for.
        if not coordinator.settings.authorises(user):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="user_not_authorised",
                translation_placeholders={"user": user},
            )
        api = coordinator.api
        try:
            if kind == "tops":
                data = {k: await api.raw(f"tops/{k}", user=user, range=period) for k in TOP_KINDS}
            elif kind == "heatmap":
                offset = int(dt_util.now().utcoffset().total_seconds())
                data = await api.raw("heatmap", user=user, range=period, tz=str(offset))
            elif kind == "sessions":
                data = await api.raw("sessions", user=user, range=period, limit="200")
            else:
                data = await api.raw("totals", user=user, range=period)
        except SpindleAuthError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="auth_failed") from err
        except SpindleApiError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="request_failed") from err
        return {"user": user, "range": period, "type": kind, "data": data}

    hass.services.async_register(
        DOMAIN, SERVICE_GET_STATS, get_stats, schema=SCHEMA, supports_response=SupportsResponse.ONLY
    )
