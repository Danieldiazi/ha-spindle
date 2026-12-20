"""Enable loading custom components in Home Assistant tests."""
import pytest

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True)
def enable_spindle(enable_custom_integrations):
    yield
