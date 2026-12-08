# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""Part heights: measured from a board's STEP export, declared in slice.yaml, and checked against the case."""

import json
from pathlib import Path

import pytest
import yaml
from build123d import Box, Compound, Pos, export_step
from test_probe import FORMATS, MANIFEST, board, fp

from bread_case import heights, probe
from bread_case.__main__ import main

OFF = (122.6, -139.8)  # where a KiCad export puts the board's minimum corner; any offset will do


def step(tmp_path, *parts, size=(70.0, 100.0), t=1.51):
    """A board STEP as KiCad writes one: the board body, from z 0 to t, and each part's model, labelled by its
    model name. parts: (name, x0, y0, x1, y1, z0, z1) in the board frame, z from the body's bottom."""
    kids = [Pos(OFF[0] + size[0] / 2, OFF[1] + size[1] / 2, t / 2) * Box(size[0], size[1], t)]
    kids[0].label = "BREAD_Slice_PCB"
    for name, x0, y0, x1, y1, z0, z1 in parts:
        b = Pos(OFF[0] + (x0 + x1) / 2, OFF[1] + (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)
        b.label = name
        kids.append(b)
    path = tmp_path / "board.step"
    export_step(Compound(children=kids, label="board"), str(path))
    return path


def test_models_are_matched_to_footprints_and_measured(tmp_path):
    g = board(fp("U1", "SOIC-8", 30.0, 60.0, 36.0, 66.0), fp("C9", "C_1206", 40.0, 10.0, 44.0, 14.0, side="B"))
    s = step(
        tmp_path,
        ("SOIC-8", 30.5, 60.5, 35.5, 65.5, 1.51, 3.26),  # 1.75 tall
        ("C_1206", 40.5, 10.5, 43.5, 13.5, -1.2, 0.0),  # 1.2 under the board
        ("stray", 60.0, 80.0, 61.0, 81.0, 1.51, 2.0),  # over no footprint
    )
    measured, orphans = heights.measure(s, g)
    assert measured["U1"][:3] == ("F", pytest.approx(1.75, abs=1e-3), "SOIC-8")
    assert measured["C9"][:3] == ("B", pytest.approx(1.2, abs=1e-3), "C_1206")
    assert heights.covering(measured) == {"U1", "C9"}  # each model fills most of its courtyard box
    assert orphans == ["stray at x 60.5, y 80.5"]


def test_a_step_without_the_board_is_refused(tmp_path):
    with pytest.raises(ValueError, match="no board body"):
        heights.measure(step(tmp_path, size=(70.0, 80.0)), board())


def test_declared_heights_are_checked():
    assert heights.declared({"hardware": {"heights": {"J3": 45, "U1": 18.5}}}) == {"J3": 45.0, "U1": 18.5}
    assert heights.declared({"hardware": {}}) == {}
    for bad in ({"J3": 0}, {"J3": -2}, {"J3": "45"}, {"J3": True}, [45]):
        with pytest.raises((TypeError, ValueError)):
            heights.declared({"hardware": {"heights": bad}})


def test_only_placed_parts_with_a_body_need_a_height():
    g = board(fp("JP1", "SolderJumper", 30.0, 60.0, 32.0, 62.0))
    g["fps"][-1]["placed"] = False
    assert heights.bodies(g) == ["A1", "U1"]  # not the bus socket J1, the hole H1 or the jumper


@pytest.fixture(scope="module")
def template_case():
    from bread_case.slice import build_slice

    return build_slice(FORMATS, MANIFEST, [])


def test_a_part_taller_than_the_case_meets_it(template_case):
    p, parts = template_case
    g = board()
    assert probe.clashes(p.params, parts, g, {"U1": 21.0}) == []  # under the roof (21.57 above the board)
    hits = probe.clashes(p.params, parts, g, {"U1": 45.0})
    assert hits and all(h.startswith("U1 (SOIC-8), 45.0 mm tall, meets the tray") for h in hits)


def test_a_nano_taller_than_the_case_meets_it(template_case):
    p, parts = template_case
    assert probe.clashes(p.params, parts, board(), {"A1": 20.82}) == []  # the socketed Nano, measured
    assert any("A1 (Arduino_Nano_Headers), 30.0 mm tall, module meets" in h for h in
               probe.clashes(p.params, parts, board(), {"A1": 30.0}))  # fmt: skip


def test_a_bottom_part_deeper_than_the_lid_meets_it(template_case):
    p, parts = template_case
    g = board(fp("C9", "C_1206", 40.0, 30.0, 44.0, 34.0, side="B"))
    assert probe.clashes(p.params, parts, g, {"C9": 2.0}) == []
    assert any(
        h.startswith("C9 (C_1206), 6.0 mm tall, meets the lid") for h in probe.clashes(p.params, parts, g, {"C9": 6.0})
    )


def _run(tmp_path, manifest, geometry, *extra):
    (tmp_path / "slice.yaml").write_text(yaml.safe_dump(manifest))
    (tmp_path / "findings.json").write_text("[]")
    (tmp_path / "geometry.json").write_text(json.dumps(geometry))
    formats = Path(__file__).parent / "data" / "bread-infra-v1.6.0-formats.yaml"
    argv = ["build", "--formats", str(formats), "--slice-yaml", str(tmp_path / "slice.yaml"), "--findings",
            str(tmp_path / "findings.json"), "--geometry", str(tmp_path / "geometry.json"), *extra,
            "--out", str(tmp_path / "out")]  # fmt: skip
    return main(argv)


def test_the_build_reports_heights_and_says_when_every_part_has_one(tmp_path):
    s = step(tmp_path, ("SOIC-8", 30.5, 60.5, 35.5, 65.5, 1.51, 3.26))
    m = {"hardware": {**MANIFEST["hardware"], "heights": {"A1": 20.8}}}
    assert _run(tmp_path, m, board(), "--board-step", str(s)) == 0
    report = json.loads((tmp_path / "out" / "case.json").read_text())
    assert report["heights"]["measured"] == {"U1": pytest.approx(1.75, abs=1e-3)}
    assert report["heights"]["declared"] == {"A1": 20.8}
    assert report["heights"]["unmeasured"] == [] and report["height_checked"] is True


def test_a_model_on_no_part_leaves_heights_unchecked(tmp_path):
    s = step(tmp_path, ("SOIC-8", 30.5, 60.5, 35.5, 65.5, 1.51, 3.26), ("stray", 60.0, 80.0, 61.0, 81.0, 1.51, 40.0))
    m = {"hardware": {**MANIFEST["hardware"], "heights": {"A1": 20.8}}}
    assert _run(tmp_path, m, board(), "--board-step", str(s)) == 0
    report = json.loads((tmp_path / "out" / "case.json").read_text())
    assert report["heights"]["unmatched_models"] == ["stray at x 60.5, y 80.5"] and report["height_checked"] is False


def test_a_part_with_no_height_leaves_heights_unchecked(tmp_path):
    s = step(tmp_path)
    assert _run(tmp_path, MANIFEST, board(), "--board-step", str(s)) == 0
    report = json.loads((tmp_path / "out" / "case.json").read_text())
    assert report["heights"]["unmeasured"] == ["A1", "U1"] and report["height_checked"] is False


def test_a_declared_height_too_tall_refuses_the_case(tmp_path):
    m = {"hardware": {**MANIFEST["hardware"], "heights": {"U1": 45}}}
    assert _run(tmp_path, m, board(), "--board-step", str(step(tmp_path))) == 1
    assert "U1 (SOIC-8), 45.0 mm tall" in json.loads((tmp_path / "out" / "case.json").read_text())["reasons"][0]


def test_a_declared_height_for_no_part_is_bad_input(tmp_path):
    m = {"hardware": {**MANIFEST["hardware"], "heights": {"J99": 4}}}
    assert _run(tmp_path, m, board()) == 2


def test_board_step_needs_geometry(capsys):
    with pytest.raises(SystemExit):
        main(["build", "--formats", "f", "--slice-yaml", "s", "--findings", "j", "--board-step", "b", "--out", "o"])
    assert "--board-step needs --geometry" in capsys.readouterr().err


def test_a_short_declaration_does_not_hide_a_tall_model(tmp_path):
    s = step(tmp_path, ("SOIC-8", 30.5, 60.5, 35.5, 65.5, 1.51, 46.51))  # 45 tall
    m = {"hardware": {**MANIFEST["hardware"], "heights": {"U1": 2, "A1": 20.8}}}
    assert _run(tmp_path, m, board(), "--board-step", str(s)) == 1
    assert "U1 (SOIC-8), 45.0 mm tall" in json.loads((tmp_path / "out" / "case.json").read_text())["reasons"][0]


def test_a_model_on_a_mounting_hole_is_unmatched(tmp_path):
    s = step(tmp_path, ("tall", 1.0, 1.0, 9.0, 9.0, 1.51, 46.51))  # over H1 only
    m = {"hardware": {**MANIFEST["hardware"], "heights": {"A1": 20.8, "U1": 1.0}}}
    assert _run(tmp_path, m, board(), "--board-step", str(s)) == 0
    report = json.loads((tmp_path / "out" / "case.json").read_text())
    assert report["heights"]["unmatched_models"] == ["tall at x 5.0, y 5.0"] and report["height_checked"] is False


def test_a_part_with_pads_but_no_courtyard_needs_a_height():
    g = board(fp("HS1", "Heatsink_Pad", 40.0, 60.0, 44.0, 64.0))
    g["fps"][-1]["loops"], g["fps"][-1]["loop_sides"], g["fps"][-1]["box_from"] = None, None, "pads"
    assert "HS1" in heights.bodies(g)


def test_a_neighbour_s_model_does_not_stand_for_a_part(tmp_path):
    # J9's own model is missing; a short model beside it reaches into its courtyard and is its best match
    g = board(fp("J9", "BNC", 60.0, 52.0, 92.0, 66.0))
    measured, _ = heights.measure(step(tmp_path, ("R_0805", 60.5, 52.5, 63.0, 54.0, 1.51, 2.1)), g)
    assert measured["J9"][1] == pytest.approx(0.59, abs=1e-3)  # matched, but
    assert "J9" not in heights.covering(measured)  # not its own height: a notch for it stays full height
