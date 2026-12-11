# bread-mechanical

3D-printed and mechanical parts for BREADS-compatible hardware: Slice cases, Loaf backplane mounts, and related hardware.

## Contents

- `src/bread_case/` — the Slice case library (build123d). It builds a Slice's tray, lid, front panel and USB plug
  from its board format and core, read from bread-infra's `spec/slice/formats.yaml`, and its own `slice.yaml`. It
  knows no board by name. Checks: `just check && just test` (unit tests, and the partspec contract in
  `tests/contract/` on the `slice-S-v0` and `slice-L-v0` templates).
- `slice-case/` — the Loaf_x004 backplane part and its loose feet, with their checks (`just backplane`), the KiCad
  parsers the slot interface's numbers come from, and the print guide
- `sbc-case/` — Cases and a 2020 extrusion mount for the single-board computers that run a BREAD (Raspberry Pi
  4B, 3A+, Zero 2 W), built on SBC Case Builder, with checks and print guide. `GPL-3.0-or-later` only
- `tools/overhang.py` — downward-facing area of an STL in print orientation

## How a Slice gets its case

A Slice's docs pipeline calls bread-infra's `build-case` workflow, which runs:

```
python -m bread_case build --formats <bread-infra formats.yaml> --slice-yaml slice.yaml \
    --findings <format-check findings, JSON> --geometry <board geometry, JSON> --board-step <board STEP> --out <dir>
```

It writes one STL per part, in the slot frame (not print orientation: `slice-case/print/README.md` says how each part goes on the bed), and `case.json`, and the pipeline publishes them at
`https://feastorg.github.io/<Slice>/case/`. Exit 1 means the board gets no case, and the reasons are printed;
exit 2 means bad input.

What it reads from `slice.yaml`:

- `hardware.mounting.pattern` (the format), `hardware.core`, `hardware.mcu.form_factor` and `hardware.pcb.thickness`:
  the template case;
- not `hardware.exceptions` itself: bread-infra's format check reads the board's declared deviations, and its
  findings, excepted or not, are what the library judges;
- `hardware.enclosure.modifiers`: refuses the case, since the library applies none;
- `hardware.heights`: part heights where the board's 3D models give none;
- `hardware.legend`: the name, headers and pin labels engraved on the panel, placed by the parts' pads. Without
  one, the panel carries the name from the Slice's id, if it fits.

A format-check finding on what the case is built around blocks the case until it is fixed or excepted. Those
items are the outline, corner radius, bus row, holes, the bus-edge, bus-window, boss, corner-tower and
front-edge zones, the core's LED, and its MCU where the case has USB access. An excepted finding gets a response,
or no case:

| Excepted | The case |
| --- | --- |
| `zones.front_edge` | a panel notch over the part, up to its model's height, or full height. A cable-exit marker (`Cable_Exit*` footprint, no pads, not placed) takes its declared height |
| `core.led` | the status window over the board's own LED, if it is a listed side-emitting LED at the -A edge |
| anything else | no case |

The library also probes the board's own parts against the case (courtyards, leads trimmed to 2.5 mm, model
heights), and refuses a case one of them would hit. `case.json` says whether every part's height was checked.

## Dependencies

`sbc-case/` uses OpenSCAD libraries pinned with [scadman](https://github.com/CameronBrooks11/scadman) in
`scadman.toml` / `scadman.lock`. Run `scadman sync` once in a checkout; `scadman env` prints the
`OPENSCADPATH` to use.

## License

`GPL-3.0-or-later OR CERN-OHL-S-2.0`, at your choice, unless a file's own
SPDX header names a narrower licence. See [LICENSING.md](./LICENSING.md);
`LICENSES/` holds both texts.
