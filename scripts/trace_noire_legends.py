"""Trace reference crops into vector outlines in cap-local millimeters."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('tkl', type=Path, help='NovelKeys Noire R2 TKL reference at its native 3841 × 2161 resolution')
parser.add_argument('international', type=Path, help='GMK Noire R2 International reference at 2000 × 1500')
parser.add_argument('output', type=Path, help='Destination directory for crops and traces.json')
options = parser.parse_args()
root = options.output
base, intl = options.tkl, options.international
jobs = {}

for source, expected in ((base, b'3841x2161'), (intl, b'2000x1500')):
    size = subprocess.check_output(['magick', 'identify', '-ping', '-format', '%wx%h', str(source)])
    if size != expected:
        parser.error(f'{source} must have native dimensions {expected.decode()}')


def tkl(name, left, center_y, units=1, crop=None):
    pitch = 51.92
    right = left + units*pitch
    center_x = (left+right)/2
    # Register the reference face center to the 1u pitch across the photo.
    center_x += (center_x-700)*.0068
    bounds = crop or (left+8, center_y-23, right-7, center_y+13)
    jobs[name] = (base, 3841/1800, 19.05/pitch, (center_x, center_y), bounds)


def nordic(name, col, row, crop=None):
    lefts = (20, 118, 217, 316, 414, 512, 610, 708, 806, 904, 1002)
    tops = (45, 145, 242, 337, 432, 527)
    x, y = lefts[col], tops[row]
    accented = name in ('Å', 'Ä', 'Ö')
    center_y = y + (44.5 if accented or name in ('E', 'M') else 49)
    crop = crop or (x+16, y+(-1 if accented else 5), x+82, y+71)
    jobs[name] = (intl, 1, 19.05/98.2, (310+x+48, 358+center_y),
                  tuple(v+offset for v, offset in zip(crop, (310,358,310,358))))

for i, left in enumerate([378,430,482,534,612,664,716,768,846,898,950,1002], 1):
    tkl(f'F{i}', left, 211)
for i, key in enumerate(('PrtSc','Scroll','Pause')):
    tkl(key, 1077+51.92*i, 211)
for i, key in enumerate(('Insert','Home','PgUp')):
    tkl(key, 1077+51.92*i, 281)
for i, key in enumerate(('Delete','End','PgDn')):
    tkl(key, 1077+51.92*i, 333)
tkl('1',326,281)
tkl('Backspace', 949,281,2)
tkl('Tab',274,333,1.5)
for i, key in enumerate('QWERTYUIOP'):
    if key != 'E':
        tkl(key, 352+i*51.92,333)
tkl('Caps Lock',274,385,1.75)
for i,key in enumerate('ASDFGHJKL'):
    tkl(key, 365+i*51.92,385)
tkl('F',493,662)
tkl('J',545,662)
for i,key in enumerate('ZXCVBNM'):
    if key != 'M':
        tkl(key, 391+i*51.92,437)
tkl('Shift left',274,714,1.25)
tkl('Shift right',910,437,2.75)
tkl('System',859,489,1.25)
tkl('Menu',924,489,1.25)
tkl('Control',989,489,1.25)
tkl('ISO Enter',976,636,1.5,(996,595,1048,621))
for key,left,y in [('↑',1129,437),('←',1077,489),('↓',1129,489),('→',1181,489)]:
    tkl(key,left,y)
tkl('Esc diffraction',1257,557,1,(1265,535,1300,574))
tkl('Esc disintegration',1412,557,1,(1419,535,1455,574))
for key,left in [('Control novelty',1257),('Super novelty',1321),('Alt novelty',1386)]:
    tkl(key,left,765,1.25,(left+7,744,left+58,780))

for key,col,row in [
    ('§',0,2),('2',1,2),('3',2,2),('4',3,2),('5',4,2),
    ('6',3,1),('7',4,1),('8',5,1),('9',6,1),('0',7,1),
    ('+',5,2),('´',9,1),('Å',4,3),('¨',6,3),('Ö',0,4),
    ('Ä',1,4),("'",6,4),('<',6,5),(',',2,5),('.',3,5),('-',4,5),
    ('E',1,3),('M',1,5),
]:
    nordic(key,col,row)
jobs['Alt Gr'] = (intl, 1, 19.05/98.2, (310+229,358+671), (310+184,358+638,310+282,358+686))

out = root/'crops'
out.mkdir(parents=True, exist_ok=True)


def trace(item):
    key, (src,scale,mm,(cx,cy),box) = item
    x,y,x1,y1=map(lambda p: round(p*scale),box)
    w,h=x1-x,y1-y
    index = job_indices[key]
    target=out/f'{index:02}.png'
    mask=out/f'{index:02}.pbm'
    subprocess.run(['magick',str(src),'-crop',f'{w}x{h}+{x}+{y}','+repage',str(target)],check=True)
    subprocess.run(['magick',str(target),'-colorspace','gray','-threshold','57%','-negate',str(mask)],check=True)
    data=json.loads(subprocess.check_output(['potrace','-b','geojson','-t','2','-O','.16','-o','-',str(mask)]))
    polygons=[]
    for feature in data['features']:
        rings=feature['geometry']['coordinates']
        if any(px<.2 or px>w-.2 or py<.2 or py>h-.2 for px,py in rings[0]):
            continue
        polygons.append([[[round((x+px-cx*scale)*mm/scale,3),round((cy*scale-y-h+py)*mm/scale,3)]
                          for px,py in ring[:-1]] for ring in rings])
    return key, {
        'polygons': polygons, 'crop': target.name, 'source': src.name,
        'native_crop': [w, h, x, y], 'scale_mm': mm/scale, 'center': [cx*scale, cy*scale],
    }


job_indices = {key: index for index, key in enumerate(jobs)}
with ThreadPoolExecutor(max_workers=8) as pool:
    records=dict(pool.map(trace,jobs.items()))
if not all(record['polygons'] for record in records.values()):
    raise ValueError('One or more reference crops do not contain a legend')
(root/'traces.json').write_text(json.dumps(records, ensure_ascii=False, separators=(',', ':'))+'\n')
print('Keys',len(records))
for k,a in records.items():
    pairs=[p for poly in a['polygons'] for p in poly[0]]
    print(k,a['crop'],len(a['polygons']), 'bounds',
          tuple(round(v,1) for v in (min((x for x,y in pairs),default=0), max((x for x,y in pairs),default=0),
          min((y for x,y in pairs),default=0),max((y for x,y in pairs),default=0))))
