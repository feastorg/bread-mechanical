# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""Build a Slice's case:
python -m bread_case build --formats F --slice-yaml S --findings J [--geometry G [--board-step B]] --out DIR

Writes one STL per part into DIR, in the slot frame (not print orientation), and case.json: the plan's inputs
and parameters, or the reasons the board gets no case. With --geometry (the format check's board geometry), each of
the board's parts is checked against the case first. With --board-step (the board exported as STEP with its 3D models),
each part is also checked by its height, measured from its model or declared in slice.yaml hardware.heights, and
case.json lists the parts with neither. Exit 0 built, 1 no case, 2 bad input or a failed check.
"""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

import yaml
from build123d import export_stl

from . import heights as hts
from . import legend as lgd
from .case import Case
from .slice import BadInput, NoCase, build_slice, notches


def _legend_report(plan, manifest, geometry, findings, heights, modelled):
    """What the panel carries, as legend.plan decides it: None for a blank panel with no name."""
    cut = list(notches(plan.params, findings, geometry, heights, modelled).values())
    return lgd.plan(Case(plan.params), manifest, geometry, cut)[1]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m bread_case")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build a Slice's case")
    b.add_argument("--formats", required=True, type=Path, help="bread-infra spec/slice/formats.yaml")
    b.add_argument("--slice-yaml", required=True, type=Path, help="the Slice's slice.yaml")
    b.add_argument("--findings", required=True, type=Path, help="the format check's findings, a JSON list")
    b.add_argument("--geometry", type=Path, help="the board's geometry from the format check: probe the board's parts")
    b.add_argument("--board-step", type=Path, help="the board's STEP export with its 3D models: check part heights")
    b.add_argument("--out", required=True, type=Path, help="an empty or new directory for the STLs and case.json")
    a = ap.parse_args(argv)
    if a.board_step and not a.geometry:
        ap.error("--board-step needs --geometry")
    try:
        formats = yaml.safe_load(a.formats.read_text())
        manifest = yaml.safe_load(a.slice_yaml.read_text())
        findings = json.loads(a.findings.read_text())
        geometry = json.loads(a.geometry.read_text()) if a.geometry else None
    except (OSError, ValueError, yaml.YAMLError) as e:
        print(f"bread_case: {e}", file=sys.stderr)
        return 2
    if a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())):
        print(f"bread_case: {a.out} is not an empty directory", file=sys.stderr)
        return 2
    measured, orphans, declared, heights = {}, [], {}, None
    try:
        declared = hts.declared(manifest)
        if geometry is not None:
            unknown = sorted(set(declared) - {f["ref"] for f in geometry.get("fps", [])})
            if unknown:
                raise ValueError(f"hardware.heights names {', '.join(unknown)}, which the board has no part for")
        if a.board_step:
            measured, orphans = hts.measure(a.board_step, geometry)
        if geometry is not None:
            # the taller of the model and the declaration: a stale or short declaration never hides a model
            heights = {ref: h for ref, (_, h, _, _) in measured.items()}
            for ref, h in declared.items():
                heights[ref] = max(h, heights.get(ref, 0.0))
    except (OSError, TypeError, ValueError) as e:
        print(f"bread_case: {e}", file=sys.stderr)
        return 2
    try:
        plan, parts = build_slice(formats, manifest, findings, geometry, heights, hts.covering(measured))
    except (BadInput, RuntimeError) as e:
        print(f"bread_case: {e}", file=sys.stderr)
        return 2
    except NoCase as e:
        print("no case:", *e.reasons, sep="\n  ", file=sys.stderr)
        try:
            a.out.mkdir(parents=True, exist_ok=True)
            (a.out / "case.json").write_text(json.dumps({"case": None, "reasons": e.reasons}, indent=1) + "\n")
        except OSError as w:
            print(f"bread_case: {w}", file=sys.stderr)
            return 2
        return 1
    report = {
        "case": sorted(parts),
        "pattern": plan.pattern,
        "form_factor": plan.form_factor,
        "core": plan.core,
        "board_t": plan.board_t,
        "params": asdict(plan.params),
        "board_probed": geometry is not None,
        "legend": _legend_report(plan, manifest, geometry, findings, heights, hts.covering(measured)),
        "notches": {
            ref: {"A": [round(a0, 3), round(a1, 3)], "N_top": "full" if n is None else round(n, 3)}
            for ref, (a0, a1, n) in notches(plan.params, findings, geometry, heights, hts.covering(measured)).items()
        },
    }
    if geometry is not None:
        unmeasured = [r for r in hts.bodies(geometry) if r not in (heights or {})]
        report["heights"] = {
            "measured": {r: h for r, (_, h, _, _) in sorted(measured.items())},
            "declared": dict(sorted(declared.items())),
            "unmeasured": unmeasured,
            "unmatched_models": orphans,
        }
    # every part with a body has a height, measured or declared, and every model is on a part: none can stand past
    # the roof unseen
    report["height_checked"] = (
        bool(a.board_step) and not report["heights"]["unmeasured"] and not report["heights"]["unmatched_models"]
    )
    written = []
    try:
        a.out.mkdir(parents=True, exist_ok=True)
        for name, shape in parts.items():
            written.append(a.out / f"{name}.stl")
            if not export_stl(shape, str(written[-1]), tolerance=0.01, angular_tolerance=0.1):
                raise OSError(f"could not write {name}.stl")
        written.append(a.out / "case.json")
        written[-1].write_text(json.dumps(report, indent=1) + "\n")
    except OSError as w:
        for f in written:  # no partial case: only the files this run wrote, in a directory it found empty
            f.unlink(missing_ok=True)
        print(f"bread_case: {w}", file=sys.stderr)
        return 2
    print(f"case: {', '.join(sorted(parts))} -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
