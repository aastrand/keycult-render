"""Trace Foundation R2 and Dualshot 2 vendor kit cards at native resolution."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageFilter, ImageOps

NAMES = {
    'foundation-base': (3001, 1689),
    'foundation-accents': (3001, 1689),
    'foundation-intl': (3001, 1689),
    'dual-base': (3900, 2194),
    'dual-intl': (3900, 2194),
    'dual-accent': (3900, 2194),
    'dual-novelty': (3900, 2194),
}

# The cards share these International molds. Third-level marks come with the
# chosen cap (for example € on E and @ on 2).
NORDIC = (
    ('§',0,2), ('2',1,2), ('3',2,2), ('4',3,2), ('5',4,2),
    ('6',3,1), ('7',4,1), ('8',5,1), ('9',6,1), ('0',7,1),
    ('+',5,2), ('´',9,1), ('E',1,3), ('Å',4,3), ('¨',6,3),
    ('Ö',0,4), ('Ä',1,4), ("'",6,4), ('M',1,5), ('<',7,5),
    (',',2,5), ('.',3,5), ('-',4,5),
)


def reference_jobs(kit):
    jobs = {}
    prefix = 'foundation' if kit == 'foundation' else 'dual'

    def add(name, card, x, top, pitch, units=1, mode='dark', threshold=0, box=None, center_y=None):
        center = (x + units * pitch / 2, top + .46 * pitch if center_y is None else center_y)
        bounds = box or (x + .16 * pitch, top + .075 * pitch,
                         x + (units - .16) * pitch, top + .70 * pitch)
        jobs[name] = (f'{prefix}-{card}', center, pitch, bounds, mode, threshold)

    if kit == 'foundation':
        pitch = 39.05

        def base(name, x, top, units=1, light=False, box=None):
            add(name, 'base', x, top, pitch, units,
                'light' if light else 'dark', 177 if light else 184, box)

        for i, x in enumerate((288,327,366,405,464,503,542,581,640,679,718,757), 1):
            base(f'F{i}', x, 146, light=5 <= i <= 8)
        for top, labels in [(146, ('PrtSc', 'Scroll', 'Pause')),
                            (203, ('Insert', 'Home', 'PgUp')),
                            (242, ('Delete', 'End', 'PgDn'))]:
            for i, name in enumerate(labels):
                base(name, 812 + i * pitch, top, light=True)
        base('Esc', 210, 416, light=True)
        base('1', 249, 203)
        base('Backspace', 717, 203, 2, True)
        base('Tab', 210, 242, 1.5, True, (215,243,263,273))
        base('Caps Lock', 210, 281, 1.75, True)
        for labels, left, top in [('QWRTYUIOP', 269, 242), ('ASDFGHJKL', 278, 281), ('ZXCVBN', 297, 320)]:
            for i, name in enumerate(labels):
                column = i + int(labels == 'QWRTYUIOP' and i > 1)
                base(name, left + column * pitch, top)
        base('Super', 647, 359, 1.25, True)
        for name, x, top in [('↑',851,320),('←',812,359),('↓',851,359),('→',890,359)]:
            base(name, x, top, light=True)
        add('ISO Enter', 'base', 1037, 455, pitch, 1.5, 'light', 187,
            (1056,482,1086,507), center_y=494)
        for name, x, top, units, threshold in [
            ('Shift left',550,374,1.25,184), ('Shift right',754,374,2.75,184),
            ('Control',329,429,1.25,144), ('Super accent',398,429,1.25,180),
            ('Alt',465,429,1.25,152), ('Menu',534,485,1.25,188),
        ]:
            add(name, 'accents', x, top, 54.0, units, 'light', threshold)
        for name, col, row in NORDIC:
            if row == 5 and name != '<':
                col += 1
            x, top = 341 + 55.35 * col, (209,265,321,377,432,487)[row]
            upper_margin = 1 if name in ('Å', 'Ö', 'Ä') else 2
            add(name, 'intl', x, top, 55.35, threshold=180, box=(x+7,top+upper_margin,x+45,top+43))
        add('Alt Gr', 'intl', 424, 542, 54.8, 1.25, 'light', 185)
    else:
        pitch = 48.5

        def base(name, x, top, units=1, mode='dark', box=None):
            add(name, 'base', x, top, pitch, units, mode, 42 if mode == 'saturated' else 74, box)

        for i, x in enumerate((225,274,322,371,444,493,542,590,663,711,760,808), 1):
            base(f'F{i}', x, 99)
        for top, labels in [(99, ('PrtSc','Scroll','Pause')),
                            (158, ('Insert','Home','PgUp')),
                            (207, ('Delete','End','PgDn'))]:
            for i, name in enumerate(labels):
                base(name, 869 + i * pitch, top)
        base('Esc', 128, 99, mode='saturated')
        base('1', 177, 158)
        base('Backspace', 759, 158, 2, 'saturated')
        base('Tab', 128, 206, 1.5, 'saturated', (137,208,184,243))
        base('Caps Lock', 128, 255, 1.75, 'saturated')
        for labels, left, top in [('QWRTYUIOP', 200.75, 207), ('ASDFGHJKL', 212.9, 255), ('ZXCVBN', 237.12, 303)]:
            for i, name in enumerate(labels):
                column = i + int(labels == 'QWRTYUIOP' and i > 1)
                base(name, left + column * pitch, top)
        for name, x in [('Control',128), ('Alt',249), ('Fn',733)]:
            base(name, x, 350, 1.25)
        base('Shift right', 722, 303, 2.75, 'saturated')
        for name, col, row in NORDIC:
            x, top = 273 + 74.4 * col, (124,197,269,344,417,490)[row]
            add(name, 'intl', x, top, 74.4, threshold=69, box=(x+12,top-1,x+63,top+55))
        add('ISO Enter', 'intl', 849, 344, 74.4, 1.5, 'saturated', 24,
            (881,392,930,433), center_y=417)
        add('Shift left', 'intl', 944, 490, 73.8, 1.25, 'saturated', 23)
        add('Alt Gr', 'intl', 348, 564, 73.8, 1.25, threshold=71)
        for i, name in enumerate(('←', '↑', '↓', '→')):
            add(name, 'accent', 274 + i * 89.7, 554, 89.7, threshold=(83,65,68,61)[i])
        for name, x in [('Start',503), ('Select',625)]:
            add(name, 'novelty', x, 428, 98.1, 1.25, threshold=71)

    return jobs


def trace_job(job, images, scratch):
    name, (source, (cx, cy), pitch, box, mode, threshold) = job
    image = images[source]
    scale = image.width / 1350
    x, y, x1, y1 = [round(point * scale) for point in box]
    width, height = x1 - x, y1 - y
    crop = image.crop((x, y, x1, y1))
    if mode == 'saturated':
        r, g, b = crop.split()
        mono = ImageChops.subtract(ImageChops.lighter(ImageChops.lighter(r,g),b),
                                    ImageChops.darker(ImageChops.darker(r,g),b))
    else:
        mono = ImageOps.grayscale(crop)
    lut = [0 if (value > threshold if mode != 'dark' else value < threshold) else 255 for value in range(256)]
    mask = mono.filter(ImageFilter.GaussianBlur(.48)).point(lut, '1')
    index = f'{source}-{x}-{y}'
    target = scratch / f'{index}.pbm'
    mask.save(target)
    traces = subprocess.check_output(['potrace', '-b', 'geojson', '-t', '3', '-O', '.16', '-o', '-', str(target)])
    polygons = []
    mm = 19.05 / pitch / scale
    for feature in json.loads(traces)['features']:
        rings = feature['geometry']['coordinates']
        xs, ys = zip(*rings[0])
        distance_to_edge = min(min(xs), width - max(xs), min(ys), height - max(ys))
        short_axis = min(max(xs) - min(xs), max(ys) - min(ys)) * mm
        # Narrow traces along a crop edge are cap highlights or shadows.
        if distance_to_edge < .2 or short_axis < .17 or (distance_to_edge < .65 and short_axis < .6):
            continue
        polygons.append([[[round((x+px-cx*scale)*mm, 3), round((cy*scale-y-height+py)*mm, 3)]
                          for px, py in ring[:-1]] for ring in rings])
    return name, {'polygons': polygons, 'source': source, 'native_crop': [x,y,width,height],
                  'mm_per_pixel': mm, 'center': [cx*scale,cy*scale]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('references', type=Path, help='Directory with the seven native PNGs')
    parser.add_argument('output', type=Path, help='Destination directory for legend geometry JSONs')
    parser.add_argument('--kit', choices=('foundation', 'dualshot2'))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    kits = (args.kit,) if args.kit else ('foundation', 'dualshot2')
    jobs_by_kit = {kit: reference_jobs(kit) for kit in kits}
    sources = {job[0] for jobs in jobs_by_kit.values() for job in jobs.values()}
    images = {}
    for name, dimensions in NAMES.items():
        if name not in sources:
            continue
        path = args.references / f'{name}.png'
        with Image.open(path) as image:
            if image.size != dimensions:
                parser.error(f'{path} must have native dimensions {dimensions}')
            images[name] = image.convert('RGB')
    with TemporaryDirectory() as work, ThreadPoolExecutor(max_workers=8) as pool:
        for kit, jobs in jobs_by_kit.items():
            traces = dict(pool.map(lambda job: trace_job(job, images, Path(work)), jobs.items()))
            missing = [name for name, outline in traces.items() if not outline['polygons']]
            if missing:
                raise ValueError(f'{kit}: no contours in {missing}')
            (args.output / f'{kit}-legends.json').write_text(
                json.dumps(traces, ensure_ascii=False, separators=(',', ':')) + '\n')
            print(f'{kit}: {len(traces)} different faces')


if __name__ == '__main__':
    main()
