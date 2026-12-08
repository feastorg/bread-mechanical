# bread-mechanical

3D-printed and mechanical parts for BREADS-compatible hardware: Slice cases, Loaf backplane mounts, and related hardware.

## Contents

- `nano.scad` — Arduino Nano mechanical model
- `slice_case.scad` — Slice enclosure design
- `src/bread_case/` — the Slice case library (build123d): builds a Slice's tray, lid and front panel from its
  board format and core, read from bread-infra's `spec/slice/formats.yaml`. It knows no board by name. Today it
  builds a board that meets `slice-S-v0` or `slice-L-v0` exactly; responses to a board's declared exceptions and
  the legend follow (#22). Checks: `just check && just test` (unit tests and the partspec contract in
  `tests/contract/`); `just parity [--pattern slice-L-v0 --form-factor nucleo32]` compares it with the OpenSCAD case. A Slice's CI builds its case with
  `python -m bread_case build --formats <bread-infra formats.yaml> --slice-yaml slice.yaml --findings
  <format-check findings, JSON> --geometry <board geometry, JSON> --board-step <board STEP> --out <dir>`:
  one STL per part and `case.json`, or exit 1 with the reasons the board gets no case, among them each of the board's
  own parts the case would hit, by footprint and by height. Heights come from the board's 3D models or from
  `slice.yaml` `hardware.heights`; `case.json` lists the parts with neither, and says `height_checked` only when
  there are none. The panel carries the Slice's legend, `slice.yaml` `hardware.legend` (its name, and
  headers and pin labels placed by the parts' pads), or its id's name alone, engraved; a legend that will not print
  refuses the case, and an unasked-for name that does not fit is left off
- `slice-case/` — Parametric, data-driven Slice case and Loaf_x004 backplane part, with checks and print guide
- `sbc-case/` — Cases and a 2020 extrusion mount for the single-board computers that run a BREAD (Raspberry Pi
  4B, 3A+, Zero 2 W), built on SBC Case Builder, with checks and print guide. `GPL-3.0-or-later` only

## Dependencies

`sbc-case/` uses OpenSCAD libraries pinned with [scadman](https://github.com/CameronBrooks11/scadman) in
`scadman.toml` / `scadman.lock`. Run `scadman sync` once in a checkout; `scadman env` prints the
`OPENSCADPATH` to use.

## License

`GPL-3.0-or-later OR CERN-OHL-S-2.0`, at your choice, unless a file's own
SPDX header names a narrower licence. See [LICENSING.md](./LICENSING.md);
`LICENSES/` holds both texts.
