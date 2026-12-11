# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""The board's own parts against its case: what the case would hit.

The board comes as the format check's geometry (bread-infra scripts/validate_board.py board_geometry, written to JSON
by scripts/case_findings.py --geometry): this package still reads no board file. The board is placed as the slot
places it, by its own bus row, and stands for:

- its slab: the outline (size, corner radius) grown 0.2, the board's thickness, less its holes;
- the bus socket's body, which the case's bus window must clear;
- each courtyard loop as a prism on its own side (bread-infra loop_sides): a top-side loop from the board up to the
  roof, a bottom-side one down to the lid, both 0.02 short of the board so a part's own board contact is not a
  clash. A top-side part's back courtyard (a carrier, an edge-mount jack) is probed under the board;
- each through-hole part's leads, the box of its through-hole pads (tht_box), LEAD_TAIL out of the far side. Leads
  are assumed trimmed: one left longer than the gap to the lid floor (about 3.2) is not seen;
- the Nano as its module and USB receptacle (its courtyard runs past the board edge where its USB is at the edge):
  the module 17.78 wide from 2.54 to 45.72 behind the USB face, to the roof; the receptacle 7.62 wide and 10.16
  deep, 4.1 to 16.6 above the board (a soldered Nano's receptacle bottom to a socketed one's top).

A courtyard drawn as one shape (rectangle, polygon, circle) keeps it; one drawn from loose lines or arcs, or one that
crosses itself, is taken as its convex hull, which can only make it larger. A Nano on the back is not modelled, and
refuses the case. A port of the OpenSCAD case's board_probe (removed in #32).
"""

import math

from build123d import Plane, Polygon, Pos, Rectangle, RectangleRounded, extrude
from OCP.Bnd import Bnd_Box
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from . import case
from .params import IFACE, NANO_USB_LOCAL, Params

PROBE_CLEAR = 0.2  # mm the outline is grown by (case.scad pb_clear)
SKIN = 0.02  # mm prisms stop short of the board and the roof
MIN_CLASH = 1e-3  # mm3 of overlap that counts as a clash
SKIP = ("MountingHole",)  # footprints that are holes, not parts: the case's bosses go through them
NANO = ("Arduino_Nano",)  # probed as module and receptacle
LEAD_TAIL = 2.5  # mm a through-hole lead stands out of the far side, trimmed to the IPC class 2 limit (IPC-A-610)


def _hull(points):
    """Convex hull, counter-clockwise (monotone chain)."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _meet(p, q, r, s):
    """Whether segments pq and rs touch or cross."""

    def side(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return (v > 1e-9) - (v < -1e-9)

    def on(a, b, c):
        return (
            min(a[0], b[0]) - 1e-9 <= c[0] <= max(a[0], b[0]) + 1e-9
            and min(a[1], b[1]) - 1e-9 <= c[1] <= max(a[1], b[1]) + 1e-9
        )

    d1, d2, d3, d4 = side(r, s, p), side(r, s, q), side(p, q, r), side(p, q, s)
    if d1 * d2 < 0 and d3 * d4 < 0:
        return True
    return any(d == 0 and on(a, b, c) for d, a, b, c in ((d1, r, s, p), (d2, r, s, q), (d3, p, q, r), (d4, p, q, s)))


def _ring(loop):
    """A loop's vertices if its edges close up in order without crossing themselves, else None."""
    edges = [(tuple(a), tuple(b)) for a, b in loop]
    if len(edges) < 3:
        return None
    for (_, b), (c, _) in zip(edges, edges[1:] + edges[:1], strict=True):
        if math.dist(b, c) > 1e-6:
            return None
    n = len(edges)
    for i in range(n):
        for j in range(i + 2, n - (i == 0)):
            if _meet(*edges[i], *edges[j]):
                return None  # crosses itself: its hull, which holds all of it, is taken instead
    return [a for a, _ in edges]


def _rect(box):
    x0, y0, x1, y1 = box
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def outlines(fp):
    """A footprint's courtyard outlines in the board frame, (side, ring) each: closed loops as drawn, loose edges as
    their hull, or its box on its own side when it has no courtyard. Each loop's side is the format check's
    loop_sides; geometry without it is from a check older than this probe, and is refused."""
    if fp.get("loops"):
        sides = fp.get("loop_sides")
        if sides is None or len(sides) != len(fp["loops"]):
            raise ValueError(f"{fp.get('ref')}: courtyard loops without their sides (bread-infra loop_sides)")
        out = []
        for loop, side in zip(fp["loops"], sides, strict=True):
            if side not in ("F", "B"):
                raise ValueError(f"{fp.get('ref')}: courtyard side {side!r}")
            ring = _ring(loop)
            out.append((side, ring if ring else _hull([tuple(p) for e in loop for p in e])))
        return [(sd, o) for sd, o in out if len(o) >= 3]
    if fp.get("box"):
        return [(fp["side"], _rect(fp["box"]))]
    return []


def _prism(points, n0, n1):
    poly = Polygon(*points, align=None)
    return extrude(Plane.XY.offset(n0) * poly, n1 - n0, dir=(0, 0, 1))


def board_parts(p: Params, geometry: dict, heights: dict | None = None, notched=frozenset()):
    """The probe solids, (label, solid) each, in the slot frame, and the reasons a part could not be probed.

    heights: {ref: mm} a part stands off the board on its own side (heights.py). A part taller than the case is
    probed to its height, past the roof or the lid floor, so it meets the case; a shorter one is probed to the roof
    or the floor as without it. notched: the parts whose panel notch has a top (slice.notches); each is probed to its
    height exactly, inside the notch. A part with a full-height notch is probed to the roof, as any other."""
    heights = heights or {}
    c = case.Case(p)
    bus = geometry.get("bus")
    if not bus:
        raise ValueError("the board geometry has no bus socket to place it by")
    pin_row_E = IFACE["slice_side_datums"]["pin_row_E"]

    def slot(x, y):
        return (pin_row_E + x - bus["x"], y - bus["y"])

    top, bot = p.board_top_N, p.board_top_N - p.board_t
    out, unprobed = [], []

    def span(side, h=None, exact=False):
        if side == "F":
            n1 = c.roof_in - SKIN
            if exact and h is not None:
                return top + SKIN, top + h
            return top + SKIN, n1 if h is None else max(n1, top + h)
        n0 = c.floor_in + c.lid_dz + SKIN
        return (n0 if h is None else min(n0, bot - h)), bot - SKIN

    def tall(label, ref, side):
        """The label, with the part's height where that height takes its probe past the case's own reach."""
        h = heights.get(ref)
        reach = c.roof_in - SKIN - top if side == "F" else bot - (c.floor_in + c.lid_dz + SKIN)  # as span() extends
        return f"{label}, {h:.1f} mm tall," if h and h > reach else label

    w, h = geometry["size"]
    r = geometry.get("corner_r") or 0.0
    e0, a0 = slot(0.0, 0.0)
    at = Pos(e0 + w / 2, a0 + h / 2, bot + SKIN)
    ww, hh = w + 2 * PROBE_CLEAR, h + 2 * PROBE_CLEAR
    slab = at * (RectangleRounded(ww, hh, r + PROBE_CLEAR) if r > 0 else Rectangle(ww, hh))
    board = extrude(slab, top - bot - 2 * SKIN)
    for hx, hy, hd in geometry.get("holes", []):
        he, ha = slot(hx, hy)
        board -= case.zcyl(he, ha, bot - 1, top + 1, hd)
    out.append(("board outline", board))

    sb = IFACE["slice_side_datums"]["socket_body"]
    out.append(("bus socket body", case.box(sb["E"], sb["A"], (sb["N"][0] + SKIN, sb["N"][1]))))

    for fp in geometry.get("fps", []):
        if "loop_sides" not in fp or "tht_box" not in fp:
            raise ValueError(f"{fp.get('ref')}: no loop_sides or tht_box: geometry from a check older than this probe")
        lib = fp.get("lib", "")
        if lib.startswith(SKIP):
            continue
        label = f"{fp['ref']} ({lib})"
        if fp.get("tht_box"):  # leads out of the far side, the bus socket's and the Nano's too
            n0, n1 = (bot - LEAD_TAIL, bot - SKIN) if fp["side"] == "F" else (top + SKIN, top + LEAD_TAIL)
            out.append((f"{label} lead box", _prism([slot(x, y) for x, y in _rect(fp["tht_box"])], n0, n1)))
        if fp["ref"] == bus["ref"]:
            continue  # the bus socket is probed as its body above
        if lib.startswith(NANO) and fp["side"] != "F":
            unprobed.append(f"{label} is on the back: the probe models a Nano on the top side only")
            continue
        if lib.startswith(NANO):
            t = math.radians(fp["rot"])
            lx, ly = NANO_USB_LOCAL[0], -NANO_USB_LOCAL[1]
            ux = fp["x"] + lx * math.cos(t) - ly * math.sin(t)
            uy = fp["y"] + lx * math.sin(t) + ly * math.cos(t)
            ue, ua = slot(ux, uy)
            if abs(math.sin(t)) > 1e-3 or math.cos(t) < 0:
                raise ValueError(f"{label}: the probe places a Nano with its USB toward -A only")
            out.append(
                (
                    f"{tall(label, fp['ref'], 'F')} module",
                    case.box((ue - 8.89, ue + 8.89), (ua + 2.54, ua + 45.72), span("F", heights.get(fp["ref"]))),
                )
            )
            out.append(
                (f"{label} USB receptacle", case.box((ue - 3.81, ue + 3.81), (ua, ua + 10.16), (top + 4.1, top + 16.6)))
            )
            continue
        for k, (side, ring) in enumerate(outlines(fp)):
            pts = [slot(x, y) for x, y in ring]
            if abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1], strict=True))) < 1e-6:
                continue  # no area
            name = label if k == 0 else f"{label} [{k}]"
            if side != fp["side"]:
                name += " top courtyard" if side == "F" else " bottom courtyard"
                out.append((name, _prism(pts, *span(side))))
            else:
                exact = fp["ref"] in notched
                out.append((tall(name, fp["ref"], side), _prism(pts, *span(side, heights.get(fp["ref"]), exact))))
    return out, unprobed


def _common(a, b):
    """Volume and bounds of a & b, from OCCT's own boolean: a failed one raises, it never reads as no overlap."""
    op = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    op.Build()
    if not op.IsDone() or op.Shape().IsNull():
        raise RuntimeError("the probe's boolean failed")
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(op.Shape(), props)
    v = props.Mass()
    if v <= MIN_CLASH:
        return v, None
    box = Bnd_Box()
    BRepBndLib.Add_s(op.Shape(), box)
    lo, hi = box.CornerMin(), box.CornerMax()
    return v, (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


def clashes(p: Params, parts: dict, geometry: dict, heights: dict | None = None, notches=None) -> list[str]:
    """Every probe solid that meets a case part, as a reason line: what, which part, how much, where.
    notches: {ref: (A0, A1, N_top)}, the panel's notches and the parts they are for (slice.notches)."""
    notches = notches or {}
    case_parts = dict(parts)
    if "panel" in case_parts:  # closed, as fitted: the panel's stop gap (tests/contract/models.py)
        case_parts["panel"] = case.panel(p, out=0.02, notches=list(notches.values()))
    capped = frozenset(ref for ref, (_, _, n_top) in notches.items() if n_top is not None)
    solids, reasons = board_parts(p, geometry, heights, capped)
    for label, solid in solids:
        for name, part in case_parts.items():
            if name == "usb_plug":
                continue  # off the case at rest; its fit against the board is checked by the contract
            v, bb = _common(part, solid)
            if bb is not None:
                e0, a0, n0, e1, a1, n1 = bb
                reasons.append(
                    f"{label} meets the {name}: {v:.2f} mm3 at E {e0:.1f}..{e1:.1f}, "
                    f"A {a0:.1f}..{a1:.1f}, N {n0:.1f}..{n1:.1f}"
                )
    return reasons
