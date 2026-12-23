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

    before = hass.states.get(player).state
    with pytest.raises(HomeAssistantError, match="handshake is not complete"):
        await hass.services.async_call(
            "media_player", service, {"entity_id": player}, blocking=True
        )
    fake.inject("mycroft.volume.get.response", {"percent": 0.4})  # writes the state
    await hass.async_block_till_done()
    assert hass.states.get(player).state == before


async def test_a_notification_that_is_not_sent_is_an_error(hass):
    fake = FakeHiveBus()
    await _setup(hass, fake)

    def refuse(message):
        raise RuntimeError("the HiveMind handshake is not complete")

    fake.emit = refuse

    with pytest.raises(HomeAssistantError, match="handshake is not complete"):
        await hass.services.async_call(
            "notify", "send_message",
            {"entity_id": _one(hass, "notify"), "message": "Text"}, blocking=True,
        )
