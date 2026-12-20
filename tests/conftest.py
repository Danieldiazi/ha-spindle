"""Enable loading custom components in Home Assistant tests."""
import pytest

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True)
def enable_spindle(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def default_tops(request):
    """Top lists are empty unless a test patches them; tests never reach the network."""
    from unittest.mock import patch

    from custom_components.spindle.api import SpindleApiClient

    if request.node.get_closest_marker("real_api"):
        yield
        return
    from custom_components.spindle.api import Heatmap

    with (
        patch.object(SpindleApiClient, "tops", return_value=[]),
        patch.object(SpindleApiClient, "heatmap", return_value=Heatmap((0,) * 24, (0,) * 7)),
        patch.object(SpindleApiClient, "sessions", return_value=[]),
    ):
        yield
