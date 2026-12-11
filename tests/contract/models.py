# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""Factories for the contract (spec.py): the case of a synthetic board that meets a format exactly, and the probes
that compose its parts. Port of the OpenSCAD case's part = "..." targets (case.scad, removed in #32)."""

from pathlib import Path

import manifold3d as m3
import numpy as np
import yaml
from build123d import Compound, Part, Pos

from bread_case import case
from bread_case.params import template

FORMATS = yaml.safe_load((Path(__file__).parent.parent / "data" / "bread-infra-v1.6.0-formats.yaml").read_text())
STOP_GAP = 0.02  # the panel this short of its stop: a face contact would fuse the parts


def _p(pattern, form_factor, board_t):
    return template(FORMATS, pattern, form_factor, board_t=board_t)


def _union(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


def _mesh(shape):
    """The shape as a Manifold mesh. tessellate() gives each face its own vertices: weld them first."""
    verts, tris = shape.tessellate(0.01, 0.1)
    xyz = np.round(np.array([(v.X, v.Y, v.Z) for v in verts]), 9)
    welded, index = np.unique(xyz, axis=0, return_inverse=True)
    faces = index.reshape(-1)[np.asarray(tris)]
    m = m3.Manifold(m3.Mesh(vert_properties=welded.astype(np.float32), tri_verts=faces.astype(np.uint32)))
    if m.status() != m3.Error.NoError:
        raise RuntimeError(f"could not cross-check on a mesh: {m.status()}")
    return m


def _cut(a, b):
    """a & b, as a Part even when empty.

    OCCT's intersection returns None both for no overlap and for a boolean that failed, and an empty probe must
    not pass on a failure: an empty OCCT result is confirmed on the two shapes' meshes (Manifold)."""
    r = a & b
    if r is not None and r.volume > 0:
        return r
    overlap = (_mesh(a) ^ _mesh(b)).volume()
    if overlap > 1e-3:
        raise RuntimeError(f"OCCT found no intersection, but the meshes overlap by {overlap:.4f} mm3")
    return Part()


def tray(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    return case.tray(_p(pattern, form_factor, board_t))


def lid(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    return case.lid(_p(pattern, form_factor, board_t))


def panel(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    return case.panel(_p(pattern, form_factor, board_t))


def usb_plugs(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    return case.usb_plugs(_p(pattern, form_factor, board_t))


def assembly(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    p = _p(pattern, form_factor, board_t)
    return Compound([case.tray(p), case.lid(p), case.panel(p, out=STOP_GAP)])


def probe_parts(pattern="slice-S-v0", form_factor="nano", board_t=1.4):
    """Tray vs lid moved 0.15 toward the tray."""
    p = _p(pattern, form_factor, board_t)
    return _cut(case.tray(p), Pos(0, 0, 0.15) * case.lid(p))


def probe_below_seat(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    p = _p(pattern, form_factor, board_t)
    c = case.Case(p)
    allowed = case.box(
        (p.tongue_E_min - 0.05, c.case_E0 + 1),
        (-p.tongue_A - 0.05, p.tongue_A + 0.05),
        (p.env_N[0] - 1, p.board_top_N + 0.05),
    )
    for a in p.ret_A:
        allowed += case.xcyl(p.seat_E - 0.05, c.case_E0 + 1, a, p.ret_N, case.PAD_D + 0.1)
    region = case.box((-20, c.case_E0 - 0.02), (-200, 200), (-50, 50)) - allowed
    return _cut(case.tray(p) + case.lid(p), region)


def panel_swept(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    p = _p(pattern, form_factor, board_t)
    c = case.Case(p)
    n = int(c.travel + 2) // 2 + 1
    return _union([case.panel(p, out=2.0 * k) for k in range(n)])


def probe_panel_closed(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    p = _p(pattern, form_factor, board_t)
    return _cut(case.tray(p), case.panel(p, out=STOP_GAP))


def probe_panel_lid(pattern="slice-S-v0", form_factor="nano", board_t=1.4):
    p = _p(pattern, form_factor, board_t)
    return _cut(case.lid(p), case.panel(p, out=STOP_GAP))


def probe_panel_slide(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    p = _p(pattern, form_factor, board_t)
    c = case.Case(p)
    outs, o = [], STOP_GAP
    while o <= c.travel + 1:
        outs.append(o)
        o += 1.0
    return _cut(case.tray(p), _union([case.panel(p, out=o, with_bump=False) for o in outs]))


def probe_panel_shift(pattern="slice-S-v0", form_factor="nano", board_t=1.6, shift=0.15):
    p = _p(pattern, form_factor, board_t)
    pn = case.panel(p, out=STOP_GAP, with_bump=False)
    moved = [Pos(0, shift, 0) * pn, Pos(0, -shift, 0) * pn, Pos(0, 0, shift) * pn, Pos(0, 0, -shift) * pn]
    return _cut(case.tray(p), _union(moved))


def probe_panel_locate(pattern="slice-S-v0", form_factor="nano", board_t=1.6, dA=0.0, dN=0.0):
    p = _p(pattern, form_factor, board_t)
    return _cut(case.tray(p), Pos(0, dA, dN) * case.panel(p, out=STOP_GAP, with_bump=False))


def probe_detent(pattern="slice-S-v0", form_factor="nano", board_t=1.6, pull=3.0):
    p = _p(pattern, form_factor, board_t)
    return _cut(case.tray(p) & case.panel(p, out=pull), case.box((0, 200), (0, 200), (-50, 50)))


def probe_plug_tray(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    """The plug seated 0.02 off the outer face does not enter the tray."""
    p = _p(pattern, form_factor, board_t)
    return _cut(case.tray(p), Pos(0, -0.02, 0) * case.usb_plugs(p))


def probe_plug_pulled(pattern="slice-S-v0", form_factor="nano", board_t=1.6):
    """Pulled 0.3 out: the overlap with the tray that reaches 0.1 past the port's E edges (the hooks)."""
    p = _p(pattern, form_factor, board_t)
    t = case.tray(p)
    out = []
    for port in p.usb_ports:
        e, w = port[1], port[2]
        outside = case.box((-200, 200), (-200, 200), (-50, 50)) - case.box(
            (e - w / 2 - 0.1, e + w / 2 + 0.1), (-200, 200), (-50, 50)
        )
        hit = _cut(t, Pos(0, -0.3, 0) * case.usb_plug(p, port))
        if hit.volume > 0:
            out.append(_cut(hit, outside))
    out = [q for q in out if q.volume > 0]
    return _union(out) if out else Part()
