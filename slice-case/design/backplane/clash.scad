// SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
// Check only: a cased slice (tray, lid, panel, board and bus socket) in every slot, intersected with the
// backplane part. The slice is one STL in the slot frame, built by the case library (spec.py) and passed as
// case_stl; the backplane uses its file defaults, which spec.py checks against slot-interface-v1.1.json.
use <backplane.scad>
case_stl = "";
seat_gap = 0.02;               // ear pads sit on the tower tops at seat_E: lift the case off the contact
for (k = [0 : 3]) intersection() {
    backplane();
    // slot frame (E, A, N) -> backplane frame (u = k * pitch - N, A, E)
    multmatrix([[0, 0, -1, k * 30.4], [0, 1, 0, 0], [1, 0, 0, seat_gap]]) import(case_stl);
}
