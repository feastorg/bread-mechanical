# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""How tall each of the board's parts is, from the board's own 3D export.

The board comes as a STEP file exported by KiCad (bread-infra's build-case exports it with KiBot, which fetches the
stock models): the board body plus each footprint's placed model. KiCad names a model by its file, not by the part, so
each model is matched to a footprint by position: on its side of the board, the footprint whose courtyard box best
overlaps the model's box. A part's height is how far its model stands off the board on that side; a footprint with
several models takes the tallest.

The board body is the solid whose footprint is the board's size (the format check's geometry). The STEP's x and y run
as the board frame's do, from the body's minimum corner.
"""

from build123d import import_step

SIZE_TOL = 0.2  # mm the body may differ from the geometry's board size
COVER = 0.5  # the overlap (area over union) a model needs with its part's courtyard box to stand for the whole part


def _leaves(shape):
    kids = list(getattr(shape, "children", ()) or ())
    return kids if kids else [shape]


def _body(models, size):
    """The index of the board body among the models."""
    w, h = size
    best = min(range(len(models)), key=lambda i: abs(models[i][1].size.X - w) + abs(models[i][1].size.Y - h))
    bb = models[best][1]
    if abs(bb.size.X - w) > SIZE_TOL or abs(bb.size.Y - h) > SIZE_TOL:
        raise ValueError(
            f"no board body of {w:.2f} x {h:.2f} mm in the STEP export (nearest {bb.size.X:.2f} x {bb.size.Y:.2f})"
        )
    return best


def _overlap(a, b):
    """Area of the overlap of two (x0, y0, x1, y1) boxes over the area of their union."""
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def measure(step_path, geometry: dict) -> tuple[dict, list[str]]:
    """{ref: (side, height mm off the board, model name, overlap)} for each footprint a model was matched to, overlap
    the match's area over union with the footprint's courtyard box (the tallest model's, where several), and the models
    matched to none, by name and board-frame position."""
    models = [(c.label or "", c.bounding_box()) for c in _leaves(import_step(str(step_path)))]
    if not models:
        raise ValueError("the STEP export holds no shapes")
    k = _body(models, geometry["size"])
    body = models[k][1]
    x0, y0 = body.min.X, body.min.Y
    top, bot = body.max.Z, body.min.Z
    mid = (top + bot) / 2
    # a mounting hole's height would never be checked (the probe skips holes), so no model is matched to one: a model
    # there is left unmatched, and the heights unchecked
    fps = [f for f in geometry.get("fps", []) if f.get("box") and not f.get("lib", "").startswith("MountingHole")]
    heights, orphans = {}, []
    for i, (name, bb) in enumerate(models):
        if i == k:
            continue
        box = (bb.min.X - x0, bb.min.Y - y0, bb.max.X - x0, bb.max.Y - y0)
        side = "F" if (bb.min.Z + bb.max.Z) / 2 >= mid else "B"
        h = bb.max.Z - top if side == "F" else bot - bb.min.Z
        scored = [(_overlap(box, f["box"]), f) for f in fps if f["side"] == side]
        score, fp = max(scored, key=lambda s: s[0], default=(0.0, None))
        if fp is None or score <= 0:
            orphans.append(f"{name} at x {(box[0] + box[2]) / 2:.1f}, y {(box[1] + box[3]) / 2:.1f}")
            continue
        if fp["ref"] not in heights or h > heights[fp["ref"]][1]:
            heights[fp["ref"]] = (side, round(h, 3), name, round(score, 3))
    return heights, orphans


def declared(manifest: dict) -> dict:
    """slice.yaml hardware.heights: {ref: mm above the board on the part's side}, for a part its model misses (a
    module on headers, a card in a socket). Raises TypeError or ValueError on anything else."""
    raw = ((manifest or {}).get("hardware") or {}).get("heights") or {}
    if not isinstance(raw, dict):
        raise TypeError("hardware.heights is not a mapping of part reference to height in mm")
    out = {}
    for ref, mm in raw.items():
        if not isinstance(ref, str) or isinstance(mm, bool) or not isinstance(mm, (int, float)) or not mm > 0:
            raise ValueError(f"hardware.heights.{ref}: {mm!r} is not a height in mm")
        out[ref] = float(mm)
    return out


def bodies(geometry: dict) -> list[str]:
    """The parts that must have a height: every part the probe extends (one with a courtyard or pads, not a mounting
    hole, and not the bus socket, whose body is the slot interface's) that KiCad places. An unplaced part (a solder
    jumper, a test pad: bread-infra board_geometry placed) is taken to have no body unless its model shows one, in
    which case it is measured like any other."""
    bus = (geometry.get("bus") or {}).get("ref")
    return sorted(
        f["ref"]
        for f in geometry.get("fps", [])
        if f.get("placed", True)
        and f.get("box")
        and not f.get("lib", "").startswith("MountingHole")
        and f["ref"] != bus
    )


def covering(measured: dict) -> frozenset:
    """The parts whose matched model covers their courtyard (COVER), so its height is the part's own. A part whose
    best match is only a neighbour's model reaching into its courtyard is left out."""
    return frozenset(ref for ref, (_, _, _, overlap) in measured.items() if overlap >= COVER)
