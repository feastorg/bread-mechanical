# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""Slice case: one-sided clamshell (tray + lid) with a sliding front panel, in the slot frame (params.py).

TRAY  = THT-side shell: roof, walls, bus wall with the guide window, full-height end flanges with the retention
        ears, 4 insert bosses (bus pair tied to the walls, far pair inside two corner towers). The roof is open
        over the terminal zone between the towers. Prints roof-down.
LID   = SMT-side plate: 4 bosses with locating spigots, socket tongue, screw counterbores. Prints outer face down.
PANEL = roof strip with V tongues that slide in the tower grooves, a spring-finger detent, and the front fascia.
        Prints roof strip down.
The tray references the board TOP face (the socket's datum). The lid clamps the board from below and floats with
board thickness. 4 x M3x10 go in from the lid face, into heat-set inserts.

A port of the OpenSCAD case (case.scad and panel.scad, removed in #32): the names and numbers are theirs.
"""

import math
from dataclasses import dataclass

from build123d import (
    Align,
    Axis,
    Box,
    Circle,
    Cylinder,
    Kind,
    Location,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    Sphere,
    extrude,
    loft,
    make_hull,
    mirror,
    offset,
    scale,
)

from .params import Params

# ---- policy (case-owned) ---------------------------------------------------------------------------------------
CASE_N = (-7.7, 21.9)  # nominal 29.6 thick with a 1.6 board; a 1.8 board moves the lid to -7.9
BOARD_T_NOM = 1.6
WALL = 2.0
ROOF_T = 1.6
FLOOR_T = 1.6
BOARD_CLEAR = 0.3
BOSS_D = 9.0  # 2.5 wall around a d4.0 insert hole; inside the d10.5 hole courtyard
INSERT_HOLE_D = 4.0  # M3 x 5.7 x OD4.6 heat-set insert: vendor hole D3 4.0
INSERT_DEPTH = 6.7  # insert 5.7 + 1.0
RELIEF_D = 3.2
SCREW_CLEAR_D = 3.4
HEAD_D = 6.0  # ISO 4762 M3 dk 5.5 + 0.5
HEAD_DEPTH = 3.2  # k 3.0 + 0.2
SPIGOT_D = 4.7  # in the board's d5.0 hole
SPIGOT_BORE_D = 3.2  # ISO 273 fine clearance for M3
SPIGOT_ABOVE = 0.4
SPIGOT_RECESS = 1.0
RIM_GAP = 0.4
WIN_CLEAR = 0.1
BED_CHAMFER = 0.4
EPS = 0.01
PAD_D = 9.0  # slot-interface retention ear pad
R_FAR = 5.3  # far plan corners: board R5 + board_clear
R_BUS = 1.0  # bus-end plan corners
C_ROOF = 1.0
C_PART = 1.0
C_LID = 0.8
TIE_GAP = 0.2
R_EAR = 1.5
R_FLANGE = 3.0
FRONT_INSET = 11.1
OPEN_CLEAR = 0.3
TOWER_GAP = 0.3
FAS_T = 2.0
PAN_GAP = 0.2
# panel
FINGER_T, FINGER_L, FINGER_SLOT = 1.5, 10.0, 0.8
BUMP = 0.7
BUMP_AX = (1.0, 1.0, 0.45)
FAS_N0 = 6.0  # fascia lower edge between the towers: the wire slot below
BROW = (1.5, 1.0)  # pull ridge: +E projection, N height
# USB plug (separate part, -A ports): a cover on the outer wall face plus two snap arms through the port at its E
# edges, clear of a Nano receptacle that sits inside the port
PLUG_GAP = 0.15  # arm to port edge
PLUG_FL = 1.2  # cover thickness
PLUG_MARGIN = 1.5  # cover past the port edge
ARM_T = 0.7  # snap arm thickness along E; flexes toward the port centre
ARM_H = 6.0  # snap arm length along N
PLUG_LIP = 0.4  # hook: overlaps the inner wall face by PLUG_LIP - PLUG_GAP


@dataclass
class Case:
    """Derived geometry numbers (case.scad's 'derived' block)."""

    p: Params

    def __post_init__(self):
        p = self.p
        self.lid_dz = -(p.board_t - BOARD_T_NOM)
        self.board_bot_nom = p.board_top_N - BOARD_T_NOM
        self.case_E0 = p.seat_E + 0.3  # face_gap
        self.bus_wall_in = p.board_E[0] - BOARD_CLEAR
        self.case_E1 = p.board_E[1] + BOARD_CLEAR
        self.fas_E1 = self.case_E1 + FAS_T
        self.case_A = (p.board_A[0] - BOARD_CLEAR - WALL, p.board_A[1] + BOARD_CLEAR + WALL)
        self.roof_in = CASE_N[1] - ROOF_T
        self.floor_in = CASE_N[0] + FLOOR_T
        self.rim_N = self.floor_in + RIM_GAP
        self.spigot_top = p.board_top_N + SPIGOT_ABOVE
        self.insert_top = p.board_top_N + SPIGOT_RECESS
        self.drv_E0 = p.seat_E + p.ear_t
        self.mid_E = sum(p.board_E) / 2
        far = [h for h in p.holes if h[0] > self.mid_E]
        self.open_E0 = p.board_E[1] - FRONT_INSET
        self.open_A = (
            min(h[1] for h in far) + BOSS_D / 2 + OPEN_CLEAR,
            max(h[1] for h in far) - BOSS_D / 2 - OPEN_CLEAR,
        )
        self.status_E = p.board_E[0] + p.status_x
        self.status_N = (p.board_top_N + p.status_z[0], p.board_top_N + p.status_z[1])
        self.status_w = p.status_w
        # panel tongue
        self.pN0, self.pN1 = self.roof_in, CASE_N[1]
        self.pNm = (self.pN0 + self.pN1) / 2
        self.pv = ROOF_T / 2
        self.pan_E0 = self.open_E0 + PAN_GAP
        self.travel = self.case_E1 - self.pan_E0
        self.bump_E = self.pan_E0 + 2.0

    def pA(self, s):
        return self.open_A[1] - PAN_GAP if s > 0 else self.open_A[0] + PAN_GAP

    def apexA(self, s):
        return self.pA(s) + s * self.pv


# ---- primitives --------------------------------------------------------------------------------------------------
def box(E, A, N):
    return Pos(E[0], A[0], N[0]) * Box(E[1] - E[0], A[1] - A[0], N[1] - N[0], align=Align.MIN)


def zcyl(e, a, n0, n1, d):
    return Pos(e, a, n0) * Cylinder(d / 2, n1 - n0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def xcyl(e0, e1, a, n, d):
    return Location((e0, a, n), (0, 90, 0)) * Cylinder(d / 2, e1 - e0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def along_E(e0, e1, face):
    """A face drawn in (A, N) extruded along E from e0 to e1."""
    pl = Plane(origin=(e0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    return extrude(pl * face, e1 - e0, dir=(1, 0, 0))  # explicit: a clockwise profile's normal points -E


def rect2(x0, y0, x1, y1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(x1 - x0, y1 - y0)


def circle_at(x, y, r):
    return Pos(x, y) * Circle(r)


def hull(*faces):
    return make_hull([e for f in faces for e in f.edges()])


def xtear(e0, e1, a, n, d):
    """Hole along E, 45 deg teardrop point toward -N (up when the tray prints roof-down)."""
    pl = Plane(origin=(e0, a, n), x_dir=(0, 0, -1), z_dir=(1, 0, 0))  # local x = -N, y = A
    tip = d / 2 * math.sqrt(2)
    f = hull(Circle(d / 2), rect2(tip - 0.02, -0.01, tip, 0.01))
    return extrude(pl * f, e1 - e0, dir=(1, 0, 0))


def ellipsoid(c, ax):
    return Pos(*c) * scale(Sphere(1), by=ax)


# ---- outline -----------------------------------------------------------------------------------------------------
def plan2d(c: Case):
    """Plan (E, A) of the whole closed case, fascia included: one rounded rectangle, far corners R_FAR."""
    a0, a1 = c.case_A
    return hull(
        *(circle_at(c.fas_E1 - R_FAR, a, R_FAR) for a in (a0 + R_FAR, a1 - R_FAR)),
        *(circle_at(c.case_E0 + R_BUS, a, R_BUS) for a in (a0 + R_BUS, a1 - R_BUS)),
    )


CHAMFER_SHORT = 0.001


def _frustum(plan, z_full, z_in, c):
    """45 deg chamfer band: the plan at z_full, ruled to the plan offset c inward at z_in."""
    inner = offset(plan, -(c - CHAMFER_SHORT), kind=Kind.ARC)
    return loft([Plane.XY.offset(z_full) * plan, Plane.XY.offset(z_in) * inner], ruled=True)


def shell(c: Case, n0, n1, c0, c1, e0, e1):
    """The plan as a prism n0..n1 with 45 deg chamfers c0 (at n0) and c1 (at n1), cut to E e0..e1."""
    plan = plan2d(c)
    parts = [extrude(Plane.XY.offset(n0 + c0) * plan, n1 - n0 - c0 - c1)]
    # A chamfer as wide as a corner radius (C_PART and C_ROOF on R_BUS) shrinks that corner to a point. OCCT
    # builds that as a valid solid but the wrong one (the tray comes out 10.7 mm3 off), so the chamfer stops
    # CHAMFER_SHORT short of its width, leaving a 0.001 radius there.
    if c0:
        parts.append(_frustum(plan, n0 + c0, n0, c0))
    if c1:
        parts.append(_frustum(plan, n1 - c1, n1, c1))
    s = parts[0]
    for q in parts[1:]:
        s = s + q
    return s & box((e0, e1), (-500, 500), (n0 - 1, n1 + 1))


def cavity2d(c: Case):
    """Inside of the tray: board outline + board_clear, open at the far end between the towers."""
    p = c.p
    r = p.board_r + BOARD_CLEAR
    (e0, e1), (a0, a1) = p.board_E, p.board_A
    rr = hull(*(circle_at(e, a, r) for e in (e0 + p.board_r, e1 - p.board_r) for a in (a0 + p.board_r, a1 - p.board_r)))
    f = rr + rect2(c.open_E0, c.open_A[0], c.fas_E1 + 5, c.open_A[1])
    # the corner arcs are tangent to the far cut plane (case_E1): run the cavity straight out from 1.0 before it,
    # or the corner below the towers ends in a knife edge
    de = r - 1.0
    da = math.sqrt(r * r - de * de)
    f += rect2(c.case_E1 - 1.0, a0 + p.board_r - da, c.fas_E1 + 5, a1 - p.board_r + da)
    return f


def cavity3d(c: Case):
    p = c.p
    cav = extrude(Plane.XY.offset(c.rim_N - 1) * cavity2d(c), c.roof_in - c.rim_N + 1)
    for e, a in p.holes:
        if e < c.mid_E:  # tie each bus-end boss to its wall corner over the hole's corner quadrant
            a_lo = a - 0.3 if a > 0 else a - 20
            cav -= box((e - 20, e + 0.3), (a_lo, a_lo + 20.3), (p.board_top_N + TIE_GAP, c.roof_in + 1))
    towers = rect2(c.open_E0, -500, c.fas_E1 + 10, 500) - rect2(
        c.open_E0 - 1, c.open_A[0] - EPS, c.fas_E1 + 12, c.open_A[1] + EPS
    )
    cav -= extrude(Plane.XY.offset(p.board_top_N + TOWER_GAP) * towers, c.roof_in - p.board_top_N + 1)
    return cav


# ---- panel tongue and detent, shared by the tray grooves and the panel (s = -1 / +1: the -A / +A tower) ----------
def tongue2d(c: Case, s):
    pA, ap = c.pA(s), c.apexA(s)
    return Polygon((pA - s * 3, c.pN0), (pA, c.pN0), (ap, c.pNm), (pA, c.pN1), (pA - s * 3, c.pN1), align=None)


def bump3d(c: Case, s, g=0.0):
    return ellipsoid(
        (c.bump_E, c.apexA(s) - s * BUMP_AX[1], c.pNm), (BUMP_AX[0] + g, BUMP_AX[1] + BUMP + g, BUMP_AX[2] + g)
    )


def groove(c: Case, s):
    lo = c.open_A[1] - 0.1 if s > 0 else c.open_A[0] - 10 + 0.1
    v = offset(tongue2d(c, s), PAN_GAP, kind=Kind.INTERSECTION) & rect2(lo, c.pN0 - 5, lo + 10, c.pN0 + 5)
    return along_E(c.open_E0 - 0.3, c.case_E1 + 1, v) + bump3d(c, s, 0.1 + PAN_GAP)


def usb_port(c: Case, port):
    side, e, w, n0, n1, r = port
    a0 = c.case_A[0] - 1 if side == "-A" else c.case_A[1] - WALL - 1
    pl = Plane(origin=(e, a0, (n0 + n1) / 2), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    return extrude(pl * RectangleRounded(w, n1 - n0, r), WALL + 2)


def status_window(c: Case):
    return box(
        (c.status_E - c.status_w / 2, c.status_E + c.status_w / 2),
        (c.case_A[0] - 1, c.case_A[0] + WALL + 1),
        c.status_N,
    )


def flange(c: Case, a):
    """Full-height end flange with the ear, on the side of a."""
    aa, r = abs(a), PAD_D / 2
    A1 = c.case_A[1] if a > 0 else -c.case_A[0]
    N0, N1 = CASE_N
    lo = Pos(0, N0) * offset(rect2(A1 + 0.2 + R_FLANGE, R_FLANGE, aa + r - R_FLANGE, N1 - N0 - 4 - R_FLANGE), R_FLANGE)
    f2d = hull(
        lo,
        rect2(A1 + 0.2, N1 - 4, aa + r, N1 - C_ROOF),
        rect2(A1 + 0.2, N1 - C_ROOF, aa + r - C_ROOF, N1),
        rect2(A1 - WALL, c.rim_N, A1 + 0.2, N1),
    )
    body = along_E(c.case_E0, c.drv_E0, f2d)
    plan = hull(
        rect2(c.case_E0 - 1, 0, c.drv_E0, 1),
        *(circle_at(e, aa + r - R_EAR, R_EAR) for e in (c.case_E0 + R_EAR, c.drv_E0 - R_EAR)),
    )
    body &= extrude(Plane.XY.offset(N0 - 1) * plan, N1 - N0 + 2)
    return body if a > 0 else mirror(body, Plane.XZ)


# ---- parts -------------------------------------------------------------------------------------------------------
def tray(p: Params):
    c = Case(p)
    t = shell(c, c.rim_N, CASE_N[1], C_PART, C_ROOF, c.case_E0, c.case_E1) - cavity3d(c)
    for e, a in p.holes:
        t += zcyl(e, a, p.board_top_N, c.roof_in + EPS, BOSS_D)
    for a in p.ret_A:
        # fuse(), not +: the flange's bus-end face is coplanar with the shell's, and Part's + there leaves the
        # shell's chamfer seams bounded by one face (not manifold); fuse() does not
        t = t.fuse(flange(c, a))
        t += xcyl(p.seat_E, c.case_E0 + EPS, a, p.ret_N, PAD_D)
    t -= box(
        (c.case_E0 - 1, p.win_E_max), (-p.win_A - WIN_CLEAR, p.win_A + WIN_CLEAR), (c.rim_N - 1, p.win_N[1] + WIN_CLEAR)
    )
    t -= box((c.case_E0 - 1, c.case_E1 + 1), (c.case_A[0] - 0.2, c.case_A[1] + 0.2), (CASE_N[0] - 1, c.rim_N))
    for a in p.ret_A:
        t -= xtear(p.seat_E - 1, c.drv_E0 + 1, a, p.ret_N, p.ear_hole_d)
    for e, a in p.holes:
        t -= zcyl(e, a, p.board_top_N - 1, c.insert_top, SPIGOT_D + 0.3)
        t -= zcyl(e, a, c.insert_top - EPS, c.insert_top + INSERT_DEPTH, INSERT_HOLE_D)
        t -= zcyl(e, a, c.insert_top + INSERT_DEPTH - EPS, c.insert_top + INSERT_DEPTH + 4, RELIEF_D)
    t -= box((c.open_E0, c.case_E1 + 1), c.open_A, (c.roof_in - 1, CASE_N[1] + 1))
    for s in (-1, 1):
        t -= groove(c, s)
    for port in p.usb_ports:
        t -= usb_port(c, port)
    t -= status_window(c)
    return t


def lid(p: Params):
    c = Case(p)
    tz = p.board_top_N
    l = shell(c, CASE_N[0], c.floor_in, C_LID, 0, c.case_E0, c.case_E1)
    for e, a in p.holes:
        l += zcyl(e, a, CASE_N[0], c.board_bot_nom, BOSS_D)
        l += zcyl(e, a, c.board_bot_nom - EPS, c.spigot_top, SPIGOT_D)
    tongue = box((p.tongue_E_min, c.bus_wall_in), (-p.tongue_A, p.tongue_A), (CASE_N[0], tz))
    l += tongue.chamfer(BED_CHAMFER, None, tongue.edges().group_by(Axis.Z)[0])  # bed face: elephant's foot relief
    for e, a in p.holes:
        l -= zcyl(e, a, CASE_N[0] - 1, c.board_bot_nom, SCREW_CLEAR_D)
        l -= zcyl(e, a, c.board_bot_nom - EPS, c.spigot_top + 1, SPIGOT_BORE_D)
        l -= zcyl(e, a, CASE_N[0] - 1, CASE_N[0] + HEAD_DEPTH, HEAD_D)
    return Pos(0, 0, c.lid_dz) * l


def panel(p: Params, out=0.0, with_bump=True, notches=()):
    """The panel, with no legend. Pulled out `out` along +E.

    notches: (A0, A1, N_top) each, an opening through the face from below it up to N_top, or the full height with
    N_top None; either stops 0.01 under the roof strip, so the pull ridge above is never cut. For a part that
    passes the face."""
    c = Case(p)
    s0 = shell(c, CASE_N[0], CASE_N[1], C_LID, C_ROOF, c.pan_E0 - 1, c.fas_E1)
    mask = rect2(c.pA(-1) + 1, c.pN0, c.pA(1) - 1, c.pN1 + 0.7)
    for s in (-1, 1):  # the upper flank runs on past the top, so the shell's top face crosses it
        pA = c.pA(s)
        mask += Polygon(
            (pA - s * 3, c.pN0),
            (pA, c.pN0),
            (c.apexA(s), c.pNm),
            (pA - s * 0.7, c.pN1 + 0.7),
            (pA - s * 3, c.pN1 + 0.7),
            align=None,
        )
    fascia = box((c.case_E1, c.fas_E1 + 1), (-500, 500), (CASE_N[0] - 1, CASE_N[1] + 1)) - box(
        (c.case_E1 - 1, c.fas_E1 + 2), c.open_A, (CASE_N[0] - 2, FAS_N0)
    )
    b = s0 & (along_E(c.pan_E0, c.case_E1 + 0.5, mask) + fascia)
    if with_bump:
        for s in (-1, 1):
            b += bump3d(c, s)
    b += box((c.fas_E1 - EPS, c.fas_E1 + BROW[0]), (c.open_A[0] + 2, c.open_A[1] - 2), (CASE_N[1] - BROW[1], CASE_N[1]))
    for s in (-1, 1):
        f0 = c.pA(s) - s * FINGER_T
        f1 = f0 - s * FINGER_SLOT
        lo, hi = min(f0, f1), max(f0, f1)
        end = c.pan_E0 + FINGER_L - FINGER_SLOT / 2
        b -= box((c.pan_E0 - 1, end), (lo, hi), (c.pN0 - 1, c.pN1 + 1))
        b -= zcyl(end, (f0 + f1) / 2, c.pN0 - 1, c.pN1 + 1, FINGER_SLOT)
    for a0, a1, n_top in notches:  # panel.scad's panel_notches
        top = c.roof_in - 0.01 if n_top is None else min(n_top, c.roof_in - 0.01)
        b -= box((c.case_E1 - 1, c.fas_E1 + BROW[0] + 1), (a0, a1), (CASE_N[0] - 1, top))
    return Pos(out, 0, 0) * b


def usb_plug(p: Params, port):
    """The plug for one -A port, seated: its cover against the tray's outer face."""
    c = Case(p)
    side, e, w, n0, n1, r = port
    if side != "-A":
        raise ValueError(f"USB plug: only -A ports have one, not {side}")
    n = (n0 + n1) / 2
    a0, a1 = c.case_A[0], c.case_A[0] + WALL

    def cover2d(o):
        grow = PLUG_MARGIN + o
        return RectangleRounded(w + 2 * grow, n1 - n0 + 2 * grow, r + grow)

    def at_A(a):
        return Plane(origin=(e, a, n), x_dir=(1, 0, 0), z_dir=(0, 1, 0))

    # cover, bed-edge chamfer on its outer face
    plug = loft([at_A(a0 - PLUG_FL) * cover2d(-BED_CHAMFER), at_A(a0 - PLUG_FL + BED_CHAMFER) * cover2d(0)], ruled=True)
    plug += extrude(at_A(a0 - PLUG_FL + BED_CHAMFER) * cover2d(0), PLUG_FL - BED_CHAMFER, dir=(0, 1, 0))
    for s in (-1, 1):
        eo = e + s * (w / 2 - PLUG_GAP)
        ei = eo - s * ARM_T
        plug += box((min(eo, ei), max(eo, ei)), (a0 - EPS, a1 + 0.2 + PLUG_LIP), (n - ARM_H / 2, n + ARM_H / 2))
        hook = Polygon(
            (eo - s * 0.1, a1 + 0.05),
            (eo + s * PLUG_LIP, a1 + 0.05),
            (eo + s * PLUG_LIP, a1 + 0.2),
            (eo - s * 0.1, a1 + 0.2 + PLUG_LIP),
            align=None,
        )  # square catch, 45 deg lead-in
        plug += extrude(Plane.XY.offset(n - ARM_H / 2) * hook, ARM_H, dir=(0, 0, 1))
    return plug


def usb_plugs(p: Params):
    """Every -A port's plug (a template has one), or None."""
    plugs = [usb_plug(p, port) for port in p.usb_ports if port[0] == "-A"]
    if not plugs:
        return None
    out = plugs[0]
    for q in plugs[1:]:
        out += q
    return out


def build(p: Params, notches=()):
    """The case parts for p, in the slot frame. notches: the panel's (panel())."""
    parts = {"tray": tray(p), "lid": lid(p), "panel": panel(p, notches=notches)}
    plugs = usb_plugs(p)
    if plugs is not None:
        parts["usb_plug"] = plugs
    return parts


__all__ = ["Case", "build", "lid", "panel", "tray", "usb_plug", "usb_plugs"]
