"""Position, announcements and logging of the media player."""

import logging
from datetime import timedelta

import pytest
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

    await hass.services.async_call(
        "media_player", "media_seek", {"entity_id": mp, "seek_position": 12.5}, blocking=True
    )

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


PAUSED = {**PLAYING, "player_state": 2}
STOPPED = {**PLAYING, "player_state": 0}
AT_45 = {"position": 45000, "length": 180000}


async def _player(hass, status=PLAYING):
    """A media player that OVOS told its status and a position of 45 s."""
    fake = FakeHiveBus()
    await _setup(hass, fake)
    mp = _one(hass, "media_player")
    fake.inject("ovos.common_play.status.response", status)
    fake.inject("ovos.common_play.get_track_position.response", AT_45)
    await hass.async_block_till_done()
    entity = hass.data["entity_components"]["media_player"].get_entity(mp)
    return fake, mp, entity


def _shown_position(hass, mp):
    """The position that a card shows: it counts on only while playing."""
    state = hass.states.get(mp)
    position = state.attributes["media_position"]
    updated = state.attributes.get("media_position_updated_at")
    if state.state == "playing" and updated:
        position += (dt_util.utcnow() - updated).total_seconds()
    return position


@pytest.mark.parametrize("status", [STOPPED, PAUSED], ids=["idle", "paused"])
async def test_polls_with_the_same_answer_change_no_state(hass, freezer, status):
    fake, mp, _ = await _player(hass, status)
    changes = []
    hass.bus.async_listen(
        "state_changed",
        lambda event: event.data["entity_id"] == mp and changes.append(event),
    )

    for _ in range(3):
        freezer.tick(timedelta(seconds=10))
        fake.inject("ovos.common_play.get_track_position.response", AT_45)
        fake.inject("ovos.common_play.status.response", status)
        await hass.async_block_till_done()

    assert changes == []


@pytest.mark.parametrize("resume", ["home_assistant", "push", "poll"])
async def test_resume_does_not_add_the_pause(hass, freezer, resume):
    fake, mp, _ = await _player(hass)
    fake.inject("ovos.common_play.player.state", {"state": 2})
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=60))

    if resume == "home_assistant":
        await hass.services.async_call(
            "media_player", "media_play", {"entity_id": mp}, blocking=True
        )
    elif resume == "push":
        fake.inject("ovos.common_play.player.state", {"state": 1})
    else:
        fake.inject("ovos.common_play.status.response", PLAYING)
    await hass.async_block_till_done()

    assert hass.states.get(mp).state == "playing"
    assert _shown_position(hass, mp) == 45


@pytest.mark.parametrize("changed", [{"title": "Two"}, {"uri": "file://2"}])
async def test_a_new_track_drops_the_old_position(hass, changed):
    fake, mp, _ = await _player(hass)
    one = {"title": "One", "uri": "file://1"}
    fake.inject("ovos.common_play.track_info.response", one)
    fake.inject("ovos.common_play.track_info.response", one)
    await hass.async_block_till_done()
    assert hass.states.get(mp).attributes["media_position"] == 45

    fake.inject("ovos.common_play.track_info.response", {**one, **changed})
    await hass.async_block_till_done()

    assert "media_position" not in hass.states.get(mp).attributes
    assert "media_position_updated_at" not in hass.states.get(mp).attributes


async def test_reconnect_does_not_add_the_gap(hass, freezer):
    fake, mp, entity = await _player(hass)
    fake.handshake_event.clear()
    await entity.async_update_ha_state(True)  # a poll while the server is away
    freezer.tick(timedelta(seconds=60))

    fake.handshake_event.set()
    await entity.async_update_ha_state(True)  # the first poll after it is back

    assert _shown_position(hass, mp) == 45


async def test_the_first_play_shows_a_position(hass, freezer):
    fake = FakeHiveBus()
    await _setup(hass, fake)
    mp = _one(hass, "media_player")
    fake.inject("ovos.common_play.status.response", STOPPED)
    fake.inject("ovos.common_play.get_track_position.response", {"position": 0})
    fake.inject("ovos.common_play.player.state", {"state": 1})
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=5))

    assert hass.states.get(mp).attributes.get("media_position_updated_at")
    assert _shown_position(hass, mp) == 5
