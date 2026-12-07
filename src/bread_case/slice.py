# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""A Slice's case from its own data: the format table, its slice.yaml and the format check's findings.

The caller (bread-infra's build-case workflow) runs the format check on the board and passes its findings in:
this package reads no board file and imports nothing from bread-infra. Which findings the case is built around,
and the case's answer to each, is the case's knowledge and lives here.
"""

import re
from dataclasses import dataclass

from . import case
from .params import Params, template

# Format-check findings the case is built around. An unexcepted one blocks the case: the board is to be fixed, or
# the deviation declared in slice.yaml hardware.exceptions. An excepted one needs a response below. Every other
# finding (the core's back-side parts, holes.keepout, the advisory front_io) is the format check's, not the case's.
CASE_ITEMS = frozenset(
    {
        "outline",
        "corner_r",
        "bus",
        "holes",
        "zones.bus_edge_strip",
        "zones.bus_edge_overhang",
        "zones.bus_window",
        "zones.boss_keepout",
        "zones.corner_towers",
    }
)
# Excepted findings the library answers. None yet: each response comes with its own test (bread-mechanical#22).
RESPONSES: dict = {}


class NoCase(Exception):
    """The board gets no case; `reasons` says why, one line each."""

    def __init__(self, reasons):
        self.reasons = list(reasons)
        super().__init__("; ".join(self.reasons))


@dataclass
class Plan:
    pattern: str
    form_factor: str | None
    core: str
    board_t: float
    params: Params


def _thickness(value) -> float:
    m = re.fullmatch(r"\s*([\d.]+)\s*(mm)?\s*", str(value))
    if not m:
        raise NoCase([f"hardware.pcb.thickness {value!r} is not a thickness in mm"])
    return float(m.group(1))


def plan(formats: dict, manifest: dict, findings: list[dict]) -> Plan:
    """What the case is for this board, or NoCase with every reason it gets none.

    formats: bread-infra's spec/slice/formats.yaml, parsed. manifest: the Slice's slice.yaml, parsed.
    findings: the format check's findings for the board, each {item, level, msg}."""
    hw = manifest.get("hardware") or {}
    pattern = (hw.get("mounting") or {}).get("pattern")
    if not pattern:
        raise NoCase(["hardware.mounting.pattern is not set: the board meets no format"])
    reasons = []
    for f in findings:
        item = f["item"].split(":")[0]
        if item not in CASE_ITEMS:
            continue
        if f["level"] == "finding":
            reasons.append(f"{f['item']} ({f['msg']}): fix the board, or declare it in slice.yaml hardware.exceptions")
        elif f["level"] == "excepted" and item not in RESPONSES:
            reasons.append(f"{f['item']}: excepted, but the case has no response to it yet")
    form_factor = (hw.get("mcu") or {}).get("form_factor")
    core = hw.get("core", "v0")
    board_t = _thickness((hw.get("pcb") or {}).get("thickness", "1.6mm"))
    try:
        params = template(formats, pattern, form_factor, core=core, board_t=board_t)
    except ValueError as e:
        reasons.append(str(e))
        params = None
    if reasons:
        raise NoCase(dict.fromkeys(reasons))  # one line per distinct reason (two hole findings read the same)
    return Plan(pattern, form_factor, core, board_t, params)


def build_slice(formats: dict, manifest: dict, findings: list[dict]) -> tuple[Plan, dict]:
    """The board's plan and its case parts, in the slot frame. Raises NoCase."""
    p = plan(formats, manifest, findings)
    return p, case.build(p.params)
