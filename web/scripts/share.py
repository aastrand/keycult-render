"""Pack the model as JSON for hosts that don't serve .glb files to visitors.

Usage: python3 web/scripts/share.py OUTPUT_DIRECTORY (requires Pillow)
"""
import base64
import io
import json
from pathlib import Path
import struct
import sys

from PIL import Image

def pack(source, output):
    data = source.read_bytes()
    json_size = struct.unpack_from('<I', data, 12)[0]
    gltf = json.loads(data[20:20 + json_size])
    binary = data[28 + json_size:]
    image_views = {image['bufferView']: image for image in gltf.get('images', [])}
    packed = bytearray()
    for index, view in enumerate(gltf['bufferViews']):
        start = view.get('byteOffset', 0)
        chunk = binary[start:start + view['byteLength']]
        if index in image_views:
            image = image_views[index]
            # Normal and roughness maps hold data, so keep them closer to lossless.
            precise = any(word in image['name'] for word in ('normal', 'roughness'))
            stream = io.BytesIO()
            Image.open(io.BytesIO(chunk)).convert('RGB').save(
                stream, 'WEBP', quality=94 if precise else 90, method=6)
            print(image['name'], len(chunk), '->', stream.tell())
            chunk = stream.getvalue()
            image['mimeType'] = 'image/webp'
        packed += bytes(-len(packed) % 4)
        view['byteOffset'] = len(packed)
        view['byteLength'] = len(chunk)
        packed += chunk
    packed += bytes(-len(packed) % 4)
    gltf['buffers'] = [{'byteLength': len(packed)}]
    text = json.dumps(gltf, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    glb = (struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(packed)) +
           struct.pack('<I4s', len(text), b'JSON') + text +
           struct.pack('<I4s', len(packed), b'BIN\0') + packed)
    output.write_text(json.dumps({'glb': base64.b64encode(glb).decode()}))
    print(output.name, output.stat().st_size)


dist = Path(sys.argv[1])
public = Path(__file__).resolve().parents[1] / 'public'
for source in public.glob('*.glb'):
    name = 'model' if source.stem == 'noire' else source.stem
    pack(source, dist / f'{name}.json')
    (dist / source.name).unlink(missing_ok=True)
