# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""Every part is one valid, closed solid across the interface's board thickness range."""

from pathlib import Path

import pytest
import yaml

from bread_case import case
from bread_case.params import template

FORMATS = yaml.safe_load((Path(__file__).parent / "data" / "bread-infra-v1.6.0-formats.yaml").read_text())


@pytest.mark.parametrize("pattern", ["slice-S-v0", "slice-L-v0"])
@pytest.mark.parametrize("board_t", [1.4, 1.6, 1.8])
def test_parts_are_closed_solids(pattern, board_t):
    parts = case.build(template(FORMATS, pattern, "nano", board_t=board_t))
    assert set(parts) == {"tray", "lid", "panel", "usb_plug"}
    for name, s in parts.items():
        assert s.is_valid, name
        assert s.is_manifold, name
        assert len(s.solids()) == 1, name


def test_lid_follows_the_board():
    f = template(FORMATS, "slice-S-v0", "nano", board_t=1.6)
    g = template(FORMATS, "slice-S-v0", "nano", board_t=1.8)
    assert case.lid(g).bounding_box().min.Z == pytest.approx(case.lid(f).bounding_box().min.Z - 0.2, abs=1e-6)
    assert case.tray(g).bounding_box().max.Z == pytest.approx(case.tray(f).bounding_box().max.Z, abs=1e-6)
