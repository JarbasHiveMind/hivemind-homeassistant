"""Position, announcements and logging of the media player."""

import logging
from datetime import timedelta

from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.util import dt as dt_util

from .fake_bus import FakeHiveBus
from .test_entities import _one, _setup

PLAYING = {"player_state": 1, "media_state": None, "loop_state": 0}


async def test_position_moves_between_polls(hass, freezer):
    fake = FakeHiveBus()
    await _setup(hass, fake)
    mp = _one(hass, "media_player")
    fake.inject("ovos.common_play.status.response", PLAYING)
    fake.inject(
        "ovos.common_play.get_track_position.response",
        {"position": 45000, "length": 180000},
    )
    await hass.async_block_till_done()
    reported = dt_util.utcnow()

    freezer.tick(timedelta(seconds=5))

    # how a Home Assistant card computes the position that it shows
    attrs = hass.states.get(mp).attributes
    assert hass.states.get(mp).state == "playing"
    elapsed = dt_util.utcnow() - attrs.get("media_position_updated_at", dt_util.utcnow())
    assert attrs["media_position"] + elapsed.total_seconds() == 50
    assert attrs["media_position_updated_at"] == reported

    entity = hass.data["entity_components"]["media_player"].get_entity(mp)
    await entity.async_media_seek(12.5)

    attrs = hass.states.get(mp).attributes
    assert attrs["media_position"] == 12.5
    assert attrs["media_position_updated_at"] == dt_util.utcnow()


async def test_announce_is_not_offered(hass):
    """An announcement replaces the music, and nothing brings the music back."""
    await _setup(hass, FakeHiveBus())

    features = hass.states.get(_one(hass, "media_player")).attributes["supported_features"]

    assert features & MediaPlayerEntityFeature.PLAY_MEDIA
    assert not features & MediaPlayerEntityFeature.MEDIA_ANNOUNCE


async def test_a_poll_writes_no_info_line(hass, caplog):
    fake = FakeHiveBus()
    await _setup(hass, fake)
    entity = hass.data["entity_components"]["media_player"].get_entity(
        _one(hass, "media_player")
    )
    caplog.set_level(logging.DEBUG, "custom_components.hivemind")
    caplog.clear()

    await entity.async_update()
    fake.inject("mycroft.volume.get.response", {"percent": 0.4, "muted": False})
    fake.inject("ovos.common_play.track_info.response", {"title": "Song"})
    fake.inject("ovos.common_play.get_track_length.response", {"length": 180000})
    fake.inject("ovos.common_play.get_track_position.response", {"position": 45000})
    fake.inject("ovos.common_play.status.response", PLAYING)
    fake.inject("ovos.common_play.player.status.response", {"state": 1, "repeat": 0})
    await hass.async_block_till_done()

    ours = [r for r in caplog.records if r.name.startswith("custom_components.hivemind")]
    assert ours, "the poll was not seen"
    assert [r.getMessage() for r in ours if r.levelno >= logging.INFO] == []
