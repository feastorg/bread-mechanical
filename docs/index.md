---
# front matter added by import
---

# bread-mechanical

3D-printed and mechanical parts for BREADS-compatible hardware: Slice enclosures,
Loaf backplane mounts, and related hardware.

> **Work in progress.** This repository is early-stage. The designs here are
> functional but not yet fully documented. Check back as the project matures.

## Contents

| File | Description |
|---|---|
| `src/bread_case/` | The Slice case library: builds each Slice's case from its board format, core and `slice.yaml` |
| `slice-case/` | The Loaf_x004 backplane part, the slot interface's tools, and the print guide |
| `sbc-case/` | Cases and a 2020 extrusion mount for the single-board computers that run a BREAD |

## Usage

Each Slice's case is built by its own CI and published with its docs, at
`https://feastorg.github.io/<Slice>/case/`. The backplane part and the SBC cases
are [OpenSCAD](https://openscad.org/) sources; see each folder's README to build them.

## License

`GPL-3.0-or-later OR CERN-OHL-S-2.0`, at your choice, unless a file's own
SPDX header names a narrower licence. See
[LICENSING.md](https://github.com/feastorg/bread-mechanical/blob/main/LICENSING.md).
