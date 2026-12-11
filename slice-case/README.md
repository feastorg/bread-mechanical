# Backplane part and Slice case design

A printed backplane part for the Loaf_x004 backplane PCB, and the design notes for
the Slice case. The case is built for each Slice by the case library,
`../src/bread_case/`, in the Slice's own CI (see the repository README). The case,
the backplane part and a future stand are separate parts. They meet only through
the slot interface, `../src/bread_case/slot-interface-v1.1.json`.

Status: in 2026-10 an S case and the backplane part were printed and fitted to a
real Slice and Loaf_x004. The bus socket, guide, ear towers and lid spigots fit as
designed. In 2026-11 a second S case packed beside it at 30.4 cleared its
neighbour, with a hex key still reaching every ear screw. A case from the library
has since been printed and fits. The interface is still marked provisional until
the open items below are measured.

## What is here

| Path | What |
|---|---|
| `../src/bread_case/slot-interface-v1.1.json` | The slot interface: frame, seat, bus window, tongue, guide, towers, envelope, loaf hole pattern |
| `design/backplane/` | The backplane part, its loose stand feet, and its checks, including a clash check against the library's S and L cases in every slot |
| `design/interface/tools/` | The KiCad parsers the interface numbers come from |
| `print/` | What to print and how (`README.md`), and `build.sh` for the backplane STLs |
| `concepts/REQUIREMENTS.md` | The case requirements the specs cite |

## Building

Requirements: OpenSCAD with the Manifold backend (tested on 2026.10.03), and this
repository's environment (`just setup`), which has partspec.

STLs are not tracked. Build the backplane part and its feet into `print/backplane/`:

```
bash print/build.sh
```

Each Slice's case STLs are published with its docs, at
`https://feastorg.github.io/<Slice>/case/`.

## Checks

From the repository root:

```
just backplane    # the backplane part, its probes, and a clash check with the S and L cases in every slot
```

From `design/backplane/`, `bash mutate.sh <scratch dir>` is its mutation sweep (needs the
environment's `bin/` on `PATH`). The case's own checks are the library's: `just check && just test`.

## Parameters

- **Interface** (`slot-interface-v1.1.json`): pitch 30.4, seat, towers, guide,
  bus window, tongue, envelope, board thickness range 1.4 to 1.8, loaf hole
  pattern. Changing one is a new interface version and a backplane reprint.
- **Print fit**: insert hole, spigot, ear hole, panel clearance and detent, rim
  gap, bed chamfer, legend depth: constants in `../src/bread_case/case.py`, set
  from printed coupons (their sources are in history before bread-mechanical#32).
- **Case design**: wall, roof and floor thickness, chamfers, front inset.
- **Per board**: from the board's format, core and `slice.yaml`, the format
  check's findings and board geometry, and the board's STEP models; the library
  reads no board file itself.

## Design decisions

- One-sided clamshell. The tray takes 4 M3 heat-set inserts (M3 x 5.7, OD 4.6,
  vendor hole 4.0); 4 M3x10 go in through the lid. Lid spigots (4.7) locate the
  board in its 5.0 holes. No nuts anywhere.
- 29.6 thick at 30.4 pitch. The case ears screw into inserts in the backplane
  part's towers (T1 -56.4, T2 +56.4, T3 +101.4 at N 11.5), each format using two.
- The backplane part sits on the loaf top, held by 8 M3x6 from the loaf underside
  into inserts at the bus-footprint 3.3 holes. It fits Loaf_x004 gen1 and r3,
  which share every slot feature and differ only in outline.
- A per-slot U guide on the backplane part locates the slice socket 6.35 before
  the pins meet. The guide, not the ear screws, sets the slice position.
- Front: a sliding panel with V tongues in the tray towers and a spring-finger
  detent, carrying an engraved legend and leaving a wire slot open at the bottom.
  A packed slice can be re-terminated in place: a 3 mm flat blade under a tilt
  jig turned every MKDS screw on a cased Slice (bench, 2026-11).
- MCU USB: a plug-sized port at the core's Nano USB, tall enough for a soldered
  or socketed Nano. A snap-in plug (`usb_plug`) closes it.
- 2021 gen-1 slices are not supported.

## Open items

- Socket-to-header float with the ears seated (designed 0.13).
- `usb_plug` snap fit, not yet printed.
- A stand that fastens to the backplane part's underside, in place of the loose
  feet.
