"""Render isolated, scale-matched keycap faces from a saved Keycult scene."""

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys

import bpy
from mathutils import Vector

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('destination', type=Path)
parser.add_argument('--exposure', type=float, default=0,
                    help='Inspection exposure adjustment in EV')
parser.add_argument('--expected-count', type=int,
                    help='Require this many keycaps in the saved Blender scene')
settings = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
destination = settings.destination.resolve()
destination.mkdir(parents=True, exist_ok=True)

source = bpy.context.scene
caps = sorted(
    (obj for obj in source.objects if obj.type == 'MESH' and obj.name.startswith('Key | ')),
    key=lambda obj: (-round(obj.location.y, 5), obj.location.x),
)
if not caps:
    parser.error('No keycaps found. Expected mesh objects named "Key | …".')
if settings.expected_count is not None and len(caps) != settings.expected_count:
    parser.error(f'Expected {settings.expected_count} keycaps, found {len(caps)}')
scene = bpy.data.scenes.new('Keycult | individual keycap faces')
bpy.context.window.scene = scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = source.view_settings.view_transform
scene.view_settings.exposure = settings.exposure
scene.world = bpy.data.worlds.new('Face review ambience')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .25

pixels_per_mm = 12
sheet_width = 250
row_height = 42
rows_per_sheet = 5
sheet_height = row_height * rows_per_sheet
camera_data = bpy.data.cameras.new('Orthographic face inspection')
camera_data.type = 'ORTHO'
camera_data.ortho_scale = sheet_width/1000
camera = bpy.data.objects.new(camera_data.name, camera_data)
scene.collection.objects.link(camera)
camera.location = (sheet_width/2000, -sheet_height/2000, .35)
scene.camera = camera
scene.render.resolution_x = sheet_width*pixels_per_mm
scene.render.resolution_y = sheet_height*pixels_per_mm
light_data = bpy.data.lights.new('Broad neutral key', 'AREA')
light_data.energy = 44
light_data.shape = 'DISK'
light_data.size = .16
light = bpy.data.objects.new(light_data.name, light_data)
light.location = (.125, .19, .23)
light.rotation_euler = (Vector((.125, -.105, 0))-light.location).to_track_quat('-Z', 'Y').to_euler()
scene.collection.objects.link(light)

sheets = [[]]
manifest = []
x = 0
row = 0
for index, cap in enumerate(caps, 1):
    copies = [cap.copy(), *(child.copy() for child in cap.children)]
    face, *legends = copies
    face.parent = None
    face.rotation_euler = (0, 0, 0)
    for legend in legends:
        legend.parent = face
    bounds = list(zip(*face.bound_box))
    width = math.ceil((max(bounds[0])-min(bounds[0]))*1000)+5
    depth = math.ceil((max(bounds[1])-min(bounds[1]))*1000)+5
    if x+width > sheet_width:
        x = 0
        row += 1
    if row == rows_per_sheet:
        sheets.append([])
        row = 0
    y = row*row_height
    face.location = ((x+width/2)/1000, -(y+depth/2)/1000, 0)
    sheets[-1].extend(copies)
    manifest.append({
        'id': index, 'key': cap.name.split(' | ', 1)[1],
        'sheet': len(sheets), 'box': [i*pixels_per_mm for i in (width, depth, x, y)],
        'x_mm': round(cap.location.x*1000, 3), 'y_mm': round(cap.location.y*1000, 3),
        'profile': cap.get('Cherry CAD mesh'),
        'reference': cap.get('Legend reference', cap.get('Noire legend reference')),
        'reference_card': cap.get('Legend kit card'),
    })
    x += width

(destination / 'faces.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n')
for index, objects in enumerate(sheets, 1):
    for obj in objects:
        scene.collection.objects.link(obj)
    scene.render.filepath = str(destination / f'sheet-{index:02}.png')
    bpy.ops.render.render(write_still=True)
    for obj in objects:
        bpy.data.objects.remove(obj, do_unlink=True)

faces = destination / 'faces'
faces.mkdir(exist_ok=True)
for entry in manifest:
    width, height, left, top = entry['box']
    subprocess.run([
        'magick', str(destination / f"sheet-{entry['sheet']:02}.png"),
        '-crop', f'{width}x{height}+{left}+{top}', '+repage',
        str(faces / f"{entry['id']:02}.png"),
    ], check=True)
