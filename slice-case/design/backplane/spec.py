# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""partspec contract for the backplane part (backplane.scad) and its loose stand feet.

Interface values come from src/bread_case/slot-interface-v1.1.json and are passed as -D. The clash check uses
backplane.scad's file defaults (OpenSCAD `use` takes no -D), so every clash target first checks those against the JSON.
The cased slice in the clash check is the case library's (bread_case) for a board that meets its format exactly, the
board and its bus socket included, exported as one STL. World: x = u, y = A, z = E. Prints on its E = 0 face."""
import json
import os
import re
import struct

import yaml
from build123d import Compound, Pos, RectangleRounded, extrude, export_stl
from partspec import Part, openscad, region

from bread_case import case
from bread_case.params import template

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..', '..')
FORMATS = yaml.safe_load(open(os.path.join(ROOT, 'tests', 'data', 'bread-infra-v1.6.0-formats.yaml')))
STOP_GAP = 0.02  # the panel this short of its stop: a face contact would fuse the parts
IFACE = json.load(open(os.path.join(ROOT, 'src', 'bread_case', 'slot-interface-v1.1.json')))
BACKEND = os.environ.get('CASE_BACKEND', 'Manifold') or None
SEAT = IFACE['seat']['seat_E']
AL = IFACE['alignment']
RET = IFACE['retention']
B2L = IFACE['backplane_to_loaf_pcb']
PARAMS = dict(
    pitch=IFACE['pitch'], slots=IFACE['slots_per_loaf_x004'], tower_top_E=SEAT, tower_N=RET['point_N'],
    towers=list(RET['towers'].values()), tower_d=RET['backplane_tower']['footprint_d_max'],
    fin_N=AL['fin_N'], ret_inner_A=AL['returns_A'][0], ret_A1=AL['returns_A'][1], ret_N0=AL['returns_N'][0],
    guide_E=AL['guide_top_E'], outline_u=[B2L['outline_u']['union'][0], B2L['outline_u']['union'][1]],
    tails=[[k['u'][0], k['u'][1], k['A'][0], k['A'][1]] for k in B2L['loaf_top_keepouts_E_max_3.3'][1:]],
)


def _src(part, **extra):
    return openscad(os.path.join(HERE, 'backplane.scad'), backend=BACKEND, **dict(PARAMS, part=part, **extra))


def _bed(p):
    p.watertight()
    p.solid_count(1)
    p.keep_out(region.box(min=(-300, -300, -50), max=(300, 300, 0)), shell=0.05, id='below-bed')
    return p


def backplane() -> Part:
    p = _bed(Part('backplane', _src('backplane')))
    p.envelope(max=(130, 170, IFACE['alignment']['guide_top_E'] + 0.01), id='fits-mk3-bed')
    return p


def stand_foot() -> Part:
    return _bed(Part('stand_foot', _src('stand_foot')))


def probe_loaf() -> Part:
    """Backplane vs the loaf's top-side THT tails (E 3.3) and bus header plastic (E 2.54)."""
    p = Part('probe-loaf', _src('probe_loaf'))
    p.empty()
    return p


def probe_above() -> Part:
    """Nothing above seat_E - 0.3 except the tower tops and the guides (interface seat.backplane_faces)."""
    p = Part('probe-above', _src('probe_above'))
    p.empty()
    return p


def _defaults_match():
    """backplane.scad defaults == the JSON values: clash.scad builds the backplane from its defaults."""
    src = open(os.path.join(HERE, 'backplane.scad')).read()
    for k, v in PARAMS.items():
        m = re.search(rf'^{k} = (.+?);', src, re.M)
        assert m and json.loads(m.group(1)) == v, f'backplane.scad {k} = {m and m.group(1)}, slot interface {v}'


def _slice_stl(pattern, form_factor, board_t):
    """The cased slice in the slot frame, as one STL: the library's tray, lid and panel (STOP_GAP short of its stop),
    the board with its mounting holes, and its bus socket body."""
    p = template(FORMATS, pattern, form_factor, board_t=board_t)
    (e0, e1), (a0, a1) = p.board_E, p.board_A
    n_bot = p.board_top_N - board_t
    board = Pos(0, 0, n_bot) * extrude(Pos((e0 + e1) / 2, (a0 + a1) / 2) * RectangleRounded(e1 - e0, a1 - a0, p.board_r),
                                       board_t)
    for e, a in p.holes:
        board -= case.zcyl(e, a, n_bot - 1, p.board_top_N + 1, 5.0)
    sock = IFACE['slice_side_datums']['socket_body']
    parts = [case.tray(p), case.lid(p), case.panel(p, out=STOP_GAP), board, case.box(sock['E'], sock['A'], sock['N'])]
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    out = os.path.join(HERE, 'out', f'slice-{pattern}-{form_factor}-t{board_t}.stl')
    assert export_stl(Compound(parts), out, tolerance=0.002, angular_tolerance=0.02), out
    # OpenSCAD only warns on an import it cannot read, and an empty intersection then passes: refuse to hand it one
    assert _facets(out) >= MIN_FACETS, f'{out}: {_facets(out)} facets, not a cased slice'
    return out


MIN_FACETS = 10000  # a cased slice exports about 350k facets


def _facets(path):
    """Facets in an STL, binary or ASCII; 0 for a missing or short file."""
    if not os.path.exists(path) or os.path.getsize(path) < 84:
        return 0
    b = open(path, 'rb').read()
    if b[:5] == b'solid' and b'facet normal' in b[:1000]:
        return b.count(b'facet normal')
    n = struct.unpack_from('<I', b, 80)[0]
    return n if os.path.getsize(path) == 84 + 50 * n else 0


# The S and L templates: a board that meets its format exactly, at the slot interface's thinnest, nominal and thickest
# board for the S case (the lid follows the board).
SLICES = {'s': ('slice-S-v0', 'nano'), 'l': ('slice-L-v0', None)}


def _clash(key, board_t=1.6):
    _defaults_match()
    stl = _slice_stl(*SLICES[key], board_t)
    p = Part(f'clash-{key}' + (f'-t{board_t}' if board_t != 1.6 else ''),
             openscad(os.path.join(HERE, 'clash.scad'), backend=BACKEND, case_stl=stl))
    p.empty()
    return p


def clash_s() -> Part: return _clash('s')
def clash_s_t14() -> Part: return _clash('s', 1.4)
def clash_s_t18() -> Part: return _clash('s', 1.8)
def clash_l() -> Part: return _clash('l')


def viz_s() -> Part:
    """Render only: four S cases on the backplane."""
    return Part('viz-s', openscad(os.path.join(HERE, 'viz.scad'), backend=BACKEND, case_stl=_slice_stl(*SLICES['s'], 1.6)))
