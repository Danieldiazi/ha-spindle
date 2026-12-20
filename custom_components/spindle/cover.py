"""Serve Spindle cover art to the Home Assistant frontend.

Images are fetched by Home Assistant with the read token, so the token never
reaches the browser. Browsers load ``entity_picture`` and dashboard images
without an Authorization header, so the URL carries a random per-entry key
instead, and only cover IDs present in the current data of authorised users
are served.
"""

from __future__ import annotations

from hmac import compare_digest
from http import HTTPStatus
import logging

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .api import COVER_ID, SpindleApiError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class SpindleCoverView(HomeAssistantView):
    url = "/api/spindle/cover/{entry_id}/{cover_id}"
    name = "api:spindle:cover"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, entry_id: str, cover_id: str) -> web.Response:
        not_found = web.Response(status=HTTPStatus.NOT_FOUND)
        entry = self.hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
            return not_found
        coordinator = entry.runtime_data
        token = request.query.get("token", "")
        if not compare_digest(token.encode(), coordinator.cover_token.encode()):
            return not_found
        if not COVER_ID.fullmatch(cover_id) or cover_id not in coordinator.cover_ids:
            return not_found
        try:
            image = await coordinator.api.cover(cover_id)
        except SpindleApiError:
            _LOGGER.debug("Cover could not be fetched from Spindle")
            return not_found
        if image is None:
            return not_found
        body, content_type = image
        return web.Response(body=body, content_type=content_type, headers={"Cache-Control": "private, max-age=86400"})
