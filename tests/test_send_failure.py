"""A command that the client does not send must fail in Home Assistant."""

import pytest
from homeassistant.exceptions import HomeAssistantError

from .fake_bus import FakeHiveBus
from .test_entities import _one, _setup


@pytest.mark.parametrize("service", ["media_play", "media_pause", "media_next_track"])
async def test_a_command_that_is_not_sent_is_an_error(hass, service):
    """The connection can drop after Home Assistant found the player available."""
    fake = FakeHiveBus()
    await _setup(hass, fake)
    player = _one(hass, "media_player")

    def refuse(message):
        raise RuntimeError("the HiveMind handshake is not complete")

    fake.emit = refuse

    with pytest.raises(HomeAssistantError, match="handshake is not complete"):
        await hass.services.async_call(
            "media_player", service, {"entity_id": player}, blocking=True
        )
