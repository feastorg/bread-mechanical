# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""A Slice's case from its own data: the format table, its slice.yaml and the format check's findings.

The caller (bread-infra's build-case workflow) runs the format check on the board and passes its findings in:
this package reads no board file and imports nothing from bread-infra. The findings must come from a check that
ran; one that skipped the board (no single board file, no format entry) is the caller's to refuse. Which findings
the case is built around, and the case's answer to each, is the case's knowledge and lives here.
"""

import re
from dataclasses import dataclass, replace

from . import case, legend, probe
from .params import CASE_FORMATS, IFACE, Params, template

# Format-check findings the case is built around. An unexcepted one blocks the case: the board is to be fixed, or
# the deviation declared in slice.yaml hardware.exceptions. An excepted one needs a response below. Every other
# finding (the core's back-side parts, holes.keepout, the advisory front_io) is the format check's, not the case's.
# zones.front_edge: a part past W + 0.3, the back of the panel face (bread-infra front-panel.md).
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
        "zones.front_edge",
        "core.led",  # the status window is over the core's LED: one moved elsewhere would show nothing
    }
)
# The USB port and plug are placed from the core's MCU and checked there, so where the case has MCU access a moved
# MCU is a case item too. That includes a Nano 2.54 nearer the -A wall: its port is where the template's is, but
# the plug has been checked only against a receptacle at the template position.
MCU_ITEM = "core.mcu"
# Excepted findings the library answers, each with its own test (bread-mechanical#22).
RESPONSES: dict = {
    "zones.front_edge": "a panel notch over the part (notches())",
    "core.led": "the status window over the board's LED (status_led())",
}
LED_TOL = 0.05  # mm and degrees: the LED's place and turn against the table's (formats.yaml core tolerance)
STATUS_CLEAR = 1.0  # mm of wall the window keeps from the USB port, the flange and the panel opening
NOTCH_CLEAR = 0.5  # mm a notch clears its part on each side and above it (front-panel.md)
# A cable-exit marker (KMLib_Mechanical:Cable_Exit_W<width>mm): no pads, not placed, its courtyard where a cable from a
# plug inside the case crosses the front edge. It has no model, so its declared height (hardware.heights) is the
# cable's top and may set its notch top on its own (bread-mechanical#27).
CABLE_EXIT = "Cable_Exit"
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
    formats: dict,
    manifest: dict,
    findings: list[dict],
    geometry: dict | None = None,
    heights: dict | None = None,
    modelled=frozenset(),
) -> tuple[Plan, dict]:
    """The board's plan and its case parts, in the slot frame. Raises NoCase or BadInput.

    geometry: the board as the format check reads it (probe.py). Given, every part of the board is checked against
    the case, and one the case would hit refuses it. heights: {ref: mm} each part stands off the board, measured
    or declared (heights.py); a part taller than the case refuses it. modelled: the parts whose height a 3D model
    gave, which alone may set a notch's top (notches())."""
    p = plan(formats, manifest, findings)
    p = replace(p, params=status_led(p.params, formats, p.core, findings, geometry))
    cut = notches(p.params, findings, geometry, heights, modelled)
    parts = case.build(p.params, notches=list(cut.values()))
    if geometry is not None:
        try:
            hits = probe.clashes(p.params, parts, geometry, heights, cut)
        except (KeyError, TypeError, ValueError) as e:
            raise BadInput(f"the board geometry is not in the shape the format check writes ({e!r})") from e
        if hits:
            raise NoCase(hits)
    parts["panel"] = _engrave(p, manifest, geometry, parts["panel"], list(cut.values()))
    return p, parts


def _engrave(p: Plan, manifest: dict, geometry: dict | None, panel, cut: list):
    """The panel with the Slice's legend engraved (legend.plan), or as it was when there is none."""
    c = case.Case(p.params)
    try:
        drawn, _ = legend.plan(c, manifest, geometry, cut)
    except legend.LegendError as e:
        raise NoCase(e.reasons) from e
    except KeyError as e:
        raise BadInput(f"the board geometry is not in the shape the format check writes ({e!r})") from e
    except (TypeError, ValueError) as e:
        raise BadInput(str(e)) from e
    return panel if drawn is None else legend.engrave(c, panel, drawn)


def status_led(params: Params, formats: dict, core_version: str, findings: list[dict], geometry: dict | None) -> Params:
    """params with the status window over the board's LED where the board excepts core.led; unchanged otherwise.
    The LED must be one the window can show (case-formats.yaml status_leds), turned and placed to face out of the -A
    edge, and its window must keep STATUS_CLEAR of wall from the USB port and its plug's cover, the flange and the
    panel opening (the bus-end boss is guarded by the board probe, which refuses an LED body there first). Raises
    NoCase with the reason where not."""
    if not any(f["level"] == "excepted" and f["item"].split(":")[0] == "core.led" for f in findings):
        return params
    if geometry is None:
        raise NoCase(["core.led: the status window needs the board geometry (--geometry) to find the LED"])
    core_led = formats["core_versions"][core_version]["led"]
    refs = core_led["ref"] if isinstance(core_led["ref"], list) else [core_led["ref"]]
    try:
        fps = [f for f in geometry["fps"] if f["ref"] in refs]
    except (KeyError, TypeError) as e:
        raise BadInput(f"the board geometry is not in the shape the format check writes ({e!r})") from e
    if not fps:
        raise NoCase([f"core.led: no {' or '.join(refs)} on the board for the status window"])
    known = CASE_FORMATS.get("status_leds") or {}
    led = next((f for f in fps if any(k in f.get("lib", "") for k in known)), fps[0])  # a listed LED first
    kind = next((k for k in known if k in led.get("lib", "")), None)
    if kind is None:
        raise NoCase(
            [
                f"core.led: {led['ref']} is {led.get('lib')}, not a side-emitting LED the status window is made for ({', '.join(known)})"
            ]
        )
    spec = known[kind]
    turn = (led["rot"] - spec["rot"] + 180) % 360 - 180
    if led["side"] != "F" or abs(turn) > LED_TOL:
        raise NoCase(
            [
                f"core.led: {led['ref']} ({kind}) is on side {led['side']} at {led['rot']:g} degrees; the window needs it on top at {spec['rot']} degrees, facing out of the -A edge"
            ]
        )
    if abs(led["y"] - spec["y"]) > LED_TOL:
        raise NoCase(
            [
                f"core.led: {led['ref']} ({kind}) is {led['y'] - spec['y']:+.2f} mm from the -A edge's place for it, where the -A wall's window cannot show it"
            ]
        )
    moved = replace(params, status_x=led["x"], status_w=spec["w"], status_z=list(spec["z"]))
    c = case.Case(moved)
    lo, hi = c.status_E - spec["w"] / 2 - STATUS_CLEAR, c.status_E + spec["w"] / 2 + STATUS_CLEAR
    blocks = [("the flange", -1e9, c.drv_E0), ("the panel opening", c.open_E0, 1e9)]
    # the USB port and its seated plug, whose cover reaches PLUG_MARGIN past the port on the outer face
    m = case.PLUG_MARGIN
    blocks += [("the USB port", e - w / 2 - m, e + w / 2 + m) for side, e, w, *_ in params.usb_ports if side == "-A"]
    hit = [name for name, b0, b1 in blocks if lo < b1 and hi > b0]
    if hit:
        raise NoCase(
            [f"core.led: the status window over {led['ref']} (E {c.status_E:.1f}) would cut into {' and '.join(hit)}"]
        )
    return moved


def notches(
    params: Params, findings: list[dict], geometry: dict | None, heights: dict | None = None, modelled=frozenset()
) -> dict:
    """{ref: (A0, A1, N_top)}: a panel notch for each part an excepted zones.front_edge finding names, over its
    courtyard's y extent and NOTCH_CLEAR to each side, from the wire slot up to NOTCH_CLEAR above the part's height,
    capped just under the roof strip (case.panel), or N_top None (the full height). Only a part whose 3D model gave a
    height (modelled) gets a top: a declaration alone could be short, and the notch's top is also where the probe
    stops checking the part. A cable-exit marker (CABLE_EXIT) is the exception: its declaration is the cable's top.
    Raises NoCase for a part the panel cannot answer."""
    refs = [
        f["item"].split(":", 1)[1]
        for f in findings
        if f["level"] == "excepted" and f["item"].startswith("zones.front_edge:")
    ]
    if not refs:
        return {}
    if geometry is None:
        raise NoCase([f"zones.front_edge:{r}: its panel notch needs the board geometry (--geometry)" for r in refs])
    try:
        bus_y = geometry["bus"]["y"]
        fps = {f["ref"]: f for f in geometry["fps"]}
    except (KeyError, TypeError) as e:
        raise BadInput(f"the board geometry is not in the shape the format check writes ({e!r})") from e
    out, reasons = {}, []
    for ref in refs:
        f = fps.get(ref)
        if f is None or not f.get("box"):
            reasons.append(f"zones.front_edge:{ref}: the board geometry has no such part to notch the panel for")
        elif f["side"] != "F":
            reasons.append(
                f"zones.front_edge:{ref}: a bottom-side part past the front edge, which the panel cannot clear"
            )
        else:
            # a model's height, or a cable marker's declared one: a real part's declaration alone could be short
            # a marker by name, and by what it is: no pads, not placed (a real part named so would not pass)
            marker = f.get("lib", "").startswith(CABLE_EXIT) and f.get("pads") == [] and f.get("placed") is False
            own = ref in modelled or marker
            h = (heights or {}).get(ref) if own else None
            n_top = None if h is None else params.board_top_N + h + NOTCH_CLEAR
            out[ref] = (f["box"][1] - bus_y - NOTCH_CLEAR, f["box"][3] - bus_y + NOTCH_CLEAR, n_top)
    if reasons:
        raise NoCase(reasons)
    return out
