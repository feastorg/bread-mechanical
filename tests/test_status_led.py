# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""The status window follows a board's LED where the board excepts core.led (bread-mechanical#25)."""

import pytest
from test_probe import FORMATS, MANIFEST, board, fp

from bread_case import case
from bread_case.slice import NoCase, build_slice


def led(x=50.5, y=1.45, rot=270.0, side="F", lib="WS2812B-4020"):
    """D1 with its footprint origin at (x, y): the core v1 LED at x 50.5, y 1.45, facing out of the -A edge."""
    return fp("D1", lib, x - 1.0, y - 0.8, x + 1.0, y + 2.0, side=side, x=x, y=y, rot=rot)


EXCEPTED = [{"item": "core.led", "level": "excepted", "msg": "D1 moved"}]
MANIFEST_V1 = {"hardware": {**MANIFEST["hardware"], "core": "v1"}}


def _volume(shape) -> float:
    return shape.volume if shape is not None else 0.0  # build123d gives None for an empty intersection


def window_checks(p, tray):
    """The contract's status checks (tests/contract/spec.py) at the window's place: the light path is clear of the
    tray, and a ring of wall stands round the window. Returns (mm3 of tray in the light path, mm3 of each wall check
    box that is wall, as a fraction)."""
    c = case.Case(p)
    se, (n0, n1), w = c.status_E, c.status_N, c.status_w
    path = case.box(
        (se - w / 2 + 0.05, se + w / 2 - 0.05), (c.case_A[0] - 1.0, p.board_A[0] + 0.6), (n0 + 0.05, n1 - 0.05)
    )
    blocked = _volume(tray & path)
    ring = []
    for el, eh, nl, nh in ((-w / 2 - 1.0, -w / 2 - 0.5, n0, n1), (w / 2 + 0.5, w / 2 + 1.0, n0, n1),
                           (-w / 2, w / 2, n1 + 0.5, n1 + 1.0), (-w / 2, w / 2, n0 - 1.0, n0 - 0.5)):  # fmt: skip
        b = case.box((se + el, se + eh), (c.case_A[0] + 0.1, c.case_A[0] + 1.9), (nl, nh))
        ring.append(_volume(tray & b) / b.volume)
    return blocked, ring


def test_the_window_follows_a_moved_led():
    p, parts = build_slice(FORMATS, MANIFEST_V1, EXCEPTED, board(led(x=40.0)))
    assert case.Case(p.params).status_E == pytest.approx(p.params.board_E[0] + 40.0)
    blocked, ring = window_checks(p.params, parts["tray"])
    assert blocked < 1e-6 and all(r > 0.999 for r in ring)


def test_without_the_exception_the_window_is_at_the_core_s_place():
    p, parts = build_slice(FORMATS, MANIFEST_V1, [], board(led()))
    assert p.params.status_x == pytest.approx(50.5) and p.params.status_w == 3.5
    blocked, ring = window_checks(p.params, parts["tray"])
    assert blocked < 1e-6 and all(r > 0.999 for r in ring)


def test_an_led_moved_without_the_exception_refuses_the_case():
    moved = [{"item": "core.led", "level": "finding", "msg": "D1 at x 40.0"}]
    with pytest.raises(NoCase, match="core.led"):
        build_slice(FORMATS, MANIFEST_V1, moved, board(led(x=40.0)))


@pytest.mark.parametrize(
    "part, reason",
    [
        (led(x=40.0, y=5.0), "from the -A edge"),  # back from the edge
        (led(x=40.0, rot=90.0), "facing out of the -A edge"),  # turned round
        (led(x=40.0, side="B"), "facing out of the -A edge"),  # under the board
        (led(x=40.0, lib="WS2812-5050-4PIN"), "not a side-emitting LED"),  # another LED
        (led(x=60.0), "the panel opening"),  # under the panel
    ],
)
def test_an_led_the_wall_cannot_reach_refuses_the_case(part, reason):
    with pytest.raises(NoCase, match=reason):
        build_slice(FORMATS, MANIFEST_V1, EXCEPTED, board(part))


def test_the_window_keeps_off_the_usb_port():
    p, _ = build_slice(FORMATS, MANIFEST_V1, [])
    ((_, e, w, *_),) = [u for u in p.params.usb_ports if u[0] == "-A"]
    x = e - p.params.board_E[0] + w / 2  # the LED over the port's +E edge
    with pytest.raises(NoCase, match="the USB port"):
        build_slice(FORMATS, MANIFEST_V1, EXCEPTED, board(led(x=x)))
    # just past the port and its 1.0 of wall, the window is still behind the seated plug's cover (1.5 past the port)
    near = e - p.params.board_E[0] + w / 2 + 3.5 / 2 + 1.2
    with pytest.raises(NoCase, match="the USB port"):
        build_slice(FORMATS, MANIFEST_V1, EXCEPTED, board(led(x=near)))
    clear = e - p.params.board_E[0] + w / 2 + case.PLUG_MARGIN + 3.5 / 2 + 1.05
    build_slice(FORMATS, MANIFEST_V1, EXCEPTED, board(led(x=clear)))


def test_the_window_needs_the_geometry():
    with pytest.raises(NoCase, match="needs the board geometry"):
        build_slice(FORMATS, MANIFEST_V1, EXCEPTED, None)
