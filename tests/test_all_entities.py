"""Every entity of every device type: IDs, names, icons, answers and messages."""

import json
import re
from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_component import DATA_INSTANCES
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components import hivemind

from .fake_bus import FakeHiveBus
from .test_entities import DATA

ROOT = Path(__file__).parents[1]
EXPECTED = json.loads((Path(__file__).parent / "entities.json").read_text())

ANSWERS = [
    ("mycroft.audio.is_speaking", {"speaking": True}),
    ("mycroft.PHAL.is_alive.response", {"status": True}),
    ("mycroft.PHAL.is_ready.response", {"status": True}),
    ("mycroft.audio.is_alive.response", {"status": True}),
    ("mycroft.audio.is_ready.response", {"status": True}),
    ("mycroft.skills.is_alive.response", {"status": True}),
    ("mycroft.skills.is_ready.response", {"status": True}),
    ("mycroft.voice.is_alive.response", {"status": True}),
    ("mycroft.voice.is_ready.response", {"status": True}),
    ("mycroft.gui_service.is_alive.response", {"status": True}),
    ("mycroft.gui_service.is_ready.response", {"status": True}),
    ("mycroft.PHAL.is_alive.response", {}),
    ("recognizer_loop:state", {"state": "recording", "mode": "continuous"}),
    ("recognizer_loop:state", {"state": "confirmation", "mode": "hybrid"}),
    ("recognizer_loop:state", {"state": "sleeping", "mode": "sleeping"}),
    ("recognizer_loop:awoken", {}),
    ("recognizer_loop:sleep", {}),
    ("recognizer_loop:state", {}),
    ("system.ssh.status.response", {"enabled": True}),
    ("system.ssh.disabled", {}),
    ("system.ssh.enabled", {}),
    ("mycroft.volume.get.response", {"percent": 0.3, "muted": True}),
    ("mycroft.volume.unmute", {}),
    ("mycroft.volume.mute", {}),
    ("mycroft.mic.get_status.response", {"muted": True}),
]

ACTIONS = {
    "button": [("press", {})],
    "switch": [("turn_on", {}), ("turn_off", {})],
    "select": [("select_option", {"option": "hybrid"})],
    "notify": [("send_message", {"title": "Title", "message": "Text"})],
    "media_player": [
        ("media_play", {}), ("media_pause", {}), ("media_stop", {}),
        ("media_next_track", {}), ("media_previous_track", {}),
        ("media_seek", {"seek_position": 12.5}), ("clear_playlist", {}),
        ("volume_set", {"volume_level": 0.7}), ("volume_up", {}), ("volume_down", {}),
        ("volume_mute", {"is_volume_muted": True}),
        ("volume_mute", {"is_volume_muted": False}),
        ("shuffle_set", {"shuffle": True}), ("shuffle_set", {"shuffle": False}),
        ("repeat_set", {"repeat": "all"}), ("repeat_set", {"repeat": "off"}),
        ("play_media", {"media_content_type": "music", "media_content_id": "http://x/a.mp3"}),
        ("play_media", {"media_content_type": "music", "media_content_id": "http://x/a.mp3",
                        "enqueue": "add"}),
    ],
}


def _shown(state):
    if state.domain in ("button", "notify"):  # the state is the time of the last use
        return [None, state.attributes.get("icon")]
    return [state.state, state.attributes.get("icon")]


async def _record(hass, device_type):
    fake = FakeHiveBus()
    entry = MockConfigEntry(
        domain="hivemind", data={**DATA, "device_type": device_type}, entry_id="entry", version=2
    )
    entry.add_to_hass(hass)
    with patch.object(hivemind, "_build_bus", return_value=fake):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    async def sent():
        await hass.async_block_till_done()
        messages = [[m.msg_type, m.data] for m in fake.emitted]
        fake.emitted.clear()
        return messages

    await sent()
    record = {}
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    for registered in entities:
        entity = hass.data[DATA_INSTANCES][registered.domain].get_entity(registered.entity_id)
        state = hass.states.get(registered.entity_id)
        await entity.async_update_ha_state(True)
        record[registered.entity_id] = {
            "unique_id": registered.unique_id,
            "device": sorted(map(list, entity.device_info["identifiers"])),
            "name": state.attributes["friendly_name"],
            "device_class": state.attributes.get("device_class"),
            "options": state.attributes.get("options"),
            "poll": await sent(),
            "shows": [_shown(state)],
        }
    for message_type, data in ANSWERS:
        fake.inject(message_type, data)
        await hass.async_block_till_done()
        for entity_id, seen in record.items():
            shown = _shown(hass.states.get(entity_id))
            if shown != seen["shows"][-1]:
                seen["shows"].append(shown)
    for entity_id, seen in record.items():
        domain = entity_id.split(".")[0]
        seen["actions"] = []
        if "reconnect" in entity_id:  # its test is test_reconnect.py
            continue
        for service, data in ACTIONS.get(domain, []):
            await hass.services.async_call(
                domain, service, {"entity_id": entity_id, **data}, blocking=True)
            messages = [m for m in await sent() if m not in seen["poll"]]
            seen["actions"].append([service, messages, _shown(hass.states.get(entity_id))])
    return record


@pytest.mark.parametrize("device_type", ["agent", "media_player", "voice_assistant"])
async def test_entities_are_as_recorded(hass, device_type):
    record = await _record(hass, device_type)
    assert record.keys() == EXPECTED[device_type].keys()
    for entity_id, seen in record.items():
        assert seen == EXPECTED[device_type][entity_id], entity_id


def test_the_permissions_page_lists_each_message_type_that_is_sent_and_no_other():
    page = (ROOT / "docs" / "permissions.md").read_text()
    page = re.sub(r"<!--.*?-->", "", page, flags=re.DOTALL)  # the agent hint
    command, section = page.split("## Message types")
    listed = set(re.findall(r"^\| `([^`]+)`", section.split("## Security")[0], re.MULTILINE))
    joined = command.replace("\\\n", " ")  # a shell command ends at a line without a backslash
    add_client = re.search(r"^hivemind-core add-client.*", joined, re.MULTILINE)[0]
    allowed = set(re.findall(r"--allow (\S+)", add_client))
    sent = {
        message_type
        for entities in EXPECTED.values()
        for seen in entities.values()
        for message_type, _ in seen["poll"] + [m for _, sent, _ in seen["actions"] for m in sent]
    }
    assert {"missing": sorted(sent - listed), "not sent": sorted(listed - sent)} == {
        "missing": [], "not sent": []}
    assert allowed == listed, "the add-client command allows each listed type"
