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
