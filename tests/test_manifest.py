"""Floors that manifest.json and hacs.json must keep."""

import json
from pathlib import Path

from packaging.requirements import Requirement

ROOT = Path(__file__).parents[1]


def test_requirements_rule_out_the_ovos_utils_that_downgrades_rich():
    """ovos-utils below 0.15.4a1 caps rich under the one in the HA image.

    No stable release lifts the cap, and pip takes a prerelease only for a
    requirement that names one.
    """
    manifest = json.loads((ROOT / "custom_components/hivemind/manifest.json").read_text())
    floors = {r.name: r.specifier for r in map(Requirement, manifest["requirements"])}
    assert not floors["ovos_utils"].contains("0.8.5", prereleases=True)
    assert floors["ovos_utils"].contains("0.15.4a1")


def test_hacs_minimum_is_the_first_release_with_the_apis_in_use():
    """NotifyEntity is new in 2024.5, ConfigEntry.runtime_data in 2024.6."""
    assert json.loads((ROOT / "hacs.json").read_text())["homeassistant"] == "2024.6.0"


def test_requirements_rule_out_a_client_that_cannot_be_closed():
    """close() ends the reconnect worker from 1.0.17a1, a stuck one from 1.1.18a1.

    Up to 1.2.11a1 the client also imports ``bitstring.BitStream``, which the
    bitstring of the Home Assistant image does not have.
    """
    manifest = json.loads((ROOT / "custom_components/hivemind/manifest.json").read_text())
    floors = {r.name: r.specifier for r in map(Requirement, manifest["requirements"])}
    assert not floors["hivemind_bus_client"].contains("1.2.11a1", prereleases=True)
    assert floors["hivemind_bus_client"].contains("1.2.11a2")
    test = (ROOT / "requirements_test.txt").read_text()
    assert f"hivemind_bus_client{floors['hivemind_bus_client']}" in test
