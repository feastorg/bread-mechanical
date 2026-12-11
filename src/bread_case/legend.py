# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""The panel legend: the Slice's name, and headers and pin labels over its front connectors, engraved into the panel
face. The legend is the Slice's own (slice.yaml hardware.legend, bread-infra schema 2.4); its look, layout and checks
are panel.scad's legend2d, legend_thin and legend_off_face, placed as the OpenSCAD case's resolver did.

Drawn in the panel face's plane, A across and N up, seen from +E (it reads left to right toward +A):

- a header, centred over a rule that spans its group's pads (the refs' pads and the labels' pads) and RULE_PAD more;
- pin labels, vertical, ending at the rule, centred on their pads;
- the name, vertical, on the flat face of the -A corner.

Every glyph is grown LG_GROW all round, so its thinnest stroke is printable, and cut DEPTH into the face. The 2D work
(glyph outlines from the bundled font, the grow, the probes) is done with fontTools and Shapely: OCCT's 2D offset fails
on some glyph outlines. Text is set as OpenSCAD sets it, an em of size / EM_PER_SIZE (an "H" at size 3 stands 3.037 in
OpenSCAD 2026.10.15: 1493/2048 x 3 / 0.72); kerning is not applied.
"""

from importlib.resources import files

from build123d import Face, Plane, Wire, extrude
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely import affinity
from shapely.geometry import MultiPolygon
from shapely.geometry import Polygon as SPolygon
from shapely.geometry import box as sbox
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from .case import BROW, C_LID, C_ROOF, CASE_N, FAS_N0, R_FAR, Case

FONT = str(files(__package__) / "fonts" / "DejaVuSansCondensed-Bold.ttf")  # panel.scad lg_font
EM_PER_SIZE = 0.72  # OpenSCAD's text(): the em is size / 0.72
LG_SIZE = 3.0  # header and pin labels
NAME_SIZE = 4.0  # the Slice's name
LG_GROW = 0.2  # every glyph grown this much all round
LG_RULE = 0.8  # rule stroke
LG_GAP = 0.4
DEPTH = 0.6  # engraved into the face
STROKE_MIN = 0.8  # the thinnest stroke that prints (panel.scad stroke_min)
FACE_MARGIN = 0.3  # the legend keeps this far inside the readable face
LABEL_MAX = 3  # characters in a pin label: what fits vertically at 5.08 pitch
RULE_PAD = 2.0  # the rule runs this far past its outermost pad
EPS = 1e-3  # mm2 of a probe's area that counts


class LegendError(ValueError):
    """The legend cannot be laid out on this board; `reasons` says why, one line each."""

    def __init__(self, reasons):
        self.reasons = list(reasons)
        super().__init__("; ".join(self.reasons))


def _default_name(manifest: dict) -> str:
    """The id without its "slice-" prefix, in capitals: slice-aqph is AQPH."""
    ident = (manifest or {}).get("id")
    return ident.removeprefix("slice-").upper() if isinstance(ident, str) else ""


def from_manifest(manifest: dict) -> dict | None:
    """slice.yaml hardware.legend, checked, {name, groups, declared}, its name defaulting to the id's (_default_name);
    a name-only legend from the id where there is none; None where there is neither. Raises TypeError or ValueError on
    a legend not in the schema's shape."""
    hw = (manifest or {}).get("hardware") or {}
    raw = hw.get("legend")
    if raw is None:
        name = _default_name(manifest)
        return {"name": name, "groups": [], "declared": False, "name_declared": False} if name else None
    if not isinstance(raw, dict):
        raise TypeError("hardware.legend is not a mapping")
    name = raw.get("name", _default_name(manifest))
    if not isinstance(name, str):
        raise TypeError(f"hardware.legend.name {name!r} is not a string")
    groups = raw.get("groups") or []
    if not isinstance(groups, list):
        raise TypeError("hardware.legend.groups is not a list")
    for i, g in enumerate(groups):
        where = f"hardware.legend.groups[{i}]"
        if not isinstance(g, dict) or not isinstance(g.get("header"), str) or not g["header"]:
            raise ValueError(f"{where} has no header text")
        if not isinstance(g.get("refs", []), list) or not all(isinstance(r, str) for r in g.get("refs", [])):
            raise ValueError(f"{where}.refs is not a list of part references")
        for j, lab in enumerate(g.get("labels") or []):
            if not isinstance(lab, dict) or not isinstance(lab.get("ref"), str) or not isinstance(lab.get("text"), str):
                raise TypeError(f"{where}.labels[{j}] needs a ref and a text")
            if len(lab["text"]) > LABEL_MAX:
                raise ValueError(f"{where}.labels[{j}]: {lab['text']!r} is longer than {LABEL_MAX} characters")
    return {"name": name, "groups": groups, "declared": True, "name_declared": "name" in raw}


def layout(legend: dict, geometry: dict | None) -> dict:
    """{name, headers: [(A0, A1, text)], labels: [(A, text)]} in the slot frame, from the board's pads (bread-infra
    board_geometry pads, [name, x, y]). Raises LegendError for a ref or pad the board does not have."""
    out = {"name": legend["name"], "headers": [], "labels": []}
    if not legend["groups"]:
        return out
    if geometry is None:
        raise LegendError(["hardware.legend has groups: their places need the board geometry (--geometry)"])
    bus_y = geometry["bus"]["y"]
    pads = {f["ref"]: [(str(p[0]), p[2] - bus_y) for p in f.get("pads") or []] for f in geometry["fps"]}
    reasons = []
    for g in legend["groups"]:
        span = []
        for ref in g.get("refs", []):  # every pad, as the resolver: pads may share a name (a shield, mounting tabs)
            if not pads.get(ref):
                reasons.append(f"hardware.legend: {g['header']!r} names {ref}, which has no pads on the board")
            span += [a for _, a in pads.get(ref, [])]
        for lab in g.get("labels") or []:
            have = pads.get(lab["ref"], [])
            names = {n for n, _ in have}
            want = [str(n) for n in lab["pads"]] if "pads" in lab else sorted(n for n in names if n.isdigit())
            missing = [n for n in want if n not in names]
            if not have or not want or missing:
                reasons.append(
                    f"hardware.legend: label {lab['text']!r} names {lab['ref']} pads {missing or want}, not on the board"
                )
                continue
            a = [a for n, a in have if n in want]  # numbered pads unless named, as the resolver
            out["labels"].append((sum(a) / len(a), lab["text"]))
            span += a
        if span:
            out["headers"].append((min(span) - RULE_PAD, max(span) + RULE_PAD, g["header"]))
    if reasons:
        raise LegendError(reasons)
    return out


class _Pen(BasePen):
    """A glyph's contours as point rings, its curves flattened."""

    STEPS = 8

    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.rings, self.ring = [], []

    def _moveTo(self, p):
        self.ring = [p]

    def _lineTo(self, p):
        self.ring.append(p)

    def _curveToOne(self, a, b, c):
        p0 = self.ring[-1]
        for i in range(1, self.STEPS + 1):
            t = i / self.STEPS
            self.ring.append(
                tuple(
                    (1 - t) ** 3 * p0[k] + 3 * (1 - t) ** 2 * t * a[k] + 3 * (1 - t) * t * t * b[k] + t**3 * c[k]
                    for k in (0, 1)
                )
            )

    def _qCurveToOne(self, a, b):
        p0 = self.ring[-1]
        for i in range(1, self.STEPS + 1):
            t = i / self.STEPS
            self.ring.append(tuple((1 - t) ** 2 * p0[k] + 2 * (1 - t) * t * a[k] + t * t * b[k] for k in (0, 1)))

    def _closePath(self):
        if len(self.ring) >= 3:
            self.rings.append(self.ring)
        self.ring = []

    _endPath = _closePath


_FONT = TTFont(FONT)
_GLYPHS, _CMAP, _HMTX = _FONT.getGlyphSet(), _FONT.getBestCmap(), _FONT["hmtx"]
_UPM = _FONT["head"].unitsPerEm


def _text(t: str, size: float):
    """t set from x 0 on the baseline y 0, in mm, grown LG_GROW. Raises LegendError for a character the font lacks."""
    scale = size / EM_PER_SIZE / _UPM
    parts, x = [], 0.0
    for ch in t:
        name = _CMAP.get(ord(ch))
        if name is None:
            raise LegendError([f"the panel legend's font has no {ch!r}"])
        pen = _Pen(_GLYPHS)
        _GLYPHS[name].draw(pen)
        glyph = None
        for ring in pen.rings:  # even-odd: a counter (the hole in an O) is a ring inside another
            poly = SPolygon([(x + px * scale, py * scale) for px, py in ring]).buffer(0)
            glyph = poly if glyph is None else glyph.symmetric_difference(poly)
        if glyph is not None:
            parts.append(glyph)
        x += _HMTX[name][0] * scale
    return unary_union(parts).buffer(LG_GROW, quad_segs=8) if parts else SPolygon()


def _place(g, x: float, y: float, h: str, v: str, rot: float = 0.0):
    """g aligned on (x, y): h "center" or "right" of its box, v "center" of its box or "baseline" (y 0), then turned rot
    degrees counter-clockwise about that point."""
    x0, y0, x1, y1 = g.bounds
    dx = -(x0 + x1) / 2 if h == "center" else -x1
    dy = -(y0 + y1) / 2 if v == "center" else 0.0
    g = affinity.translate(g, dx, dy)
    if rot:
        g = affinity.rotate(g, rot, origin=(0, 0))
    return affinity.translate(g, x, y)


def sketch(c: Case, lay: dict):
    """The legend in the face plane (x = A, y = N), grown, as a Shapely geometry; None if it shows nothing."""
    hdr_top = CASE_N[1] - BROW[1] - 0.3
    hdr_base = hdr_top - 3.3
    rule_N = (hdr_base - LG_GAP - LG_RULE, hdr_base - LG_GAP)
    lab_top = rule_N[0] - LG_GAP
    shapes = []
    for a0, a1, text in lay["headers"]:
        shapes.append(_place(_text(text, LG_SIZE), (a0 + a1) / 2, hdr_base, "center", "baseline"))
        shapes.append(sbox(a0, rule_N[0], a1, rule_N[1]))
    for a, text in lay["labels"]:  # vertical, its end at the rule
        shapes.append(_place(_text(text, LG_SIZE), a, lab_top, "right", "center", 90))
    if lay["name"]:
        name_A = (c.open_A[0] + c.case_A[0] + R_FAR) / 2  # the middle of the -A corner's flat face
        name_N = (CASE_N[0] + C_LID + CASE_N[1] - C_ROOF) / 2
        shapes.append(_place(_text(lay["name"], NAME_SIZE), name_A, name_N, "center", "center", 90))
    shapes = [g for g in shapes if not g.is_empty]
    return unary_union(shapes) if shapes else None


def face(c: Case, notches=()):
    """The flat, readable part of the face: inside the plan corners and chamfers, not the slot, notches or ridge."""
    roof_in = c.roof_in
    f = sbox(c.case_A[0] + R_FAR, CASE_N[0] + C_LID, c.case_A[1] - R_FAR, CASE_N[1] - C_ROOF)
    f = f.difference(sbox(c.open_A[0], CASE_N[0] - 1, c.open_A[1], FAS_N0))
    for a0, a1, n_top in notches:
        f = f.difference(sbox(a0, CASE_N[0] - 1, a1, roof_in if n_top is None else min(n_top, roof_in)))
    return f.difference(sbox(c.open_A[0] + 2, CASE_N[1] - BROW[1], c.open_A[1] - 2, CASE_N[1] + 1))


def _span(g) -> str:
    x0, y0, x1, y1 = g.bounds
    return f"A {x0:.1f}..{x1:.1f}, N {y0:.1f}..{y1:.1f}"


def problems(c: Case, legend, notches=()) -> list[str]:
    """panel.scad's probes, as reasons: legend off the readable face (with FACE_MARGIN), and strokes thinner than
    STROKE_MIN (what an opening of radius STROKE_MIN / 2 removes, less the corner slivers any opening shaves)."""
    out = []
    off = legend.difference(face(c, notches).buffer(-FACE_MARGIN, join_style="mitre"))
    if off.area > EPS:
        out.append(f"the panel legend runs off the readable face at {_span(off)}")
    r = STROKE_MIN / 2 - 0.005
    thin = legend.difference(legend.buffer(-r).buffer(r)).buffer(-0.2)
    if thin.area > EPS:
        out.append(f"the panel legend has strokes thinner than {STROKE_MIN} mm at {_span(thin)}")
    return out


def plan(c: Case, manifest: dict, geometry: dict | None, notches=()) -> tuple:
    """(the legend to engrave or None, what case.json reports or None). A legend the board declared and that cannot be
    laid out or printed raises LegendError with the reasons; a name-only legend from the id that does not fit is left
    off, and reported so. Raises TypeError or ValueError on a legend not in the schema's shape, KeyError or TypeError on
    geometry not in the format check's shape."""
    lg = from_manifest(manifest)
    if lg is None:
        return None, None
    lay = layout(lg, geometry)

    def draw(lay):
        try:
            drawn = sketch(c, lay)
            return drawn, (problems(c, drawn, notches) if drawn is not None else [])
        except LegendError as e:
            return None, e.reasons

    drawn, reasons = draw(lay)
    skipped = None
    if reasons and not lg["name_declared"] and lay["name"]:  # a name the board did not ask for: try without it
        skipped = {"skipped_name": lay["name"], "skipped": "; ".join(reasons)}
        lay = {**lay, "name": ""}
        drawn, reasons = draw(lay)
    if reasons and lg["declared"]:
        raise LegendError(reasons)
    if reasons or drawn is None:  # an undeclared name that does not fit, and nothing else: a blank panel
        return None, skipped
    report = {
        **(skipped or {}),
        "name": lay["name"],
        "headers": [{"A": [round(a0, 3), round(a1, 3)], "text": t} for a0, a1, t in lay["headers"]],
        "labels": [{"A": round(a, 3), "text": t} for a, t in lay["labels"]],
    }
    return drawn, report


def _faces(g) -> list:
    polys = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    out = []
    for poly in polys:
        if poly.is_empty:
            continue
        poly = orient(poly, 1.0)  # counter-clockwise: the face's normal, and so the cut, runs along +E
        outer = Wire.make_polygon([(x, y, 0) for x, y in poly.exterior.coords[:-1]])
        holes = [Wire.make_polygon([(x, y, 0) for x, y in r.coords[:-1]]) for r in poly.interiors]
        out.append(Face(outer, holes))
    return out


def engrave(c: Case, panel, legend):
    """The panel with the legend cut DEPTH into its face (at E = fas_E1)."""
    plane = Plane(origin=(c.fas_E1 - DEPTH, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    cut = None
    for f in _faces(legend):
        solid = extrude(plane * f, DEPTH + 1)
        cut = solid if cut is None else cut + solid
    return panel if cut is None else panel - cut
