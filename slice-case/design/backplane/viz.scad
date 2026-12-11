// SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
// Visual only: the backplane with a cased slice in every slot (case_stl, as clash.scad).
use <backplane.scad>
case_stl = "";
backplane();
for (k = [0 : 3]) multmatrix([[0, 0, -1, k * 30.4], [0, 1, 0, 0], [1, 0, 0, 0]]) import(case_stl);
