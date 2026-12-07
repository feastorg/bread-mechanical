# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""An empty probe must not pass on a boolean that failed: OCCT's intersection returns None for both."""

import sys
from pathlib import Path

import pytest

from bread_case import case

sys.path.insert(0, str(Path(__file__).parent / "contract"))
import models


class SilentFailure:
    """A shape whose intersection comes back None, as a failed OCCT boolean does."""

    def __init__(self, shape):
        self.shape = shape

    def __and__(self, other):
        return None

    def tessellate(self, *args):
        return self.shape.tessellate(*args)


def test_overlap_with_no_occt_result_raises():
    a = case.box((0, 2), (0, 2), (0, 2))
    b = case.box((1, 3), (0, 2), (0, 2))
    with pytest.raises(RuntimeError, match="overlap by 4.0000"):
        models._cut(SilentFailure(a), b)


def test_disjoint_shapes_are_empty():
    a = case.box((0, 2), (0, 2), (0, 2))
    assert models._cut(SilentFailure(a), case.box((5, 6), (0, 1), (0, 1))).volume == 0
