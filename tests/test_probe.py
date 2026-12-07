# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""The board's own parts against its case, on a synthetic S template board in the format check's geometry shape
(bread-infra validate_board.board_geometry: board frame, x from the bus edge, y up from the -A edge)."""

import copy
from pathlib import Path

import pytest
import yaml

from bread_case import case, probe
from bread_case.slice import BadInput, NoCase, build_slice

FORMATS = yaml.safe_load((Path(__file__).parent / "data" / "bread-infra-v1.6.0-formats.yaml").read_text())
MANIFEST = {
    "hardware": {
        "pcb": {"thickness": "1.6mm"},
        "mounting": {"pattern": "slice-S-v0"},
        "mcu": {"form_factor": "nano"},
        "core": "v1",
    }
}


def rect(x0, y0, x1, y1):
    """A closed courtyard loop, as board_geometry writes one: a list of edges."""
    pts = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    return [[a, b] for a, b in zip(pts, pts[1:] + pts[:1], strict=True)]


def fp(ref, lib, x0, y0, x1, y1, side="F", x=None, y=None, rot=0.0, tht_box=None, other=None):
    """A footprint with one courtyard on its own side; other is a courtyard box on the far side."""
    loops, sides = [rect(x0, y0, x1, y1)], [side]
    if other:
        loops.append(rect(*other))
        sides.append("B" if side == "F" else "F")
    return {
        "ref": ref, "lib": lib, "x": x0 if x is None else x, "y": y0 if y is None else y, "rot": rot, "side": side,
        "tht": tht_box is not None, "both_sides": tht_box is not None or other is not None,
        "box": [x0, y0, x1, y1], "box_from": "courtyard", "loops": loops, "loop_sides": sides, "tht_box": tht_box,
    }  # fmt: skip


def board(*extra):
    """The template: outline, four holes, the bus socket (row at 3.6, 50), the Nano at its core place, a part."""
    return {
        "size": [70.0, 100.0],
        "corner_r": 5.0,
        "holes": [[5.0, 5.0, 5.0], [5.0, 95.0, 5.0], [65.0, 5.0, 5.0], [65.0, 95.0, 5.0]],
        "bus": {"ref": "J1", "x": 3.6, "y": 50.0},
        "fps": [
            fp("J1", "PinSocket_1x10_P2.54mm_Horizontal", -6.9, 37.0, 4.6, 63.0),
            fp("A1", "Arduino_Nano_Headers", 18.0, -2.0, 38.0, 45.0, x=20.01, y=42.36),
            fp("U1", "SOIC-8", 30.0, 60.0, 36.0, 66.0),
            {**fp("H1", "MountingHole_5mm", 0.0, 0.0, 10.0, 10.0), "placed": False},  # as KiCad marks a hole
            *extra,
        ],
    }


@pytest.fixture(scope="module")
def template_case():
    p, parts = build_slice(FORMATS, MANIFEST, [])
    return p, parts


def test_the_template_board_fits(template_case):
    p, parts = template_case
    assert probe.clashes(p.params, parts, board()) == []


def test_a_part_in_a_corner_tower_is_named(template_case):
    p, parts = template_case
    hits = probe.clashes(p.params, parts, board(fp("J9", "TerminalBlock", 62.0, 1.0, 69.0, 9.0)))
    assert any(h.startswith("J9 (TerminalBlock) meets the tray") for h in hits)
    # over the far mounting hole, it meets the lid's spigot too, which stands 0.4 above the board
    assert any(h.startswith("J9 (TerminalBlock) meets the lid") for h in hits)


def test_a_bottom_part_under_a_boss_meets_the_lid(template_case):
    p, parts = template_case
    hits = probe.clashes(p.params, parts, board(fp("C9", "C_1206", 3.0, 93.0, 7.0, 97.0, side="B")))
    assert any(h.startswith("C9 (C_1206) meets the lid") for h in hits)


def test_a_loose_courtyard_is_taken_as_its_hull():
    loose = [[[0, 0], [4, 0]], [[0, 3], [0, 0]], [[4, 0], [4, 3]], [[4, 3], [0, 3]]]  # out of order
    out = probe.outlines({"loops": [loose], "loop_sides": ["F"]})
    assert out[0][0] == "F" and sorted(out[0][1]) == [(0, 0), (0, 3), (4, 0), (4, 3)]


def test_a_courtyard_that_crosses_itself_is_still_probed(template_case):
    p, parts = template_case
    bow = [[62.0, 1.0], [69.0, 9.0], [69.0, 1.0], [62.0, 9.0]]  # a bow-tie: its signed area is zero
    part = fp("J9", "TerminalBlock", 62.0, 1.0, 69.0, 9.0)
    part["loops"] = [[[a, b] for a, b in zip(bow, bow[1:] + bow[:1], strict=True)]]
    assert any(h.startswith("J9 (TerminalBlock) meets the tray") for h in probe.clashes(p.params, parts, board(part)))


def test_only_the_bus_socket_is_skipped(template_case):
    p, parts = template_case
    hits = probe.clashes(p.params, parts, board(fp("J8", "PinSocket_1x10_P2.54mm_Vertical", 62.0, 1.0, 69.0, 9.0)))
    assert any(h.startswith("J8 ") for h in hits)


def test_a_top_part_s_bottom_courtyard_meets_the_lid(template_case):
    p, parts = template_case
    # the C9 courtyard of the test above, drawn as the far-side courtyard of a top-side part away from any feature
    hits = probe.clashes(
        p.params, parts, board(fp("J7", "SMA_Edge", 20.0, 70.0, 26.0, 76.0, other=(3.0, 93.0, 7.0, 97.0)))
    )
    assert any(h.startswith("J7 (SMA_Edge) [1] bottom courtyard meets the lid") for h in hits)
    # on its own side only, as before, it passes: the case the probe used to miss
    alone = board(fp("J7", "SMA_Edge", 20.0, 70.0, 26.0, 76.0))
    assert probe.clashes(p.params, parts, alone) == []


def test_through_hole_leads_meet_the_lid(template_case):
    p, parts = template_case
    hits = probe.clashes(
        p.params, parts, board(fp("J6", "Header", 20.0, 70.0, 26.0, 76.0, tht_box=[3.0, 93.0, 7.0, 97.0]))
    )
    assert any(h.startswith("J6 (Header) lead box meets the lid") for h in hits)
    assert probe.clashes(p.params, parts, board(fp("J6", "Header", 20.0, 70.0, 26.0, 76.0))) == []


def test_a_nano_on_the_back_refuses_the_case(template_case):
    p, parts = template_case
    g = board()
    g["fps"][1]["side"] = "B"
    g["fps"][1]["loop_sides"] = ["B"]
    assert any("A1 (Arduino_Nano_Headers) is on the back" in h for h in probe.clashes(p.params, parts, g))


def test_geometry_without_loop_sides_is_bad_input():
    g = copy.deepcopy(board())
    for f in g["fps"]:
        del f["loop_sides"]
    with pytest.raises(BadInput):
        build_slice(FORMATS, MANIFEST, [], g)


def test_old_geometry_is_bad_input_even_where_no_part_has_loops():
    g = copy.deepcopy(board())
    g["fps"] = [f for f in g["fps"] if f["ref"] in ("J1", "H1")]  # only parts the probe skips or models itself
    for f in g["fps"]:
        del f["loop_sides"], f["tht_box"]
    with pytest.raises(BadInput):
        build_slice(FORMATS, MANIFEST, [], g)


def test_build_slice_refuses_a_board_that_does_not_fit():
    with pytest.raises(NoCase, match="J9"):
        build_slice(FORMATS, MANIFEST, [], board(fp("J9", "TerminalBlock", 62.0, 1.0, 69.0, 9.0)))


def test_a_board_without_its_bus_socket_is_bad_input():
    g = copy.deepcopy(board())
    g["bus"] = None
    with pytest.raises(BadInput):
        build_slice(FORMATS, MANIFEST, [], g)


def test_no_geometry_no_probe():
    p, parts = build_slice(FORMATS, MANIFEST, [], None)
    assert set(parts) == {"tray", "lid", "panel", "usb_plug"} and p.pattern == "slice-S-v0"


def test_a_failed_boolean_raises(monkeypatch, template_case):
    p, parts = template_case

    class Failed:
        def __init__(self, *a):
            pass

        def Build(self):
            pass

        def IsDone(self):
            return False

    monkeypatch.setattr(probe, "BRepAlgoAPI_Common", Failed)
    with pytest.raises(RuntimeError, match="boolean failed"):
        probe.clashes(p.params, parts, board())


def test_the_case_is_unchanged_by_probing(template_case):
    p, parts = template_case
    before = {k: round(v.volume, 3) for k, v in parts.items()}
    probe.clashes(p.params, parts, board())
    assert {k: round(v.volume, 3) for k, v in parts.items()} == before
    assert case.Case(p.params).case_E0 == pytest.approx(7.0)
