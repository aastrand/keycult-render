"""Compare the studio's exported key meshes with their native kit-card faces."""

from argparse import ArgumentParser
import html
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from tracing.norde_cards import BASE, CARDS, ROOT

PIXELS_PER_MM = 4
BG = '#22252a'
CELL = (290, 216)
COLS = 6
SUPERSAMPLE = 4


class Model:
    def __init__(self, path):
        with path.open('rb') as file:
            file.read(12)
            size, kind = struct.unpack('<I4s', file.read(8))
            assert kind == b'JSON'
            self.doc = json.loads(file.read(size))
            size, kind = struct.unpack('<I4s', file.read(8))
            assert kind == b'BIN\0'
            self.data = file.read(size)

    def accessor(self, index):
        entry = self.doc['accessors'][index]
        view = self.doc['bufferViews'][entry['bufferView']]
        count = entry['count']
        dtype = {5123: '<u2', 5125: '<u4', 5126: '<f4'}[entry['componentType']]
        size = {'VEC3': 3, 'SCALAR': 1}[entry['type']]
        offset = view.get('byteOffset', 0) + entry.get('byteOffset', 0)
        return np.frombuffer(self.data, dtype, count * size, offset).reshape(count, size)

    def triangles(self, node):
        mesh = self.doc['meshes'][node['mesh']]
        for primitive in mesh['primitives']:
            triangles = self.accessor(primitive['indices']).reshape(-1, 3)
            vertices = self.accessor(primitive['attributes']['POSITION'])
            material = self.doc['materials'][primitive['material']]['pbrMetallicRoughness']
            color = np.array(material['baseColorFactor'][:3])
            yield vertices[triangles] * 1000, color

    def keys(self):
        elements = self.doc['nodes']
        return sorted(
            ((node, [elements[index] for index in node.get('children', [])])
             for node in elements if node['name'].startswith('Key | ')),
            key=lambda key: (round(key[0]['translation'][2], 4), key[0]['translation'][0]),
        )


def gamma(color):
    return tuple(np.rint(np.where(color <= .0031308, color * 12.92,
                                 1.055 * color ** (1 / 2.4) - .055) * 255).astype(int))


def draw_face(model, node, ink, size, center):
    # Supersample the mesh at the same scale as the card crop. The
    # local glTF X/Z plane is the view perpendicular to the keycap itself.
    scale = PIXELS_PER_MM * SUPERSAMPLE
    bitmap = Image.new('RGB', tuple(SUPERSAMPLE * v for v in size), BG)
    draw = ImageDraw.Draw(bitmap)
    origin = np.array(center) * SUPERSAMPLE
    for part in (node, *ink):
        for triangles, color in model.triangles(part):
            positions = np.rint(triangles[:, :, (0, 2)] * scale + origin).astype(int)
            elevation = triangles[:, :, 1].mean(axis=1)
            if part is node:
                depth = (elevation - elevation.min()) / max(.1, np.ptp(elevation))
                shades = [gamma(color * (.54 + .46 * step / 31)) for step in range(32)]
            else:
                depth = np.ones(len(elevation))
                shades = [gamma(color)] * 32
            for index in np.argsort(elevation):
                points = [tuple(point) for point in positions[index]]
                draw.polygon(points, fill=shades[min(31, int(depth[index] * 31))])
    return bitmap.resize(size, Image.Resampling.LANCZOS)


def card_crop(image, entry):
    left, top, right, bottom = entry['native_crop']
    scale = entry['mm_per_pixel'] * PIXELS_PER_MM
    native = image.crop((left, top, right, bottom))
    size = tuple(round(dimension * scale) for dimension in native.size)
    center = ((entry['center'][0] - left) * scale, (entry['center'][1] - top) * scale)
    return native.resize(size, Image.Resampling.LANCZOS), center


def caption(name, source):
    return f"{name} · {source.rsplit('-', 1)[-1].replace('norde', 'NorDe').replace('base', 'Base')}"


def font(size):
    try:
        return ImageFont.truetype('NotoSans-Regular.ttf', size)
    except OSError:
        return ImageFont.load_default(size=size)


def review(kit, outgoing, expected_positions):
    model = Model(ROOT / 'web/public' / f'caps-{kit}.glb')
    faces = json.loads((ROOT / 'assets' / f'{kit}-legends.json').read_text())
    cards = {source: Image.open(next(CARDS.glob(source + '.*'))).convert('RGB')
             for source in {entry['source'] for entry in faces.values()}}
    keys = model.keys()
    review_positions = {tuple(round(node['translation'][i], 5) for i in (0,2)) for node, _ in keys}
    assert len(keys) == 88 and review_positions == expected_positions, f'{kit}: unexpected ISO layout'
    width, height = CELL
    sheet = Image.new('RGB', (width * COLS, 75 + height * ((len(keys) + COLS - 1) // COLS)), '#151719')
    draw = ImageDraw.Draw(sheet)
    title = font(28)
    label = font(16)
    small = font(13)
    draw.text((18, 12), f'{kit.upper()} · Swedish ISO · 88 keycaps', font=title, fill='white')
    draw.text((18, 48), 'Official kit card on the left · projected web mesh on the right · same scale',
              font=label, fill='#b9bdc6')
    seen = set()
    for i, (node, children) in enumerate(keys):
        raw = node['name'].split(' | ', 1)[1]
        name = raw.rsplit('.', 1)[0] if raw[-4:-3] == '.' and raw[-3:].isdigit() else raw
        if name == 'Shift':
            name = 'Shift left' if node['translation'][0] < 0 else 'Shift right'
        if name in ('Control', 'Super') and node['translation'][0] > 0:
            name += ' right'
        seen.add(name)
        entry = faces[name]
        assert bool(children) == bool(entry['polygons']), (kit, name)
        x, y = i % COLS * width, 75 + i // COLS * height
        draw.rounded_rectangle((x+4, y+4, x+width-4, y+height-4), 8, fill=BG)
        draw.text((x+11, y+10), caption(name, entry['source']), font=label, fill='white')
        card, center = card_crop(cards[entry['source']], entry)
        face = draw_face(model, node, children, card.size, center)
        if card.width <= (width-22)//2:
            for j, tile in enumerate((card, face)):
                mid = x + width*(2*j+1)//4
                sheet.paste(tile, (mid-tile.width//2, y+44+(150-tile.height)//2))
            draw.text((x+14,y+188), 'Kit card', font=small, fill='#b9bdc6')
            draw.text((x+width//2+14,y+188), 'Web mesh', font=small, fill='#b9bdc6')
        else:
            for j, (tile, text) in enumerate(zip((card, face), ('Kit card', 'Web mesh'))):
                sheet.paste(tile, (x+(width-tile.width)//2, y+34+87*j))
                draw.text((x+14,y+110+87*j), text, font=small, fill='#b9bdc6')
    assert set(faces) == seen, (kit, set(faces) - seen)
    sheet.save(outgoing / f'{kit}.webp', quality=91)
    print(f'{kit}: verified {len(keys)} mesh positions and compared each face', flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    noire = Model(ROOT / 'web/public/noire.glb')
    positions = {tuple(round(node['translation'][i], 5) for i in (0,2)) for node, _ in noire.keys()}
    for kit in BASE:
        review(kit, args.destination, positions)
    names = {
        'botanical': 'Botanical 2', 'striker': 'Striker 2', 'oblivion': 'Oblivion v3.1 Git Base',
        '80082': '8008 2 Standard', 'metropolis': 'Metropolis R2', 'wob': 'WoB', 'bow': 'Minimal 2 (BoW)',
    }
    links = ''.join(f'<li><a href="{kit}.webp">{html.escape(name)}</a></li>' for kit, name in names.items())
    (args.destination / 'index.html').write_text(f'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>NorDe keycap comparison</title><style>
body {{margin:4rem auto;max-width:45rem;padding:0 1rem;background:#151719;color:#f0efed;
font:18px/1.6 system-ui}} a {{color:#aecbeb}} li {{padding:.25rem 0}}
</style><main><h1>NorDe keycap comparison</h1>
<p>Each sheet pairs all 88 official kit-card faces with the studio’s exported meshes at equal scale.
The plain orthographic mesh view isolates legend shape, size and placement from the studio lighting.</p>
<ul>{links}</ul></main></html>
''', encoding='utf-8')


if __name__ == '__main__':
    main()
