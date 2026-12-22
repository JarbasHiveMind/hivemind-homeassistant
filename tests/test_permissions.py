"""The README allowlist holds exactly the message types that the code sends."""

import ast
import re
from pathlib import Path

from custom_components.hivemind.binary_sensor import (
    _PROC_LABELS,
    HiveMindAliveSensor,
    HiveMindReadySensor,
)

ROOT = Path(__file__).parents[1]


def _sent():
    sent = set()
    for path in (ROOT / "custom_components" / "hivemind").glob("*.py"):
        nodes = list(ast.walk(ast.parse(path.read_text())))
        for call in nodes:
            if not (isinstance(call, ast.Call) and getattr(call.func, "id", "") == "Message"):
                continue
            kind = call.args[0]
            if isinstance(kind, ast.Constant):
                sent.add(kind.value)
            elif isinstance(kind, ast.Name):  # a variable that holds one of some literals
                sent |= {
                    node.value.value for node in nodes
                    if isinstance(node, ast.Assign)
                    and getattr(node.targets[0], "id", "") == kind.id
                }
            else:  # the alive/ready probe of each service
                assert ast.unparse(kind) == "f'mycroft.{self._proc_name}.{self._request}'", (
                    f"teach this test to read {ast.unparse(kind)} ({path.name})"
                )
                sent |= {
                    f"mycroft.{service}.{sensor._request}"
                    for service in _PROC_LABELS
                    for sensor in (HiveMindAliveSensor, HiveMindReadySensor)
                }
    return sent


def test_readme_lists_each_message_type_that_is_sent_and_no_other():
    section = (ROOT / "README.md").read_text().split("## Permissions Required")[1]
    listed = set(re.findall(r"^- `([^`]+)`", section.split("### Security notes")[0], re.MULTILINE))
    sent = _sent()
    assert {"missing": sorted(sent - listed), "not sent": sorted(listed - sent)} == {
        "missing": [], "not sent": []}
