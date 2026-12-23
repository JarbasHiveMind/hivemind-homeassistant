"""Each entry has its own entity IDs, and an older installation keeps its entities."""

from unittest.mock import patch

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components import hivemind

from .fake_bus import FakeHiveBus
from .test_all_entities import EXPECTED
from .test_entities import DATA


async def _set_up(hass, entry):
    entry.add_to_hass(hass)
    with patch.object(hivemind, "_build_bus", return_value=FakeHiveBus()):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()


async def test_two_servers_with_the_same_name_show_all_entities(hass):
    registry = er.async_get(hass)
    for entry_id in ("one", "two"):
        await _set_up(
            hass, MockConfigEntry(domain="hivemind", data=DATA, entry_id=entry_id, version=2))
    for entry_id in ("one", "two"):
        entities = er.async_entries_for_config_entry(registry, entry_id)
        assert len(entities) == len(EXPECTED["voice_assistant"])
        assert all(hass.states.get(entity.entity_id) for entity in entities)
    assert len(dr.async_get(hass).devices) == 2


def _registered_before(hass, entry):
    """Register the entities and the device as version 1 did."""
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id="entry", identifiers={("hivemind", "Living-Room-test-ws://127.0.0.1")})
    before = {}
    for entity_id, seen in EXPECTED["voice_assistant"].items():
        domain, name = entity_id.split(".")
        key = seen["unique_id"].removeprefix("entry-")
        created = er.async_get(hass).async_get_or_create(
            domain, "hivemind", f"hm-{key}-Living-Room-test",
            config_entry=entry, device_id=device.id, suggested_object_id=f"my_{name}")
        before[f"entry-{key}"] = (created.id, created.entity_id, device.id)
    return before


def _registered_now(hass):
    entities = er.async_entries_for_config_entry(er.async_get(hass), "entry")
    return {e.unique_id: (e.id, e.entity_id, e.device_id) for e in entities}


@pytest.mark.parametrize("version", [0, 1])
async def test_an_older_entry_keeps_its_entities_and_device(hass, version):
    entry = MockConfigEntry(domain="hivemind", data=DATA, entry_id="entry", version=version)
    entry.add_to_hass(hass)
    before = _registered_before(hass, entry)
    with patch.object(hivemind, "_build_bus", return_value=FakeHiveBus()):
        assert await hass.config_entries.async_setup("entry")
        await hass.async_block_till_done()
    assert _registered_now(hass) == before
    assert len(dr.async_get(hass).devices) == 1
    assert entry.version == 2


async def test_a_migration_can_start_again(hass):
    entry = MockConfigEntry(domain="hivemind", data=DATA, entry_id="entry", version=1)
    entry.add_to_hass(hass)
    before = _registered_before(hass, entry)
    with (
        patch.object(dr, "async_entries_for_config_entry", side_effect=RuntimeError),
        pytest.raises(RuntimeError),
    ):
        await hivemind.async_migrate_entry(hass, entry)
    assert entry.version == 1
    assert await hivemind.async_migrate_entry(hass, entry)
    assert _registered_now(hass) == before


async def test_only_one_device_of_an_older_entry_is_migrated(hass):
    entry = MockConfigEntry(domain="hivemind", data=DATA, entry_id="entry", version=1)
    entry.add_to_hass(hass)
    for name in ("one", "two"):
        dr.async_get(hass).async_get_or_create(
            config_entry_id="entry", identifiers={("hivemind", name)})
    assert await hivemind.async_migrate_entry(hass, entry)
    assert entry.version == 2


async def test_two_entries_of_version_1_with_the_same_name_get_a_device_each(hass):
    devices = dr.async_get(hass)
    for entry_id in ("one", "two"):
        MockConfigEntry(
            domain="hivemind", data=DATA, entry_id=entry_id, version=1).add_to_hass(hass)
        devices.async_get_or_create(
            config_entry_id=entry_id, identifiers={("hivemind", "Living-Room-test-ws://x")})
    with patch.object(hivemind, "_build_bus", side_effect=lambda *_: FakeHiveBus()):
        assert await hass.config_entries.async_setup("one")
        await hass.async_block_till_done()
    registry = er.async_get(hass)
    for entry_id in ("one", "two"):
        entities = er.async_entries_for_config_entry(registry, entry_id)
        assert len(entities) == len(EXPECTED["voice_assistant"])
        used = {entity.device_id for entity in entities}
        assert [devices.async_get(i).identifiers for i in used] == [{("hivemind", entry_id)}]


async def test_an_entry_of_a_later_version_is_not_set_up(hass):
    entry = MockConfigEntry(domain="hivemind", data=DATA, version=3)
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
