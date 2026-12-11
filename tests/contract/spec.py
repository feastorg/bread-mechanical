# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""partspec contract for the case library: the S and L template cases (no exceptions, nano core v1), built by
models.py from bread-infra's formats at the pinned tag in tests/data. World frame = slot frame: x = E, y = A, z = N.

Ported from the OpenSCAD case's spec.py (removed in #32), the checks that need no board file. The board probes (the board's own
courtyards against the case) run in each Slice's build, which has its board (bread-infra#64). Targets: s_* for the
S template, l_* for the L (TARGETS lists them all).

Limits and their homes:
  * slot-interface-v1.1.json: envelope N, thickness 30.0, seat_E, bus window, tongue, towers, ear hole d3.8,
    driver path d7.0, board thickness range.
  * ISO 261 via partspec.refs: M3 major d3.0. ISO 4762 M3 head dk 5.5, k 3.0 typed from the standard.
  * Insert: M3 x 5.7 x OD4.6 heat-set (CNC Kitchen / ruthex class). Vendor table: hole D3 4.0; blind hole ~1 mm
    deeper than the insert. Pocket >= 5.7 + 1.0.
  * Spigot bore: ISO 273 fine clearance hole for M3, d3.2.
  * CASE_* below mirror the library's policy so regions can be placed: change detectors, said so.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from partspec import Part, build123d, region
from partspec.refs import iso_metric_thread

HERE = Path(__file__).parent
MODELS = str(HERE / "models.py")
IFACE = json.loads((HERE.parent.parent / "src" / "bread_case" / "slot-interface-v1.1.json").read_text())
M3 = iso_metric_thread.coarse(3)
THICK_MAX = IFACE["case_max_thickness_N"]
ENV_N = IFACE["slot_envelope_N"]
SEAT = IFACE["seat"]["seat_E"]
WIN = IFACE["bus_edge_zone"]["case_bus_window"]
TONGUE = IFACE["bus_edge_zone"]["case_tongue"]
RET = IFACE["retention"]
EAR_HOLE = RET["case_ear"]["hole_d"]
T_RANGE = IFACE["slice_side_datums"]["board_thickness_range"]
BOARD_TOP = IFACE["slice_side_datums"]["board_top_N"]
DRIVER_D, DRIVER_E0 = 7.0, 11.7  # retention.driver_access
HEAD_DK, HEAD_K = 5.5, 3.0
SPIGOT_BORE = 3.2
INSERT_HOLE, INSERT_DEPTH = 4.0, 6.7
# USB plug envelope (sources: the OpenSCAD case's spec.py, in history before #32): 12.35 x 8.9, centre 6.1 (soldered Nano) to
# 14.6 (8.5 female headers) above the board top. Catalogue values, not measured on a board.
PLUG_W, PLUG_H = 12.35, 8.9
PLUG_Z = (6.1 - PLUG_H / 2, 14.6 + PLUG_H / 2)

CASE_N = (-7.7, 21.9)  # change detector
CASE_T_NOM = 1.6
ROOF_IN = CASE_N[1] - 1.6
WALL, R_FAR, FAS_T, BROW = 2.0, 5.3, 2.0, 1.5
FRONT_INSET, PAN_GAP = 11.1, 0.2
FAS_N0 = 6.0
STATUS_W, STATUS_Z, LED_FACE = 3.5, (0.27, 2.47), 0.6
INSERT_TOP = BOARD_TOP + 1.0
SPIGOT_TOP = BOARD_TOP + 0.4
STATUS_X = 50.5  # core v1 LED, the same on every template


@dataclass(frozen=True)
class Template:
    """A template board in the slot frame, typed here as the contract's own statement."""

    key: str
    pattern: str
    board_E: tuple
    board_A: tuple
    holes: tuple
    ret_A: tuple
    usb: tuple  # Nano USB front face (E, A)

    @property
    def A0(self):
        return self.board_A[0] - 2.3

    @property
    def A1(self):
        return self.board_A[1] + 2.3

    @property
    def E1(self):
        return self.board_E[1] + 0.3

    @property
    def open_E0(self):
        return self.board_E[1] - FRONT_INSET

    @property
    def open_A(self):
        far = [a for e, a in self.holes if e > sum(self.board_E) / 2]
        return (min(far) + 4.5 + 0.3, max(far) - 4.5 - 0.3)

    @property
    def pan_E0(self):
        return self.open_E0 + PAN_GAP


# bread-infra slice-S-v0: 70 x 100; slice-L-v0: 100 x 145. Holes 5 in, bus row 3.6 from the bus edge and 50.0 up
# from the -A edge on both; towers T1 T2 (S) and T1 T3 (L); nano core v1: Nano USB front face at A -49.55, E 36.73.
TEMPLATES = (
    Template(
        "s", "slice-S-v0", (9.1, 79.1), (-50.0, 50.0),
        ((14.1, -45.0), (14.1, 45.0), (74.1, -45.0), (74.1, 45.0)), (-56.4, 56.4), (36.73, -49.55),
    ),
    Template(
        "l", "slice-L-v0", (9.1, 109.1), (-50.0, 95.0),
        ((14.1, -45.0), (14.1, 90.0), (104.1, -45.0), (104.1, 90.0)), (-56.4, 101.4), (36.73, -49.55),
    ),
)  # fmt: skip


def _src(t, method, **params):
    return build123d(MODELS, method=method, pattern=t.pattern, **params)


def _tol(ext):
    return {"min": tuple(v - 0.05 for v in ext), "max": tuple(v + 0.05 for v in ext)}


def tray(t):
    p = Part(f"{t.key}-tray", _src(t, "tray"))
    p.watertight()
    p.solid_count(1)
    p.envelope(**_tol((t.E1 - SEAT, (t.ret_A[1] + 4.5) - (t.ret_A[0] - 4.5), CASE_N[1] - CASE_N[0])), id="size")
    return p


def lid(t):
    p = Part(f"{t.key}-lid", _src(t, "lid"))
    p.watertight()
    p.solid_count(1)
    p.envelope(**_tol((t.E1 - TONGUE["E_min"], t.A1 - t.A0, SPIGOT_TOP - CASE_N[0])), id="size")
    return p


def panel(t):
    p = Part(f"{t.key}-panel", _src(t, "panel"))
    p.watertight()
    p.solid_count(1)
    # E: strip end to the pull ridge; A: the fascia's back face, where the R5.3 corners have turned 3.3 in
    ext = (
        t.E1 + FAS_T + BROW - t.pan_E0,
        (t.A1 - t.A0) - 2 * (R_FAR - (R_FAR**2 - (R_FAR - FAS_T) ** 2) ** 0.5),
        CASE_N[1] - CASE_N[0],
    )
    p.envelope(**_tol(ext), id="size")
    return p


def _assembly(t, bt, tag=""):
    dz = -(bt - CASE_T_NOM)
    s = Part(f"{t.key}-assembly{tag}", _src(t, "assembly", board_t=bt))
    s.solid_count(3)
    s.envelope(max=(500, 500, THICK_MAX), id="thickness-N")
    s.keep_out(region.box(min=(-50, -100, ENV_N[1]), max=(200, 200, ENV_N[1] + 20)), shell=0.5, id="above-envelope")
    s.keep_out(region.box(min=(-50, -100, ENV_N[0] - 20), max=(200, 200, ENV_N[0])), shell=0.5, id="below-envelope")
    s.keep_out(
        region.box(min=(WIN["E"][0], WIN["A"][0], WIN["N"][0]), max=(WIN["E"][1], WIN["A"][1], WIN["N"][1])),
        shell=0.5,
        id="bus-window-empty",
    )
    s.keep_in(
        region.box(
            min=(TONGUE["E_min"] + 0.05, TONGUE["A"][0] + 0.1, CASE_N[0] + dz + 0.5),
            max=(t.board_E[0] - 0.35, TONGUE["A"][1] - 0.1, TONGUE["N"][1] + dz - 0.05),
        ),
        shell=0.1,
        id="socket-tongue",
    )
    n = RET["point_N"]
    rh = EAR_HOLE / 2
    for a in t.ret_A:
        s.keep_out(
            region.cylinder(d=EAR_HOLE - 0.1, h=7.0, at=(SEAT - 1.0, a, n), axis="x"), shell=0.6, id=f"ear-hole@A{a}"
        )
        for k, (al, ah, nl, nh) in enumerate(
            (
                (rh + 0.05, rh + 0.7, -0.3, 0.3),
                (-rh - 0.7, -rh - 0.05, -0.3, 0.3),
                (-0.3, 0.3, rh + 0.05, rh + 0.7),
                (-0.3, 0.3, -rh * 1.414 - 0.7, -rh * 1.414 - 0.05),
            )
        ):
            s.keep_in(
                region.box(min=(SEAT + 0.3, a + al, n + nl), max=(SEAT + 4.7, a + ah, n + nh)),
                shell=0.1,
                id=f"ear-hole-wall{k}@A{a}",
            )
        s.keep_out(
            region.box(min=(SEAT - 1.0, a - 4.0, n - 4.0), max=(SEAT - 0.02, a + 4.0, n + 4.0)),
            shell=0.05,
            id=f"pad-face-not-below-seat@A{a}",
        )
        s.keep_in(
            region.box(min=(SEAT + 0.02, a + 2.5, n - 1.0), max=(SEAT + 0.28, a + 4.0, n + 1.0)),
            shell=0.05,
            id=f"pad-face-at-seat@A{a}",
        )
        s.keep_out(
            region.cylinder(d=DRIVER_D, h=t.E1 + 30 - DRIVER_E0, at=(DRIVER_E0 + 0.01, a, n), axis="x"),
            shell=0.5,
            id=f"driver-path@A{a}",
        )
    for e, a in t.holes:
        s.keep_out(
            region.cylinder(d=INSERT_HOLE - 0.1, h=INSERT_DEPTH - 0.05, at=(e, a, INSERT_TOP), axis="z"),
            shell=0.6,
            id=f"insert-pocket@{e},{a}",
        )
        s.keep_in(
            region.box(
                min=(e + INSERT_HOLE / 2 + 0.05, a - 0.5, INSERT_TOP + 0.2),
                max=(e + 4.4, a + 0.5, INSERT_TOP + INSERT_DEPTH - 0.2),
            ),
            shell=0.1,
            id=f"insert-wall-2.4@{e},{a}",
        )
        s.keep_out(
            region.cylinder(
                d=M3.nominal + 0.15, h=INSERT_TOP - CASE_N[0] - dz + 1.0, at=(e, a, CASE_N[0] + dz - 0.5), axis="z"
            ),
            shell=0.6,
            id=f"screw-clear@{e},{a}",
        )
        s.keep_out(
            region.cylinder(d=HEAD_DK, h=HEAD_K + 0.5, at=(e, a, CASE_N[0] + dz - 0.5), axis="z"),
            shell=0.6,
            id=f"head-counterbore@{e},{a}",
        )
        s.keep_in(
            region.box(
                min=(e + SPIGOT_BORE / 2 + 0.05, a - 0.3, BOARD_TOP - bt + 0.1),
                max=(e + 2.3, a + 0.3, SPIGOT_TOP + dz - 0.1),
            ),
            shell=0.1,
            id=f"spigot@{e},{a}",
        )
    for k, a in enumerate(t.open_A):
        sa = 1 if k else -1
        lo, hi = sorted((a + sa * 0.05, a + sa * 1.5))
        s.keep_in(
            region.box(min=(t.open_E0 + 1, lo, ROOF_IN - 2.0), max=(t.E1 - 1, hi, ROOF_IN - 0.5)),
            shell=0.1,
            id=f"tower@A{a:+.1f}",
        )
    for e, a in t.holes:
        if e < sum(t.board_E) / 2:
            sa = 1 if a > 0 else -1
            lo, hi = sorted((a + sa * 4.6, a + sa * 4.9))
            s.keep_in(
                region.box(min=(e - 1.0, lo, BOARD_TOP + 0.5), max=(e + 0.25, hi, ROOF_IN - 0.5)),
                shell=0.1,
                id=f"boss-tie@{e},{a}",
            )
    s.keep_out(
        region.box(
            min=(t.E1 + 0.1, t.open_A[0] + 0.5, BOARD_TOP + 0.5),
            max=(t.E1 + FAS_T - 0.1, t.open_A[1] - 0.5, FAS_N0 - 0.2),
        ),
        shell=0.7,
        id="wire-slot",
    )
    ue, ua = t.usb
    s.keep_out(
        region.box(
            min=(ue - PLUG_W / 2, t.A0 - 1.0, BOARD_TOP + PLUG_Z[0]), max=(ue + PLUG_W / 2, ua, BOARD_TOP + PLUG_Z[1])
        ),
        shell=2.0,
        id="usb-plug",
    )
    wa = (t.A0 + 0.05, t.A0 + WALL - 0.3)
    for k, (el, eh) in enumerate(((-PLUG_W / 2 - 1.5, -PLUG_W / 2 - 0.8), (PLUG_W / 2 + 0.8, PLUG_W / 2 + 1.5))):
        s.keep_in(
            region.box(
                min=(ue + el, wa[0], BOARD_TOP + PLUG_Z[0] + 1.0), max=(ue + eh, wa[1], BOARD_TOP + PLUG_Z[1] - 1.0)
            ),
            shell=0.1,
            id=f"usb-port-side{k}",
        )
    s.keep_in(
        region.box(
            min=(ue - PLUG_W / 2, wa[0], BOARD_TOP + PLUG_Z[1] + 0.8), max=(ue + PLUG_W / 2, wa[1], ROOF_IN - 0.2)
        ),
        shell=0.1,
        id="usb-port-top",
    )
    se, sn = t.board_E[0] + STATUS_X, (BOARD_TOP + STATUS_Z[0], BOARD_TOP + STATUS_Z[1])
    s.keep_out(
        region.box(
            min=(se - STATUS_W / 2 + 0.05, t.A0 - 1.0, sn[0] + 0.05),
            max=(se + STATUS_W / 2 - 0.05, t.board_A[0] + LED_FACE, sn[1] - 0.05),
        ),
        shell=0.5,
        id="status-light-path",
    )
    for k, (el, eh, nl, nh) in enumerate(
        (
            (-STATUS_W / 2 - 1.0, -STATUS_W / 2 - 0.5, sn[0], sn[1]),
            (STATUS_W / 2 + 0.5, STATUS_W / 2 + 1.0, sn[0], sn[1]),
            (-STATUS_W / 2, STATUS_W / 2, sn[1] + 0.5, sn[1] + 1.0),
            (-STATUS_W / 2, STATUS_W / 2, sn[0] - 1.0, sn[0] - 0.5),
        )
    ):
        s.keep_in(
            region.box(min=(se + el, wa[0], nl), max=(se + eh, wa[1], nh)), shell=0.1, id=f"status-window-wall{k}"
        )
    return s


def assembly(t):
    """A board off the nominal 1.6: the lid follows its underside (1.67, the S template's board file)."""
    return _assembly(t, 1.67)


def assembly_nominal(t):
    """Nominal 1.6 board: change detector for the 29.6 policy thickness."""
    s = _assembly(t, CASE_T_NOM, "-nominal")
    s.envelope(min=(1, 1, 29.55), max=(500, 500, 29.65), id="nominal-29.6")
    return s


def assembly_tmax(t):
    """Thickest board the interface allows: still inside the slot envelope."""
    return _assembly(t, T_RANGE[1], "-tmax")


def _empty(t, name, method, **kw):
    p = Part(f"{t.key}-{name}", _src(t, method, **kw))
    p.empty()
    return p


def probe_parts(t):
    """Tray vs lid moved 0.15 toward the tray, at the thinnest board in the interface range."""
    return _empty(t, "probe-parts", "probe_parts", board_t=T_RANGE[0])


def probe_below_seat(t):
    return _empty(t, "probe-below-seat", "probe_below_seat")


def panel_swept(t):
    """The panel at every 2 mm of its pull: inside the slot envelope and out of the ear-screw driver paths."""
    s = Part(f"{t.key}-panel-swept", _src(t, "panel_swept"))
    s.keep_out(region.box(min=(-50, -100, ENV_N[1]), max=(250, 200, ENV_N[1] + 20)), shell=0.5, id="above-envelope")
    s.keep_out(region.box(min=(-50, -100, ENV_N[0] - 20), max=(250, 200, ENV_N[0])), shell=0.5, id="below-envelope")
    for a in t.ret_A:
        s.keep_out(
            region.cylinder(d=DRIVER_D, h=t.E1 + 40 - DRIVER_E0, at=(DRIVER_E0 + 0.01, a, RET["point_N"]), axis="x"),
            shell=4.0,
            id=f"driver-path@A{a}",
        )
    return s


def probe_panel_closed(t):
    """Closed, bump in its notch: no contact with the tray."""
    return _empty(t, "probe-panel-closed", "probe_panel_closed")


def probe_panel_lid(t):
    """Fascia corner legs against the lid, at the thinnest board (the lid sits highest)."""
    return _empty(t, "probe-panel-lid", "probe_panel_lid", board_t=T_RANGE[0])


def probe_panel_slide(t):
    """The panel without its bumps, at every 1 mm of the pull: the tongues run free in the grooves."""
    return _empty(t, "probe-panel-slide", "probe_panel_slide")


def probe_panel_shift(t):
    """Panel (no bumps) moved 0.15 each way in A and N: still clear."""
    return _empty(t, "probe-panel-shift", "probe_panel_shift", shift=0.15)


def probe_panel_locate_A(t):
    """Panel moved 0.4 in +A hits the tower: the grooves locate it."""
    p = Part(f"{t.key}-probe-panel-locate-A", _src(t, "probe_panel_locate", dA=0.4))
    p.volume(min=0.01)
    return p


def probe_panel_locate_N(t):
    """Panel moved 0.4 in +N hits the groove: located in N too."""
    p = Part(f"{t.key}-probe-panel-locate-N", _src(t, "probe_panel_locate", dN=0.4))
    p.volume(min=0.01)
    return p


def probe_detent(t):
    """Pulled 3.0, the +A bump presses into the groove wall: the finger deflection that holds the panel shut."""
    p = Part(f"{t.key}-probe-detent", _src(t, "probe_detent", pull=3.0))
    p.envelope(min=(0.3, 0.45, 0.3), max=(5.0, 0.85, 2.0), id="bump-interference")
    return p


def usb_plug(t):
    p = Part(f"{t.key}-usb-plug", _src(t, "usb_plugs"))
    p.watertight()
    p.solid_count(1)
    return p


def probe_plug_tray(t):
    """The plug seated (0.02 off the outer face) does not enter the tray: arms clear the port, hooks behind the wall."""
    return _empty(t, "probe-plug-tray", "probe_plug_tray")


def probe_plug_pulled(t):
    """Pulled 0.3 out, both hooks meet the inner wall face more than 0.1 past the port edge: the plug is retained."""
    p = Part(f"{t.key}-probe-plug-pulled", _src(t, "probe_plug_pulled"))
    p.envelope(min=(10.0, 0.05, 5.0), id="both-hooks-catch")
    return p


CHECKS = (
    tray, lid, panel, assembly, assembly_nominal, assembly_tmax, probe_parts, probe_below_seat, panel_swept,
    probe_panel_closed, probe_panel_lid, probe_panel_slide, probe_panel_shift, probe_panel_locate_A,
    probe_panel_locate_N, probe_detent, usb_plug, probe_plug_tray, probe_plug_pulled,
)  # fmt: skip
TARGETS = []
for _t in TEMPLATES:
    for _c in CHECKS:
        _name = f"{_t.key}_{_c.__name__}"
        globals()[_name] = lambda c=_c, t=_t: c(t)
        TARGETS.append(_name)
