"""Home Assistant shows a lost and a new connection at once, not at the next poll."""

from .fake_bus import FakeHiveBus
from .test_entities import _one, _setup


async def test_a_lost_connection_shows_at_once(hass):
    fake = FakeHiveBus()
    await _setup(hass, fake)
    player = _one(hass, "media_player")
    assert hass.states.get(player).state == "idle"

    fake.close()
    fake.emitter.emit("close")
    await hass.async_block_till_done()

    assert hass.states.get(player).state == "unavailable"


async def test_a_new_connection_shows_at_once_and_asks_for_the_state(hass):
    fake = FakeHiveBus(connected=False)
    await _setup(hass, fake)
    player = _one(hass, "media_player")
    assert hass.states.get(player).state == "unavailable"

    fake.emitter.emit("open")  # the client says this before the handshake
    fake.handshake_event.set()
    await hass.async_block_till_done(wait_background_tasks=True)

    assert hass.states.get(player).state == "idle"
    assert "mycroft.volume.get" in [m.msg_type for m in fake.emitted]


async def test_failed_attempts_do_not_add_requests_to_the_next_connection(hass):
    fake = FakeHiveBus(connected=False)
    await _setup(hass, fake)
    for _ in range(6):
        fake.emitter.emit("open")
        await hass.async_block_till_done()

    fake.handshake_event.set()
    await hass.async_block_till_done(wait_background_tasks=True)

    assert [m.msg_type for m in fake.emitted].count("mycroft.volume.get") == 2  # player, mute


async def test_entities_ask_for_the_state_when_the_connection_is_there_first(hass):
    fake = FakeHiveBus()
    await _setup(hass, fake)
    assert "mycroft.volume.get" in [m.msg_type for m in fake.emitted]
