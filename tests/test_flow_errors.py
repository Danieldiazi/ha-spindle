"""Remaining config, options, reauth and reconfigure flow branches."""

from datetime import UTC, datetime
from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spindle.api import (
    Play,
    SpindleApiClient,
    SpindleApiError,
    SpindleAuthError,
    Totals,
    Users,
)

URL = "http://spindle.invalid:3590"


async def test_user_step_branches(hass):
    flow = await hass.config_entries.flow.async_init("spindle", context={"source": config_entries.SOURCE_USER})
    assert flow["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"url": "ftp://x"})
    assert result["errors"] == {"url": "invalid_url"}
    with patch.object(SpindleApiClient, "users", side_effect=SpindleApiError):
        result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"url": URL})
    assert result["errors"] == {"base": "unknown"}
    with patch.object(SpindleApiClient, "users", return_value=Users(("alice", "bob"), None)):
        result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"url": URL})
        result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"mode": "default"})
        assert result["errors"] == {"mode": "missing_default"}
        result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"mode": "selected"})
        assert result["step_id"] == "accounts"
        result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"accounts": []})
        assert result["errors"] == {"accounts": "choose_accounts"}
        with patch("custom_components.spindle.async_setup_entry", return_value=True):
            result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"accounts": ["bob"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["accounts"] == ["bob"]


@pytest.fixture
async def loaded(hass):
    entry = MockConfigEntry(domain="spindle", data={"url": URL, "token": "", "mode": "all"})
    entry.add_to_hass(hass)
    with (
        patch.object(SpindleApiClient, "users", return_value=Users(("alice",), None)),
        patch.object(SpindleApiClient, "totals", return_value=Totals(1, 60, 1, 1, 1)),
        patch.object(
            SpindleApiClient, "last_play", return_value=Play("a1", "T", "A", "B", datetime(2026, 1, 5, tzinfo=UTC))
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        yield entry


OPTIONS = {"ranges": ["7d"], "interval": 5, "listening_threshold": 10}


async def test_options_branches(hass, loaded):
    for exc, error in ((SpindleAuthError, "invalid_auth"), (SpindleApiError, "unknown")):
        flow = await hass.config_entries.options.async_init(loaded.entry_id)
        with patch.object(SpindleApiClient, "users", side_effect=exc):
            result = await hass.config_entries.options.async_configure(flow["flow_id"], {"mode": "selected", **OPTIONS})
        assert result["errors"] == {"base": error}
    flow = await hass.config_entries.options.async_init(loaded.entry_id)
    result = await hass.config_entries.options.async_configure(flow["flow_id"], {"mode": "default", **OPTIONS})
    assert result["errors"] == {"mode": "missing_default"}
    flow = await hass.config_entries.options.async_init(loaded.entry_id)
    result = await hass.config_entries.options.async_configure(flow["flow_id"], {"mode": "selected", **OPTIONS})
    result = await hass.config_entries.options.async_configure(flow["flow_id"], {"accounts": []})
    assert result["errors"] == {"accounts": "choose_accounts"}


async def test_reauth_and_reconfigure_errors(hass, loaded):
    result = await loaded.start_reauth_flow(hass)
    with patch.object(SpindleApiClient, "users", side_effect=SpindleApiError):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"token": "x" * 30})
    assert result["errors"] == {"base": "unknown"}
    for exc, error in ((SpindleAuthError, "invalid_auth"), (SpindleApiError, "unknown")):
        flow = await loaded.start_reconfigure_flow(hass)
        with patch.object(SpindleApiClient, "users", side_effect=exc):
            result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"url": URL})
        assert result["errors"] == {"base": error}
