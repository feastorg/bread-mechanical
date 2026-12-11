#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
# Build the backplane part and its stand foot into backplane/ (STLs are not tracked). Each Slice's case is built by
# its own CI. Needs OpenSCAD with the Manifold backend and this repository's environment (just setup), which has
# partspec and the case library the backplane spec imports. Run from anywhere: bash slice-case/print/build.sh
set -eu
P=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$P/backplane"
for t in backplane stand_foot; do
    (cd "$P/../design/backplane" && uv run --project "$P/../.." partspec measure "spec.py:$t" --out "$P/backplane/$t.stl" > /dev/null)
    echo "backplane/$t.stl"
done
