# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""partspec contract for the case library: the S template case (no exceptions, nano core v1), built by
models.py from bread-infra's formats at the pinned tag in tests/data. World frame = slot frame: x = E, y = A, z = N.

Ported from slice-case/design/synth/spec.py, the checks that need no board file. The board probes (the board's own
courtyards against the case) run in each Slice's build, which has its board (bread-infra#64).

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
# USB plug envelope (see slice-case/design/synth/spec.py for sources): 12.35 x 8.9, centre 6.1 (soldered Nano) to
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

# The S template, in the slot frame (bread-infra slice-S-v0: 70 x 100, holes 5 in, bus row 3.6 / 50.0; nano core
# v1: Nano USB front face at A -49.55, E 36.73; LED at x 50.5). Typed here as the contract's own statement.
BOARD_E, BOARD_A = (9.1, 79.1), (-50.0, 50.0)
HOLES = [(14.1, -45.0), (14.1, 45.0), (74.1, -45.0), (74.1, 45.0)]
RET_A = (-56.4, 56.4)
USB = (36.73, -49.55)
STATUS_X = 50.5
A0, A1, E1 = BOARD_A[0] - 2.3, BOARD_A[1] + 2.3, BOARD_E[1] + 0.3
OPEN_E0 = BOARD_E[1] - FRONT_INSET
OPEN_A = (-45 + 4.5 + 0.3, 45 - 4.5 - 0.3)
PAN_E0 = OPEN_E0 + PAN_GAP


def _src(method, **params):
    return build123d(MODELS, method=method, **params)


def _tol(ext):
    return {"min": tuple(v - 0.05 for v in ext), "max": tuple(v + 0.05 for v in ext)}


def s_tray():
    t = Part("s-tray", _src("tray"))
    t.watertight()
    t.solid_count(1)
    t.envelope(**_tol((E1 - SEAT, (RET_A[1] + 4.5) - (RET_A[0] - 4.5), CASE_N[1] - CASE_N[0])), id="size")
    return t


def s_lid():
    l = Part("s-lid", _src("lid"))
    l.watertight()
    l.solid_count(1)
    l.envelope(**_tol((E1 - TONGUE["E_min"], A1 - A0, SPIGOT_TOP - CASE_N[0])), id="size")
    return l


def s_panel():
    pr = Part("s-panel", _src("panel"))
    pr.watertight()
    pr.solid_count(1)
    # E: strip end to the pull ridge; A: the fascia's back face, where the R5.3 corners have turned 3.3 in
    ext = (
        E1 + FAS_T + BROW - PAN_E0,
        (A1 - A0) - 2 * (R_FAR - (R_FAR**2 - (R_FAR - FAS_T) ** 2) ** 0.5),
        CASE_N[1] - CASE_N[0],
    )
    pr.envelope(**_tol(ext), id="size")
    return pr


def _assembly(bt, tag=""):
    dz = -(bt - CASE_T_NOM)
    s = Part(f"s-assembly{tag}", _src("assembly", board_t=bt))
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
            max=(BOARD_E[0] - 0.35, TONGUE["A"][1] - 0.1, TONGUE["N"][1] + dz - 0.05),
        ),
        shell=0.1,
        id="socket-tongue",
    )
    n = RET["point_N"]
    rh = EAR_HOLE / 2
    for a in RET_A:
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
            region.cylinder(d=DRIVER_D, h=E1 + 30 - DRIVER_E0, at=(DRIVER_E0 + 0.01, a, n), axis="x"),
            shell=0.5,
            id=f"driver-path@A{a}",
        )
    for e, a in HOLES:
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
    for k, a in enumerate(OPEN_A):
        sa = 1 if k else -1
        lo, hi = sorted((a + sa * 0.05, a + sa * 1.5))
        s.keep_in(
            region.box(min=(OPEN_E0 + 1, lo, ROOF_IN - 2.0), max=(E1 - 1, hi, ROOF_IN - 0.5)),
            shell=0.1,
            id=f"tower@A{a:+.1f}",
        )
    for e, a in HOLES:
        if e < sum(BOARD_E) / 2:
            sa = 1 if a > 0 else -1
            lo, hi = sorted((a + sa * 4.6, a + sa * 4.9))
            s.keep_in(
                region.box(min=(e - 1.0, lo, BOARD_TOP + 0.5), max=(e + 0.25, hi, ROOF_IN - 0.5)),
                shell=0.1,
                id=f"boss-tie@{e},{a}",
            )
    s.keep_out(
        region.box(
            min=(E1 + 0.1, OPEN_A[0] + 0.5, BOARD_TOP + 0.5), max=(E1 + FAS_T - 0.1, OPEN_A[1] - 0.5, FAS_N0 - 0.2)
        ),
        shell=0.7,
        id="wire-slot",
    )
    ue, ua = USB
    s.keep_out(
        region.box(
            min=(ue - PLUG_W / 2, A0 - 1.0, BOARD_TOP + PLUG_Z[0]), max=(ue + PLUG_W / 2, ua, BOARD_TOP + PLUG_Z[1])
        ),
        shell=2.0,
        id="usb-plug",
    )
    wa = (A0 + 0.05, A0 + WALL - 0.3)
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
    se, sn = BOARD_E[0] + STATUS_X, (BOARD_TOP + STATUS_Z[0], BOARD_TOP + STATUS_Z[1])
    s.keep_out(
        region.box(
            min=(se - STATUS_W / 2 + 0.05, A0 - 1.0, sn[0] + 0.05),
            max=(se + STATUS_W / 2 - 0.05, BOARD_A[0] + LED_FACE, sn[1] - 0.05),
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


def s_assembly():
    """A board off the nominal 1.6: the lid follows its underside (1.67, the S template's board file)."""
    return _assembly(1.67)


def s_assembly_nominal():
    """Nominal 1.6 board: change detector for the 29.6 policy thickness."""
    s = _assembly(CASE_T_NOM, "-nominal")
    s.envelope(min=(1, 1, 29.55), max=(500, 500, 29.65), id="nominal-29.6")
    return s


def s_assembly_tmax():
    """Thickest board the interface allows: still inside the slot envelope."""
    return _assembly(T_RANGE[1], "-tmax")


def _empty(name, method, **kw):
    pr = Part(name, _src(method, **kw))
    pr.empty()
    return pr


def s_probe_parts():
    """Tray vs lid moved 0.15 toward the tray, at the thinnest board in the interface range."""
    return _empty("s-probe-parts", "probe_parts", board_t=T_RANGE[0])


def s_probe_below_seat():
    return _empty("s-probe-below-seat", "probe_below_seat")


def s_panel_swept():
    """The panel at every 2 mm of its pull: inside the slot envelope and out of the ear-screw driver paths."""
    s = Part("s-panel-swept", _src("panel_swept"))
    s.keep_out(region.box(min=(-50, -100, ENV_N[1]), max=(250, 200, ENV_N[1] + 20)), shell=0.5, id="above-envelope")
    s.keep_out(region.box(min=(-50, -100, ENV_N[0] - 20), max=(250, 200, ENV_N[0])), shell=0.5, id="below-envelope")
    for a in RET_A:
        s.keep_out(
            region.cylinder(d=DRIVER_D, h=E1 + 40 - DRIVER_E0, at=(DRIVER_E0 + 0.01, a, RET["point_N"]), axis="x"),
            shell=4.0,
            id=f"driver-path@A{a}",
        )
    return s


def s_probe_panel_closed():
    """Closed, bump in its notch: no contact with the tray."""
    return _empty("s-probe-panel-closed", "probe_panel_closed")


def s_probe_panel_lid():
    """Fascia corner legs against the lid, at the thinnest board (the lid sits highest)."""
    return _empty("s-probe-panel-lid", "probe_panel_lid", board_t=T_RANGE[0])


def s_probe_panel_slide():
    """The panel without its bumps, at every 1 mm of the pull: the tongues run free in the grooves."""
    return _empty("s-probe-panel-slide", "probe_panel_slide")


def s_probe_panel_shift():
    """Panel (no bumps) moved 0.15 each way in A and N: still clear."""
    return _empty("s-probe-panel-shift", "probe_panel_shift", shift=0.15)


def s_probe_panel_locate_A():
    """Panel moved 0.4 in +A hits the tower: the grooves locate it."""
    pr = Part("s-probe-panel-locate-A", _src("probe_panel_locate", dA=0.4))
    pr.volume(min=0.01)
    return pr


def s_probe_panel_locate_N():
    """Panel moved 0.4 in +N hits the groove: located in N too."""
    pr = Part("s-probe-panel-locate-N", _src("probe_panel_locate", dN=0.4))
    pr.volume(min=0.01)
    return pr


def s_probe_detent():
    """Pulled 3.0, the +A bump presses into the groove wall: the finger deflection that holds the panel shut."""
    pr = Part("s-probe-detent", _src("probe_detent", pull=3.0))
    pr.envelope(min=(0.3, 0.45, 0.3), max=(5.0, 0.85, 2.0), id="bump-interference")
    return pr


def s_usb_plug():
    pr = Part("s-usb-plug", _src("usb_plugs"))
    pr.watertight()
    pr.solid_count(1)
    return pr


def s_probe_plug_tray():
    """The plug seated (0.02 off the outer face) does not enter the tray: arms clear the port, hooks behind the wall."""
    return _empty("s-probe-plug-tray", "probe_plug_tray")


def s_probe_plug_pulled():
    """Pulled 0.3 out, both hooks meet the inner wall face more than 0.1 past the port edge: the plug is retained."""
    pr = Part("s-probe-plug-pulled", _src("probe_plug_pulled"))
    pr.envelope(min=(10.0, 0.05, 5.0), id="both-hooks-catch")
    return pr
