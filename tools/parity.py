# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""Compare the library's case parts with the OpenSCAD case (slice-case/design/synth/case.scad) for the same inputs.

Usage: uv run python -I tools/parity.py [--keep DIR]

Both are built from one Params (the S template, nano core v1, from the pinned bread-infra formats in tests/data).
Each part's two meshes are subtracted both ways; every piece left over is reported with its volume and its mean
thickness (2 x volume / area). Facet error (OpenSCAD draws circles as polygons) leaves thin slivers; a real
difference leaves something thick. Exit 1 if any piece is thicker than --max-thickness.
Needs openscad on PATH. Kept until the OpenSCAD case is deleted (#32).
"""

import argparse
import subprocess
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

import manifold3d as m3
import numpy as np
import yaml
from build123d import export_stl

from bread_case import case
from bread_case.params import template

ROOT = Path(__file__).resolve().parent.parent
SCAD = ROOT / "slice-case/design/synth/case.scad"
FORMATS = ROOT / "tests/data/bread-infra-v1.5.1-formats.yaml"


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
    subprocess.run(args + [str(SCAD)], check=True, capture_output=True)


def load(path):
    import trimesh  # noqa: F401  (partspec[occt] brings it)
    import trimesh as tm

    m = tm.load(path, force="mesh")
    m.merge_vertices()
    return m3.Manifold(
        m3.Mesh(
            vert_properties=np.asarray(m.vertices, dtype=np.float32), tri_verts=np.asarray(m.faces, dtype=np.uint32)
        )
    )


def pieces(m):
    out = []
    for q in m.decompose():
        v = q.volume()
        a = q.surface_area()
        if v > 0:
            out.append((v, 2 * v / a if a else 0.0, q.bounding_box()))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep")
    ap.add_argument("--max-thickness", type=float, default=0.05)
    a = ap.parse_args()
    params = template(yaml.safe_load(FORMATS.read_text()), "slice-S-v0", "nano")
    if params.status_x != 50.5:
        sys.exit(f"case.scad has status_x 50.5 built in; the core gives {params.status_x}")
    work = Path(a.keep or tempfile.mkdtemp())
    work.mkdir(parents=True, exist_ok=True)
    bad = 0
    for part, fn in (("tray", case.tray), ("lid", case.lid), ("panel", case.panel)):
        s_path, b_path = work / f"{part}-scad.stl", work / f"{part}-b123d.stl"
        render_scad(params, part, s_path)
        export_stl(fn(params), str(b_path), tolerance=0.005, angular_tolerance=0.05)
        s, b = load(s_path), load(b_path)
        only_s, only_b = pieces(s - b), pieces(b - s)
        worst = max([t for _, t, _ in only_s + only_b] or [0.0])
        print(
            f"{part:6s} volume scad {s.volume():10.2f} b123d {b.volume():10.2f}  "
            f"only-scad {sum(v for v, _, _ in only_s):7.3f} in {len(only_s)}  "
            f"only-b123d {sum(v for v, _, _ in only_b):7.3f} in {len(only_b)}  thickest {worst:.4f}"
        )
        for name, ps in (("only-scad", only_s), ("only-b123d", only_b)):
            for v, t, bb in sorted(ps, key=lambda x: -x[1])[:5]:
                if t > a.max_thickness:
                    bad += 1
                    print(f"   {name} piece {v:.3f} mm3, {t:.3f} thick, bbox {np.round(bb, 2).tolist()}")
    print("files in", work)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
