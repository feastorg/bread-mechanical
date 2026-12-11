# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""Panel notches: the case's response to an excepted zones.front_edge finding (bread-infra front-panel.md)."""

import pytest
from test_probe import FORMATS, MANIFEST, board, fp

from bread_case import case, probe
from bread_case.slice import NOTCH_CLEAR, NoCase, build_slice, notches

# a jack on the S board, its courtyard from x 60 to 92: 21.7 past W + 0.3, as the AQ boards' BNC; off the bus row
# (y 50), so a flipped A would show
JACK = fp("J9", "BNC", 60.0, 52.0, 92.0, 66.0)
MODEL = frozenset({"J9"})  # the jack's height came from its 3D model


def finding(level, ref="J9"):
    return [{"item": f"zones.front_edge:{ref}", "level": level, "msg": "in front_edge"}]


@pytest.fixture(scope="module")
def template():
    return build_slice(FORMATS, MANIFEST, [])


def test_an_unexcepted_part_past_the_face_refuses_the_case():
    with pytest.raises(NoCase, match="zones.front_edge:J9"):
        build_slice(FORMATS, MANIFEST, finding("finding"), board(JACK))


def test_the_notch_follows_the_courtyard_and_the_height(template):
    p, _ = template
    ((a0, a1, n_top),) = notches(p.params, finding("excepted"), board(JACK), {"J9": 14.85}, MODEL).values()
    assert (a0, a1) == pytest.approx((52.0 - 50.0 - NOTCH_CLEAR, 66.0 - 50.0 + NOTCH_CLEAR))  # bus row at y 50
    assert n_top == pytest.approx(p.params.board_top_N + 14.85 + NOTCH_CLEAR)
    assert notches(p.params, finding("excepted"), board(JACK)) == {"J9": (a0, a1, None)}  # no height: full
    # a declared height with no model behind it could be short: full height
    assert notches(p.params, finding("excepted"), board(JACK), {"J9": 5.0}) == {"J9": (a0, a1, None)}


def test_the_notched_panel_clears_the_part_and_the_blank_one_does_not(template):
    p, parts = template
    g = board(JACK)
    hits = probe.clashes(p.params, parts, g, {"J9": 14.85})
    assert any(h.startswith("J9 (BNC) meets the panel") for h in hits)  # the blank panel
    cut = notches(p.params, finding("excepted"), g, {"J9": 14.85}, MODEL)
    assert probe.clashes(p.params, case.build(p.params, notches=list(cut.values())), g, {"J9": 14.85}, cut) == []


def test_an_excepted_part_builds_with_a_notched_panel(template):
    _, blank = template
    for heights in ({"J9": 14.85}, None):  # a height, or a full-height notch
        _, parts = build_slice(FORMATS, MANIFEST, finding("excepted"), board(JACK), heights, MODEL)
        assert parts["panel"].volume < blank["panel"].volume - 1.0
    _, low = build_slice(FORMATS, MANIFEST, finding("excepted"), board(JACK), {"J9": 5.0}, MODEL)
    _, full = build_slice(FORMATS, MANIFEST, finding("excepted"), board(JACK), None)
    assert low["panel"].volume > full["panel"].volume  # a short part leaves more of the face


def test_a_notched_part_taller_than_the_case_still_refuses_it():
    with pytest.raises(NoCase, match="J9 \\(BNC\\), 30.0 mm tall, meets the "):  # the roof, above its notch
        build_slice(FORMATS, MANIFEST, finding("excepted"), board(JACK), {"J9": 30.0})


def test_a_short_declaration_cannot_shrink_the_notch_or_the_probe():
    # declared 5 mm, no model: a full-height notch, and the part probed to the roof; it builds, but nothing hides
    _, parts = build_slice(FORMATS, MANIFEST, finding("excepted"), board(JACK), {"J9": 5.0})
    _, full = build_slice(FORMATS, MANIFEST, finding("excepted"), board(JACK), None)
    assert parts["panel"].volume == pytest.approx(full["panel"].volume)


def test_a_bottom_part_past_the_face_has_no_answer():
    under = fp("R9", "R_2512", 60.0, 45.0, 72.0, 55.0, side="B")
    with pytest.raises(NoCase, match="bottom-side part past the front edge"):
        build_slice(FORMATS, MANIFEST, finding("excepted", "R9"), board(under))


def test_a_notch_needs_the_geometry():
    with pytest.raises(NoCase, match="needs the board geometry"):
        build_slice(FORMATS, MANIFEST, finding("excepted"), None)


def test_no_notch_leaves_the_panel_as_it_was(template):
    p, parts = template
    assert case.panel(p.params, notches=[]).volume == pytest.approx(parts["panel"].volume)


# a cable-exit marker, KMLib_Mechanical:Cable_Exit_W5.0mm: its courtyard where a 5 mm cable crosses the front edge
CABLE = {**fp("J9", "Cable_Exit_W5.0mm", 66.0, 60.0, 72.0, 65.0), "placed": False, "pads": []}


def test_a_cable_marker_s_declared_height_sets_its_notch_top(template):
    p, _ = template
    ((a0, a1, n_top),) = notches(p.params, finding("excepted"), board(CABLE), {"J9": 8.16}).values()
    assert (a0, a1) == pytest.approx((60.0 - 50.0 - NOTCH_CLEAR, 65.0 - 50.0 + NOTCH_CLEAR))
    assert n_top == pytest.approx(p.params.board_top_N + 8.16 + NOTCH_CLEAR)  # the cable's top, no model needed
    assert notches(p.params, finding("excepted"), board(CABLE)) == {"J9": (a0, a1, None)}  # undeclared: full


def test_a_cable_marker_builds_with_its_notch_and_a_real_part_still_needs_a_model():
    _, parts = build_slice(FORMATS, MANIFEST, finding("excepted"), board(CABLE), {"J9": 8.16})
    _, full = build_slice(FORMATS, MANIFEST, finding("excepted"), board(CABLE), None)
    assert parts["panel"].volume > full["panel"].volume  # the face stands above the cable
    # the same declaration on a part that is not a marker leaves a full-height notch
    jack = {**CABLE, "lib": "BNC"}
    _, real = build_slice(FORMATS, MANIFEST, finding("excepted"), board(jack), {"J9": 8.16})
    assert real["panel"].volume == pytest.approx(full["panel"].volume)


def test_a_part_named_like_a_marker_is_not_one(template):
    p, _ = template
    for impostor in ({**CABLE, "pads": [["1", 68.0, 62.5]]}, {**CABLE, "placed": True}):  # it has a pad, or is placed
        assert notches(p.params, finding("excepted"), board(impostor), {"J9": 3.0})["J9"][2] is None  # full height
