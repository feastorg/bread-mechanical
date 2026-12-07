# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""A Slice's case from its own data: the format table, its slice.yaml and the format check's findings.

The caller (bread-infra's build-case workflow) runs the format check on the board and passes its findings in:
this package reads no board file and imports nothing from bread-infra. The findings must come from a check that
ran; one that skipped the board (no single board file, no format entry) is the caller's to refuse. Which findings
the case is built around, and the case's answer to each, is the case's knowledge and lives here.
"""

import re
from dataclasses import dataclass

from . import case, probe
from .params import CASE_FORMATS, IFACE, Params, template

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
# The USB port and plug are placed from the core's MCU and checked there, so where the case has MCU access a moved
# MCU is a case item too. That includes a Nano 2.54 nearer the -A wall: its port is where the template's is, but
# the plug has been checked only against a receptacle at the template position.
# The status window is placed from the core's LED and does not follow a moved one yet (bread-mechanical#25).
MCU_ITEM = "core.mcu"
# Excepted findings the library answers. None yet: each response comes with its own test (bread-mechanical#22).
RESPONSES: dict = {}
# Formats whose case is checked (tests/contract, tools/parity.py).
CHECKED_FORMATS = frozenset({"slice-S-v0", "slice-L-v0"})
T_RANGE = IFACE["slice_side_datums"]["board_thickness_range"]


class NoCase(Exception):
    """The board gets no case; `reasons` says why, one line each."""

    def __init__(self, reasons):
        self.reasons = list(reasons)
        super().__init__("; ".join(self.reasons))


class BadInput(ValueError):
    """The slice.yaml or the findings are not in the shape this reads."""


@dataclass
class Plan:
    pattern: str
    form_factor: str | None
    core: str
    board_t: float
    params: Params


def _thickness(value) -> float:
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(?:mm)?\s*", str(value))
    if not m:
        raise BadInput(f"hardware.pcb.thickness {value!r} is not a thickness in mm")
    return float(m.group(1))


LEVELS = frozenset({"finding", "advisory", "excepted"})


def _findings(findings) -> list[dict]:
    if not isinstance(findings, list) or not all(
        isinstance(f, dict) and all(isinstance(f.get(k), str) for k in ("item", "level", "msg")) for f in findings
    ):
        raise BadInput("findings must be a list of {item, level, msg} strings, as the format check gives them")
    unknown = sorted({f["level"] for f in findings} - LEVELS)
    if unknown:
        raise BadInput(f"finding levels {unknown}: the format check gives only {sorted(LEVELS)}")
    return findings


def _text(value, key, optional=False):
    if value is None and optional:
        return None
    if not isinstance(value, str):
        raise BadInput(f"{key} {value!r} is not a string")
    return value


def _section(d, key):
    v = d.get(key) if isinstance(d, dict) else None
    if v is None:
        return {}
    if not isinstance(v, dict):
        raise BadInput(f"{key} is not a mapping")
    return v


def plan(formats: dict, manifest: dict, findings: list[dict]) -> Plan:
    """What the case is for this board. Raises NoCase with every reason it gets none, or BadInput.

    formats: bread-infra's spec/slice/formats.yaml, parsed. manifest: the Slice's slice.yaml, parsed.
    findings: the format check's findings for the board, each {item, level, msg}."""
    if not isinstance(manifest, dict):
        raise BadInput("slice.yaml is not a mapping")
    if not isinstance(formats, dict) or not isinstance(formats.get("formats"), dict):
        raise BadInput("the format table has no formats mapping")
    hw = _section(manifest, "hardware")
    findings = _findings(findings)
    pattern = _text(_section(hw, "mounting").get("pattern"), "hardware.mounting.pattern", optional=True)
    if not pattern:
        raise NoCase(["hardware.mounting.pattern is not set: the board meets no format"])
    form_factor = _text(_section(hw, "mcu").get("form_factor"), "hardware.mcu.form_factor", optional=True)
    core = _text(hw.get("core", "v0"), "hardware.core")
    board_t = _thickness(_section(hw, "pcb").get("thickness", "1.6mm"))

    reasons = []
    fmt = formats["formats"].get(pattern)
    if isinstance(fmt, dict) and form_factor is not None and form_factor not in (fmt.get("cores") or {}):
        reasons.append(f"hardware.mcu.form_factor {form_factor!r}: {pattern} has no such core")
    if pattern not in CHECKED_FORMATS:
        reasons.append(f"{pattern}: the library's case for this format is not checked yet")
    if not T_RANGE[0] <= board_t <= T_RANGE[1]:
        reasons.append(f"board thickness {board_t} is outside the slot interface's {T_RANGE[0]}..{T_RANGE[1]}")
    if _section(_section(hw, "enclosure"), "modifiers"):
        reasons.append("hardware.enclosure.modifiers: the library does not apply modifiers")
    items = CASE_ITEMS | ({MCU_ITEM} if form_factor in (CASE_FORMATS.get("mcu_access") or {}) else set())
    for f in findings:
        item = f["item"].split(":")[0]
        if item not in items:
            continue
        if f["level"] == "finding":
            reasons.append(f"{f['item']} ({f['msg']}): fix the board, or declare it in slice.yaml hardware.exceptions")
        elif f["level"] == "excepted" and item not in RESPONSES:
            reasons.append(f"{f['item']}: excepted, but the case has no response to it yet")
    try:
        params = template(formats, pattern, form_factor, core=core, board_t=board_t)
    except ValueError as e:
        reasons.append(str(e))
        params = None
    except (KeyError, TypeError, IndexError) as e:
        raise BadInput(f"the case could not be derived from the format table and the case's own data ({e!r})") from e
    if reasons:
        raise NoCase(dict.fromkeys(reasons))  # one line per distinct reason (two hole findings read the same)
    return Plan(pattern, form_factor, core, board_t, params)


def build_slice(
    formats: dict, manifest: dict, findings: list[dict], geometry: dict | None = None, heights: dict | None = None
) -> tuple[Plan, dict]:
    """The board's plan and its case parts, in the slot frame. Raises NoCase or BadInput.

    geometry: the board as the format check reads it (probe.py). Given, every part of the board is checked against
    the case, and one the case would hit refuses it. heights: {ref: mm} each part stands off the board, measured
    or declared (heights.py); a part taller than the case refuses it."""
    p = plan(formats, manifest, findings)
    parts = case.build(p.params)
    if geometry is not None:
        try:
            hits = probe.clashes(p.params, parts, geometry, heights)
        except (KeyError, TypeError, ValueError) as e:
            raise BadInput(f"the board geometry is not in the shape the format check writes ({e!r})") from e
        if hits:
            raise NoCase(hits)
    return p, parts
