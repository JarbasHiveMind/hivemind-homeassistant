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


def test_requirements_ask_for_the_current_client():
    manifest = json.loads((ROOT / "custom_components/hivemind/manifest.json").read_text())
    floors = {r.name: r.specifier for r in map(Requirement, manifest["requirements"])}
    assert not floors["hivemind_bus_client"].contains("1.3.6", prereleases=True)
    assert floors["hivemind_bus_client"].contains("1.3.7a1")
    test = (ROOT / "requirements_test.txt").read_text()
    assert f"hivemind_bus_client{floors['hivemind_bus_client']}" in test
