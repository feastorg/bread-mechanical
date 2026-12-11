# What to print

PETG, 100 % infill (BREADS "solid infill"), no supports, on a 0.4 nozzle (0.20
layers) or a 0.6 (0.30 layers). Every STL is in print orientation with its bed
face at z = 0 (load it without rotating), except a Slice's published case parts:
see section 1. Slice by hand; nothing here is sliced. `bash build.sh` builds the
backplane STLs below from source.

## 1. A Slice's case

Each Slice's case is built by its own CI and published with its docs:
`https://feastorg.github.io/<Slice>/case/` holds `tray.stl`, `lid.stl`,
`panel.stl`, `usb_plug.stl` where the case has a USB port, and `case.json`, which
says what the case was built from. These parts are in the slot frame, as the
case sits in a Loaf with its roof up, not in print orientation. Turn them in the
slicer:

| Part | On the bed | In the slicer |
|---|---|---|
| `tray.stl` | roof down | flip it: rotate 180° about X |
| `lid.stl` | outer face down | as loaded |
| `panel.stl` | roof strip down; the engraved fascia stands vertical | flip it: rotate 180° about X |
| `usb_plug.stl` | cover face down | rotate 90° about X, cover face to the bed |

Each part's bed face carries its elephant's-foot chamfer, so the orientation
matters. The panel slides into the tray and clicks; `usb_plug` pushes in from
outside until both hooks click.

## Hardware

- M3 x 5.7 heat-set inserts, OD 4.6, Ø4.0 vendor hole (CNC Kitchen / ruthex
  "M3 standard" class): 4 per case, and the backplane's below.
- M3x10 socket head screws (ISO 4762): 4 per case, plus 2 per case for the ear
  screws into the backplane.
- Backplane: 8 inserts in the bosses plus 2 per slot used (12 for all towers),
  and 8 M3x6 socket head screws from the loaf underside.
- The panel needs nothing: it slides into the tray and clicks. Pull it out by
  the ridge along the fascia's top edge.

## 2. Backplane: `backplane/`

| File | What |
|---|---|
| `backplane.stl` | The backplane part for Loaf_x004 (gen1 and r3). It sits on the loaf top: 8 M3x6 screws from the loaf underside into inserts in its 8 bosses at the bus-footprint Ø3.3 holes. Per slot: a U guide around the slice socket and 3 towers (A -56.4, +56.4, +101.4) with an insert each, for the case ear screws. 124.9 x 167.8 x 15.0: fits an MK3 bed as it loads. Prints fine on a 0.8 nozzle. |
| `stand_foot.stl` | Print 4. Loose feet: the peg goes up into the Ø4.0 holes under the outer rails, and they lift the loaf's underside parts (barrel jack, to 10.6 below the loaf) off the bench. Placeholder until a stand exists. 10 x 20 x 17. |

Volume, from the STLs (x 1.27 g/cm³, not sliced): backplane 83.5 g, foot 3.6 g each.

Fit it: inserts into the 8 bosses from the flat (bed) face, flush; then into the
towers from the top, flush with the tower top (that face is the slice's E stop,
so a proud insert lifts the slice). Set the backplane on the loaf with the guide
fins on the chain-input end's side of each header, screw the loaf on, put the
feet under, then slide a cased slice down into a slot and screw its two ears.

What it tests (slot-interface-v1.1 `measure_on_real_parts`): the socket meets the
header with about 0.13 to spare when the ears sit on the towers (seat 6.7, from
the gen-2 support); the guide catches the socket before the pins meet; the ear
holes line up with the towers.
