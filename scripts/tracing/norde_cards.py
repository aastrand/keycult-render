"""Trace the seven NorDe TKL presets from their official kit renders."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
CARDS = ROOT / 'references/keycap-kits/norde'

# Coordinates are measured on 250 px-high contact sheets. The working images
# are always the full-size cards. Horizontal pitch is shared by each grid.
# Base: left edge, pitch, six row tops, function group starts, nav start.
BASE = {
    'botanical': (42.3, 15.96, (33, 52.3, 68.3, 84.2, 100.2, 116.1), (74.2, 146, 218), 286),
    'striker': (23.0, 14.94, (41.6, 59.4, 74.4, 89.3, 104.2, 119.1), (53, 120.3, 187.8), 251.6),
    'oblivion': (29, 13.46, (48.2, 64.8, 78.3, 91.8, 105.3, 118.7), (56.2, 117, 177.6), 234.8),
    '80082': (77.9, 11.99, (53.1, 67.9, 79.9, 91.9, 103.9, 115.9), (101.9, 156.0, 210.1), 261.2),
    'metropolis': (28.8, 12.93, (51.4, 67.6, 80.5, 93.4, 106.3, 119.2), (54.9, 113.1, 171.4), 226.4),
    'wob': (29.1, 13.47, (41.7, 58.2, 71.7, 85.2, 98.6, 112.1), (56.2, 117, 177.6), 234.8),
    'bow': (107.75, 12.53, (51.0, 66.8, 79.4, 92.1, 104.8, 117.4), (132.9, 189.7, 246.4), 298.45),
}

# The Latin labels identify the keyboard positions. Each coordinate picks a
# physical mold from the card, including that kit's third-level and kana marks.
COMMON_NUMBERS = {
    '§': (2, 0), '2': (2, 1), '3': (2, 2), '4': (2, 3), '5': (2, 4),
    '6': (1, 3), '7': (1, 4), '8': (1, 5), '9': (1, 6), '0': (1, 7),
    '+': (2, 5), '´': (1, 9), 'E': (3, 1),
}
# International: left edge, pitch, row tops, remaining Swedish/Finnish molds.
NORDIC = {
    'botanical': (100.9, 24.36, (40.4, 64.8, 89.1, 113.5, 137.9, 162.2), {
        'Å': (3, 4), '¨': (3, 6), 'Ö': (4, 0), 'Ä': (4, 1), "'": (4, 6),
        'M': (5, 1), ',': (5, 2), '.': (5, 3), '-': (5, 4), '<': (5, 6),
    }),
    'striker': (64.6, 19.56, (46.0, 65.2, 84.3, 103.4, 122.6, 141.7), {
        '§': (0, 1), '2': (0, 4), '3': (0, 3), '4': (2, 2), '5': (0, 7), '+': (2, 3),
        'Å': (3, 4), '¨': (3, 5), 'Ö': (4, 0), 'Ä': (4, 1), "'": (4, 4),
        'M': (5, 1), ',': (5, 2), '.': (5, 3), '-': (5, 4), '<': (5, 5),
    }),
    'oblivion': (62.3, 22.77, (45.7, 68.4, 91.2, 113.9, 136.6, 159.3), {
        'Å': (3, 5), '¨': (3, 7), 'Ö': (4, 0), 'Ä': (4, 1), "'": (4, 6),
        'M': (5, 3), ',': (5, 4), '.': (5, 5), '-': (5, 6), '<': (5, 8),
    }),
    '80082': (55.9, 20.21, (65.6, 85.8, 106, 126.2, 146.4, 166.6), {
        'Å': (3, 5), '¨': (3, 6), 'Ö': (4, 0), 'Ä': (4, 1), "'": (4, 5),
        'M': (5, 2), ',': (5, 3), '.': (5, 4), '-': (5, 5), '<': (5, 0),
    }),
    'metropolis': (72.8, 22.80, (56.5, 79.1, 101.8, 124.5, 147.1, 169.8), {
        'Å': (3, 4), '¨': (3, 6), 'Ö': (4, 0), 'Ä': (4, 1), "'": (4, 6),
        'M': (5, 2), ',': (5, 3), '.': (5, 4), '-': (5, 5), '<': (5, 7),
    }),
    'bow': (107.9, 20.89, (41.6, 62.3, 83.3, 104.3, 125.1, 145.8), {
        'Å': (3, 5), '¨': (3, 6), 'Ö': (4, 0), 'Ä': (4, 1), "'": (4, 5),
        'M': (5, 2), ',': (5, 3), '.': (5, 4), '-': (5, 5), '<': (5, 0),
    }),
}


@dataclass(frozen=True)
class Face:
    card: str
    x: float
    y: float
    pitch: float
    units: float = 1
    iso: bool = False
    blank: bool = False


def jobs(kit):
    left, pitch, tops, f_groups, nav = BASE[kit]
    cards = {}
    base = f'{kit}-base'
    norde = f'{kit}-norde'

    def add(name, x, y, units=1, card=base, scale=pitch):
        cards[name] = Face(card, x, y, scale, units, name == 'ISO Enter', name == 'Space')

    def base_row(row, keys, x=left):
        for name, units in keys:
            if name:
                add(name, x, tops[row], units)
            x += units * pitch

    def letters(names):
        return [(name, 1) for name in names]

    add('Esc', left, tops[0])
    for i, start in enumerate(f_groups):
        base_row(0, letters([f'F{i*4 + j}' for j in range(1, 5)]), start)
    for row, names in enumerate((('PrtSc', 'Scroll', 'Pause'), ('Insert', 'Home', 'PgUp'),
                                 ('Delete', 'End', 'PgDn'))):
        base_row(row, letters(names), nav)
    add('↑', nav + pitch, tops[4])
    base_row(5, letters('←↓→'), nav)
    base_row(1, letters('§1234567890+´') + [('Backspace', 2)])
    base_row(2, [('Tab', 1.5)] + letters('QWERTYUIOPÅ¨'))
    base_row(3, [('Caps Lock', 1.75)] + letters("ASDFGHJKLÖÄ'"))
    base_row(4, [('', 2.25)] + letters('ZXCVBNM,.-') + [('Shift right', 2.75)])
    base_row(5, [('Control', 1.25), ('Super', 1.25), ('Alt', 1.25), ('Space', 6.25),
                 ('Alt Gr', 1.25), ('Super right', 1.25), ('Menu', 1.25), ('Control right', 1.25)])

    if kit == 'wob':
        # The German/Swedish shared base replaces several ANSI positions.
        base_row(2, [('Tab', 1.5)] + letters('QWERTZUIOPÅ¨'))
        base_row(3, [('Caps Lock', 1.75)] + letters('ASDFGHJKLÖÄ') + [("'", 1)])
        base_row(4, [('Shift left', 1.25), ('<', 1)] + letters('YXCVBNM,.-') + [('Shift right', 2.75)])
        add('ISO Enter', 211.0, 71.7, 1.5)
        for name, row, col in [('§',0,0), ('2',0,3), ('3',0,4), ('4',1,0), ('5',1,1),
                               ('+',1,3), ('´',1,4), ('Y',2,1), ('Å',2,2), ('¨',2,3), ("'",3,2), ('Z',4,2)]:
            add(name, 265.4 + col * pitch, 127.6 + row * pitch)
    else:
        nx, npitch, ntops, overrides = NORDIC[kit]
        for name, (row, col) in (COMMON_NUMBERS | overrides).items():
            add(name, nx + col * npitch, ntops[row], card=norde, scale=npitch)
        # ISO Enter and 1.25u Shift are on the matching base or extension card.
        extras = {
            'botanical': ((362,154.6,1.5,base,pitch), (325.8,185.8,1.25,base,pitch),
                          (125,186,1.25,norde,npitch)),
            'striker': ((277.2,150.6,1.5,base,pitch), (266.1,179.6,1.25,base,pitch),
                        (93.9,160.8,1.25,norde,npitch)),
            'oblivion': ((289,148.1,1.5,base,pitch), (277.8,174.8,1.25,base,pitch),
                          (96.5,181.5,1.25,norde,npitch)),
            '80082': ((242.6,126.2,1.5,norde,npitch), (237.4,166.6,1.25,norde,npitch),
                       (197.8,115.9,1.25,base,pitch)),
            'metropolis': ((298.2,147.2,1.5,base,pitch), (268.4,173.0,1.25,base,pitch),
                           (106.8,192.4,1.25,norde,npitch)),
            'bow': ((252.8,104.3,1.5,norde,npitch), (107.9,166.7,1.25,norde,npitch),
                    (134.0,166.7,1.25,norde,npitch)),
        }
        for name, spec in zip(('ISO Enter', 'Shift left', 'Alt Gr'), extras[kit]):
            add(name, *spec)
    assert len(cards) == 88, (kit, len(cards))
    return cards


def to_mm(face, pitch, center):
    return [(round((x-center[0])*19.05/pitch, 3), round((center[1]-y)*19.05/pitch, 3))
            for x, y in face]


def trace(key, face, images, scratch):
    image = images[face.card]
    scale = image.height / 250
    p = scale * face.pitch
    x, y = scale * face.x, scale * face.y
    # Larger ISO caps have an inset on the left of the lower half. Model
    # coordinates are centred on the whole cap, not on its legend panel.
    center = (x + p*face.units/2, y + p*(1 if face.iso else .465))
    box = (round(x), round(y), round(x+p*face.units), round(y+p*(2 if face.iso else 1)))
    if face.iso:
        region = (.32, .09, face.units-.12, 1.39)
    else:
        region = (.07, -.009, face.units-.14, .80)
    if key in ('Å', 'Ö', 'Ä') and not face.iso:
        region = (region[0], -.085, region[2], region[3])
    x0, y0, x1, y1 = [round(origin + p*t) for origin, t in zip((x,y,x,y), region)]
    crop = image.crop((x0, y0, x1, y1))
    pixels = np.asarray(crop.filter(ImageFilter.GaussianBlur(.52))).astype(float)
    sample = pixels[round(p*.12):round(p*.45), round(p*.28):round(p*.47)]
    surface = np.median(sample.reshape(-1, 3), axis=0)
    width, height = crop.size
    result = {'source': face.card, 'native_crop': list(box), 'center': center,
              'mm_per_pixel': 19.05/p, 'cap_rgb': np.rint(surface).astype(int).tolist(),
              'ink_rgb': [0,0,0], 'polygons': []}
    if face.blank:
        return key, result

    # Compare against a background estimated across each row. This removes
    # the face's dish shading while retaining low-contrast coloured legends.
    delta = pixels - surface
    kit = face.card.split('-')[0]
    cutoff = 37
    if kit == 'bow':
        # The pale render has perspective shadows and contact darkening around
        # each cap. They are much lighter than the printed ink.
        distance = -delta.mean(axis=2)
        cutoff = 100
    elif kit == 'wob':
        # Trace the white core of the letters instead of the render's halo.
        distance = delta.mean(axis=2)
        cutoff = 88
    elif kit in ('botanical', '80082') and (surface.mean() > 99 or surface[0] > 170):
        distance = -delta.mean(axis=2)
        cutoff = 43
    elif kit == 'metropolis' and (surface[0] > 160 or surface[1] > 120):
        distance = -delta.mean(axis=2)
        cutoff = 51
    elif kit in ('oblivion', 'metropolis', '80082'):
        # The coloured legends can be nearly isoluminant with the plastic.
        distance = np.max(delta, axis=2)
        cutoff = 25
    else:
        distance = delta.mean(axis=2)
    if (kit, key) in {('oblivion', 'Shift right'), ('metropolis', 'Backspace')}:
        # Gold lettering on the inside of a dark dish.
        distance = (pixels[:,:,0] - pixels[:,:,2]) - (surface[0] - surface[2])
        cutoff = 15
    mask = distance > cutoff
    if not mask.any():
        return key, result
    total_width = x1-x0
    total_height = y1-y0
    target = scratch / f'{face.card}-{x0}-{y0}.pbm'
    Image.fromarray(np.where(mask, 0, 255).astype('uint8')).convert('1').save(target)
    curves = subprocess.check_output(['potrace', '-b', 'geojson', '-t', '4', '-O', '.16', '-o', '-', str(target)])
    ink_pixels = []
    for feature in json.loads(curves)['features']:
        rings = feature['geometry']['coordinates']
        xs, ys = zip(*rings[0])
        xlo, xhi, ylo, yhi = min(xs), max(xs), min(ys), max(ys)
        if min(xlo, total_width-xhi, ylo, total_height-yhi) < .20:
            continue
        if min(xhi-xlo, yhi-ylo)/p < .010 or (xhi-xlo)/p > face.units-.13 or (yhi-ylo)/p > .79:
            continue
        # Kit legends sit above width labels printed on the front bevel.
        if face.units > 1 and not face.iso and (total_height-yhi)/p > .67:
            continue
        result['polygons'].append([
            to_mm([(x0+a, y0+total_height-b) for a,b in ring[:-1]], p, center)
            for ring in rings
        ])
        cols = slice(int(xlo), int(xhi)+1)
        rows = slice(max(0, int(total_height-yhi)), int(total_height-ylo)+1)
        strength = distance[rows, cols]
        if strength.size:
            ink_pixels.extend(pixels[rows, cols][strength >= np.percentile(strength, 78)])
    if len(ink_pixels):
        result['ink_rgb'] = np.rint(np.median(ink_pixels, axis=0)).astype(int).tolist()
    return key, result


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kits', nargs='*', metavar='KIT')
    args = parser.parse_args()
    for kit in args.kits or BASE:
        if kit not in BASE:
            parser.error(f'Unknown kit: {kit}')
        specs = jobs(kit)
        images = {name: Image.open(next(CARDS.glob(name+'.*'))).convert('RGB')
                  for name in {face.card for face in specs.values()}}
        with TemporaryDirectory() as work, ThreadPoolExecutor(max_workers=8) as pool:
            result = dict(pool.map(lambda item: trace(*item, images, Path(work)), specs.items()))
        missing = [key for key, face in result.items() if not face['polygons'] and key != 'Space']
        if missing:
            raise ValueError(f'{kit}: no contours in {missing}')
        (ROOT / 'assets' / f'{kit}-legends.json').write_text(
            json.dumps(result, ensure_ascii=False, separators=(',', ':'))+'\n')
        print(f'{kit}: {len(result)} caps, including the blank spacebar')


if __name__ == '__main__':
    main()
