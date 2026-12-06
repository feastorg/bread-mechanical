# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""Compare the library's case parts with the OpenSCAD case (slice-case/design/synth/case.scad) for the same inputs.

Usage: uv run python -I tools/parity.py [--keep DIR] [--max-dist MM]

Both are built from one Params (the S template, nano core v1, from the pinned bread-infra formats in tests/data).
Points are sampled over each part's surface, DENSITY per mm2, on both meshes, and each point's distance to the
other mesh's surface is measured. Facet error (OpenSCAD draws a d9 circle as a 48-gon: 0.0096 short at a flat)
stays under 0.02 almost everywhere; a moved face shows its full offset over its whole area. A part fails when more
than MAX_AREA of its surface is further than --max-dist: a few isolated points can sit further where an outline
runs nearly tangent to a faceted arc (the flange plan at E 7.0 beside the ear pads: 5 samples, up to 0.095).
Needs openscad on PATH. Kept until the OpenSCAD case is deleted (#32).
"""

import argparse
import subprocess
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

import numpy as np
import trimesh
import yaml
from build123d import export_stl
from trimesh.proximity import ProximityQuery

from bread_case import case
from bread_case.params import template

ROOT = Path(__file__).resolve().parent.parent
SCAD = ROOT / "slice-case/design/synth/case.scad"
FORMATS = ROOT / "tests/data/bread-infra-v1.5.1-formats.yaml"
DENSITY = 4.0  # samples per mm2 of surface, on each mesh
SEED = 1
CHUNK = 2000
MAX_EDGE = 1.0  # mm
MAX_AREA = 2.0  # mm2 of surface further than --max-dist before a part fails


def scad_value(v):
    if isinstance(v, str):
        return '"' + v + '"'
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(scad_value(x) for x in v) + "]"
    return repr(v)


def render_scad(params, part, out):
    d = {k: v for k, v in asdict(params).items() if k != "status_x"}
    d["part"] = part
    args = ["openscad", "--backend=Manifold", "-o", str(out)]
    for k, v in d.items():
        args += ["-D", f"{k}={scad_value(v)}"]
    subprocess.run([*args, str(SCAD)], check=True, capture_output=True)


def far_points(src, dst):
    """Sample src's surface; return (distance to dst's surface, point) for every sample."""
    n = max(1000, int(src.area * DENSITY))
    pts, _ = trimesh.sample.sample_surface_even(src, n, seed=SEED)
    # long thin triangles make every point a candidate for many faces: split them (same surface) to keep it fast
    v, f = trimesh.remesh.subdivide_to_size(dst.vertices, dst.faces, max_edge=MAX_EDGE)
    q = ProximityQuery(trimesh.Trimesh(v, f, process=False))
    # in chunks: trimesh refuses a query whose candidate faces exceed its memory limit
    dist = np.concatenate([q.on_surface(pts[i : i + CHUNK])[1] for i in range(0, len(pts), CHUNK)])
    return dist, pts


PARTS = (
    ("tray", case.tray),
    ("lid", case.lid),
    ("panel", case.panel),
    ("usb_plug", case.usb_plugs),
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep")
    ap.add_argument("--max-dist", type=float, default=0.03)
    a = ap.parse_args()
    params = template(yaml.safe_load(FORMATS.read_text()), "slice-S-v0", "nano")
    if params.status_x != 50.5:
        sys.exit(f"case.scad has status_x 50.5 built in; the core gives {params.status_x}")
    work = Path(a.keep or tempfile.mkdtemp())
    work.mkdir(parents=True, exist_ok=True)
    bad = 0
    for part, fn in PARTS:
        s_path, b_path = work / f"{part}-scad.stl", work / f"{part}-b123d.stl"
        render_scad(params, part, s_path)
        export_stl(fn(params), str(b_path), tolerance=0.002, angular_tolerance=0.02)
        s = trimesh.load(s_path, force="mesh")
        b = trimesh.load(b_path, force="mesh")
        d_sb, p_sb = far_points(s, b)
        d_bs, p_bs = far_points(b, s)
        worst = max(d_sb.max(), d_bs.max())
        print(
            f"{part:8s} volume scad {s.volume:10.2f} b123d {b.volume:10.2f}  "
            f"samples {len(d_sb)}+{len(d_bs)}  furthest {worst:.4f}  p99.9 {np.percentile(np.r_[d_sb, d_bs], 99.9):.4f}"
        )
        for name, d, p in (("scad->b123d", d_sb, p_sb), ("b123d->scad", d_bs, p_bs)):
            far = d > a.max_dist
            area = far.sum() / DENSITY
            if far.any():
                q = p[far]
                fail = area > MAX_AREA
                bad += fail
                print(
                    f"   {'FAIL' if fail else 'ok  '} {name}: {area:.2f} mm2 over {a.max_dist} (limit {MAX_AREA}), "
                    f"up to {d.max():.3f}, in {np.round(q.min(axis=0), 2).tolist()}..{np.round(q.max(axis=0), 2).tolist()}"
                )
    print("files in", work)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
