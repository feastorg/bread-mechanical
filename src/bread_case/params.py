# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""The case's input numbers for a board format and core, in the slot frame.

Slot frame (slot-interface-v1.1.json "frame"): x = E away from the loaf, y = A along the pin row toward pin 1,
z = N toward the slice top face. Board frame (bread-infra spec/slice/formats.yaml): x from the bus edge, y up
from the -A edge, z above the top copper.

Inputs, one home each:
  bread-infra spec/slice/formats.yaml  the board format and its cores (passed in, read at the caller's pinned tag)
  slot-interface-v1.1.json             the slot interface (this package)
  case-formats.yaml                    what only the case owns per format: tower ids, MCU USB access (this package)
"""

import json
import math
from dataclasses import dataclass, field
from importlib import resources

import yaml

IFACE = json.loads(resources.files(__package__).joinpath("slot-interface-v1.1.json").read_text())
CASE_FORMATS = yaml.safe_load(resources.files(__package__).joinpath("case-formats.yaml").read_text())

# The Nano USB receptacle in the Arduino_Nano footprint's own frame (KiCad, y down): front face centre at
# (7.62, 41.91) from the footprint origin, plug axis +y. Same in Arduino_Nano and Arduino_Nano_Headers.
NANO_USB_LOCAL = (7.62, 41.91)


@dataclass
class Params:
    """The OpenSCAD case's -D inputs (case.scad, removed in #32), by the same names."""

    board_E: list
    board_A: list
    board_r: float
    holes: list
    ret_A: list
    usb_ports: list
    status_x: float
    env_N: list = field(default_factory=lambda: IFACE["slot_envelope_N"])
    seat_E: float = IFACE["seat"]["seat_E"]
    board_top_N: float = IFACE["slice_side_datums"]["board_top_N"]
    tongue_A: float = IFACE["bus_edge_zone"]["case_tongue"]["A"][1]
    tongue_E_min: float = IFACE["bus_edge_zone"]["case_tongue"]["E_min"]
    win_A: float = IFACE["bus_edge_zone"]["case_bus_window"]["A"][1]
    win_N: list = field(default_factory=lambda: IFACE["bus_edge_zone"]["case_bus_window"]["N"])
    win_E_max: float = IFACE["bus_edge_zone"]["case_bus_window"]["E"][1]
    ret_N: float = IFACE["retention"]["point_N"]
    ear_t: float = IFACE["retention"]["case_ear"]["thickness_E"]
    ear_hole_d: float = IFACE["retention"]["case_ear"]["hole_d"]
    board_t: float = 1.6
    status_w: float = 3.5  # status window width (case.scad STATUS_W) and height band above the board (STATUS_Z)
    status_z: list = field(default_factory=lambda: [0.27, 2.47])


def _status_window(footprint: str) -> dict:
    """The status window for the core's LED, from case-formats.yaml status_leds where it is listed (core v1's
    WS2812B-4020); case.scad's window otherwise (core v0's top-emitting WS2812-5050)."""
    for kind, spec in (CASE_FORMATS.get("status_leds") or {}).items():
        if kind in footprint:
            return {"status_w": spec["w"], "status_z": list(spec["z"])}
    return {}


def template(
    formats: dict, pattern: str, form_factor: str | None = None, core: str = "v1", board_t: float = 1.6
) -> Params:
    """The case of a board that meets `pattern` and its core exactly: no exceptions.

    formats: bread-infra's spec/slice/formats.yaml, parsed. form_factor: slice.yaml hardware.mcu.form_factor.
    core: slice.yaml hardware.core. board_t: the board's thickness (the lid follows it)."""
    if pattern not in formats["formats"] or pattern not in CASE_FORMATS["formats"]:
        raise ValueError(f"no case for pattern {pattern!r}")
    f = formats["formats"][pattern]
    sd = IFACE["slice_side_datums"]
    row_x, row_y = f["bus"]["row"]

    def E(x):
        return round(sd["pin_row_E"] - row_x + x, 3)

    def A(y):
        return round(y - row_y, 3)

    X, Y = f["board"]
    i = f["holes"]["inset"]
    holes = [[E(x), A(y)] for x in (i, X - i) for y in (i, Y - i)]
    towers = IFACE["retention"]["towers"]
    ret_A = [towers[t] for t in CASE_FORMATS["formats"][pattern]["towers"]]

    if core not in formats.get("core_versions", {}):
        raise ValueError(f"no core version {core!r} in the format table")
    led = formats["core_versions"][core]["led"]
    usb_ports = []
    acc = (CASE_FORMATS.get("mcu_access") or {}).get(form_factor)
    if acc:
        core_parts = (f.get("cores") or {}).get(form_factor)
        if not core_parts:
            raise ValueError(f"{pattern} has no {form_factor!r} core in the format table")
        mcu = core_parts["parts"]["mcu"]
        if mcu.get("side", "F") != "F":
            raise ValueError(
                f"{pattern} {form_factor}: the MCU is on side {mcu['side']}; the case has no port for that"
            )
        x, _, rot = mcu["at"]
        t = math.radians(rot)
        lx, ly = NANO_USB_LOCAL[0], -NANO_USB_LOCAL[1]  # to the board frame, y up
        ux = x + lx * math.cos(t) - ly * math.sin(t)
        dx, dy = math.sin(t), -math.cos(t)  # plug axis, local +y (down) rotated
        # a long wall within the format's rotation tolerance (core tolerance rot, default 0.1 deg)
        tol = math.sin(math.radians(core_parts.get("tolerance", {}).get("rot", 0.1)))
        if abs(dx) > tol + 1e-12:
            raise ValueError(f"{pattern} {form_factor}: MCU USB faces neither long wall (rot {rot})")
        if dy > 0:  # the plug and the status window are on -A; a +A port would have no cover
            raise ValueError(f"{pattern} {form_factor}: MCU USB faces +A; the case has its USB port on -A only")
        wall = "-A"
        e = E(ux)
        step = acc["e_round"]
        usb_ports.append(
            [
                wall,
                round(round(e / step) * step, 3),
                acc["w"],
                *(round(sd["board_top_N"] + z, 3) for z in acc["z"]),
                acc["r"],
            ]
        )

    return Params(
        board_E=[E(0), E(X)],
        board_A=[A(0), A(Y)],
        board_r=f["corner_r"],
        holes=holes,
        ret_A=ret_A,
        usb_ports=usb_ports,
        status_x=led["at"][0],
        board_t=board_t,
        **_status_window(led["footprint"]),
    )
