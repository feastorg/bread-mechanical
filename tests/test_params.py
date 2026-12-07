# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""The case's inputs come from the format table and the core alone: no board file, no board name."""

import copy
from pathlib import Path

import pytest
import yaml

from bread_case.params import template

FORMATS = yaml.safe_load((Path(__file__).parent / "data" / "bread-infra-v1.6.0-formats.yaml").read_text())


def test_s_template_in_the_slot_frame():
    p = template(FORMATS, "slice-S-v0", "nano")
    # bus row 3.6 from the bus edge, pin row at E 12.7: the bus edge at E 9.1; 70 x 100, centred on the row
    assert p.board_E == [9.1, 79.1]
    assert p.board_A == [-50.0, 50.0]
    assert p.holes == [[14.1, -45.0], [14.1, 45.0], [74.1, -45.0], [74.1, 45.0]]
    assert p.ret_A == [-56.4, 56.4]
    # nano core: footprint at x 20.01, USB face 7.62 along: E 36.73, rounded to the 0.1 port step
    assert p.usb_ports == [["-A", 36.7, 13.35, -0.12, 18.28, 1.5]]
    assert p.status_x == 50.5


def test_l_template():
    p = template(FORMATS, "slice-L-v0", "pico")
    assert p.board_E == [9.1, 109.1]
    assert p.board_A == [-50.0, 95.0]
    assert p.ret_A == [-56.4, 101.4]
    assert p.usb_ports == []  # no case MCU access for a Pico yet


def test_unknown_pattern_is_refused():
    with pytest.raises(ValueError, match="no case"):
        template(FORMATS, "slice-X-v9", "nano")


def test_usb_follows_the_core_table():
    f = copy.deepcopy(FORMATS)
    f["formats"]["slice-S-v0"]["cores"]["nano"]["parts"]["mcu"]["at"][0] += 10.0
    assert template(f, "slice-S-v0", "nano").usb_ports[0][1] == 46.7


def test_usb_facing_no_long_wall_is_refused():
    f = copy.deepcopy(FORMATS)
    f["formats"]["slice-S-v0"]["cores"]["nano"]["parts"]["mcu"]["at"][2] = 90
    with pytest.raises(ValueError, match="neither long wall"):
        template(f, "slice-S-v0", "nano")


def test_rotation_within_the_format_tolerance():
    f = copy.deepcopy(FORMATS)
    mcu = f["formats"]["slice-S-v0"]["cores"]["nano"]["parts"]["mcu"]
    mcu["at"][2] = 0.05  # inside the core's rot tolerance 0.1
    # the receptacle swings 41.91 x sin 0.05 deg = 0.037 along E: 36.766, port step 0.1
    assert template(f, "slice-S-v0", "nano").usb_ports[0][:2] == ["-A", 36.8]
    mcu["at"][2] = 0.2
    with pytest.raises(ValueError, match="neither long wall"):
        template(f, "slice-S-v0", "nano")


def test_usb_facing_plus_a_is_refused():
    f = copy.deepcopy(FORMATS)
    f["formats"]["slice-S-v0"]["cores"]["nano"]["parts"]["mcu"]["at"][2] = 180
    with pytest.raises(ValueError, match="faces \\+A"):
        template(f, "slice-S-v0", "nano")


def test_unknown_core_version_is_refused():
    with pytest.raises(ValueError, match="no core version 'v9'"):
        template(FORMATS, "slice-S-v0", "nano", core="v9")


def test_back_side_mcu_is_refused():
    f = copy.deepcopy(FORMATS)
    f["formats"]["slice-S-v0"]["cores"]["nano"]["parts"]["mcu"]["side"] = "B"
    with pytest.raises(ValueError, match="side B"):
        template(f, "slice-S-v0", "nano")


def test_missing_core_is_refused():
    f = copy.deepcopy(FORMATS)
    del f["formats"]["slice-L-v0"]["cores"]["nano"]
    with pytest.raises(ValueError, match="no 'nano' core"):
        template(f, "slice-L-v0", "nano")
