# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""The panel legend (legend.py): read from slice.yaml, laid out by the board's pads, checked, engraved."""

import pytest
from shapely.geometry import box
from test_probe import FORMATS, MANIFEST, board, fp

from bread_case import case, legend
from bread_case.slice import BadInput, NoCase, build_slice

# a two-pin terminal on the S board, pads 1 and 2 at y 60 and 65 (bus row at y 50: A 10 and 15)
TERM = {**fp("J5", "TerminalBlock", 60.0, 57.0, 68.0, 68.0), "pads": [["1", 64.0, 60.0], ["2", 64.0, 65.0]]}
# a jack whose two mounting tabs share the name MP, at y 56 and 69: a rule spans both, a label ignores them
JACK = {**fp("J6", "Jack", 60.0, 55.0, 68.0, 70.0), "pads": [["1", 64.0, 62.0], ["MP", 64.0, 56.0], ["MP", 64.0, 69.0]]}


def manifest(legend_=None, ident="slice-test"):
    hw = dict(MANIFEST["hardware"])
    if legend_ is not None:
        hw["legend"] = legend_
    return {"id": ident, "hardware": hw}


@pytest.fixture(scope="module")
def c():
    p, _ = build_slice(FORMATS, MANIFEST, [])
    return p, case.Case(p.params)


def test_the_name_defaults_to_the_id():
    assert legend.from_manifest(manifest()) == {"name": "TEST", "groups": [], "declared": False, "name_declared": False}
    assert legend.from_manifest({"hardware": {}}) is None  # no id, no legend: a blank panel
    assert legend.from_manifest(manifest({"groups": []}))["name"] == "TEST"
    assert legend.from_manifest(manifest({"name": "PH"}))["declared"] is True


def test_a_legend_not_in_the_schema_s_shape_is_refused():
    for bad in (
        "text",
        {"groups": [{"refs": ["J5"]}]},
        {"groups": [{"header": "X", "labels": [{"ref": "J5", "text": "LONG"}]}]},
    ):
        with pytest.raises((TypeError, ValueError)):
            legend.from_manifest(manifest(bad))


def test_the_layout_follows_the_pads():
    lg = legend.from_manifest(
        manifest({"groups": [{"header": "IN", "refs": ["J5"], "labels": [{"ref": "J5", "pads": [2], "text": "+"}]}]})
    )
    lay = legend.layout(lg, board(TERM))
    assert lay["headers"] == [(pytest.approx(10.0 - legend.RULE_PAD), pytest.approx(15.0 + legend.RULE_PAD), "IN")]
    assert lay["labels"] == [(pytest.approx(15.0), "+")]
    with pytest.raises(legend.LegendError, match="J9"):
        legend.layout(legend.from_manifest(manifest({"groups": [{"header": "IN", "refs": ["J9"]}]})), board(TERM))
    with pytest.raises(legend.LegendError, match="need the board geometry"):
        legend.layout(lg, None)


def test_pads_that_share_a_name_all_count():
    lg = legend.from_manifest(
        manifest({"groups": [{"header": "IN", "refs": ["J6"], "labels": [{"ref": "J6", "text": "S"}]}]})
    )
    lay = legend.layout(lg, board(JACK))
    assert lay["headers"][0][:2] == (pytest.approx(6.0 - legend.RULE_PAD), pytest.approx(19.0 + legend.RULE_PAD))
    assert lay["labels"] == [(pytest.approx(12.0), "S")]  # the numbered pad only


def test_text_is_set_at_openscad_s_size():
    h = legend._text("H", 3.0)
    assert h.bounds[3] == pytest.approx(3.037 + legend.LG_GROW, abs=0.01)  # cap top, grown


def test_the_probes(c):
    _, cs = c
    assert legend.problems(cs, box(0.0, 8.0, 10.0, 9.0)) == []  # 1.0 thick, on the face
    assert any("thinner" in r for r in legend.problems(cs, box(0.0, 8.0, 10.0, 8.5)))  # 0.5 thick
    assert any("off the readable face" in r for r in legend.problems(cs, box(0.0, 0.0, 10.0, 2.0)))  # in the slot
    # at OpenSCAD's size a slash passes, as in panel.scad
    assert (
        legend.problems(cs, legend._place(legend._text("I/O", legend.LG_SIZE), 0.0, 14.0, "center", "baseline")) == []
    )


def test_a_name_that_does_not_fit(c):
    _, cs = c
    long_id = manifest(ident="slice-temp-nano-s2l")
    drawn, report = legend.plan(cs, long_id, None)
    assert drawn is None and "off the readable face" in report["skipped"]  # not asked for: left off
    with pytest.raises(legend.LegendError, match="off the readable face"):  # asked for: refused
        legend.plan(cs, manifest({"name": "TEMP-NANO-S2L"}), None)
    # a declared legend that leaves out its name: the id's is not asked for either, and is left off
    drawn, report = legend.plan(cs, manifest({"groups": []}, ident="slice-temp-nano-s2l"), None)
    assert drawn is None and report["skipped_name"] == "TEMP-NANO-S2L"


def test_the_legend_is_engraved_on_the_panel():
    _, blank = build_slice(FORMATS, MANIFEST, [])  # no id, no legend
    _, named = build_slice(FORMATS, manifest(), [])
    m = manifest({"groups": [{"header": "IN", "refs": ["J5"], "labels": [{"ref": "J5", "text": "+-"}]}]})
    _, full = build_slice(FORMATS, m, [], board(TERM))
    assert blank["panel"].volume > named["panel"].volume > full["panel"].volume
    assert blank["tray"].volume == pytest.approx(full["tray"].volume)  # the panel alone changes
    # the cut is in the face: E from fas_E1 - DEPTH to fas_E1, nothing behind it
    p, _ = build_slice(FORMATS, MANIFEST, [])
    face_E = case.Case(p.params).fas_E1
    cut = (blank["panel"] - named["panel"]).bounding_box()
    assert cut.min.X == pytest.approx(face_E - legend.DEPTH, abs=1e-3) and cut.max.X == pytest.approx(face_E, abs=1e-3)


def test_a_declared_legend_that_cannot_be_laid_out_refuses_the_case():
    with pytest.raises(NoCase, match="J9"):
        build_slice(FORMATS, manifest({"groups": [{"header": "IN", "refs": ["J9"]}]}), [], board(TERM))
    with pytest.raises(BadInput):
        build_slice(FORMATS, manifest("text"), [], board(TERM))
