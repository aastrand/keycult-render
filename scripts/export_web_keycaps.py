"""Export each alternate keycap kit with its original legends."""
from pathlib import Path
import runpy
import sys

import bpy

root = Path(__file__).resolve().parents[1]
output = root / 'web' / 'public'
source = root / 'build_scene.py'
kit = sys.argv[sys.argv.index('--') + 1]
if kit not in ('dualshot2', 'foundation'):
    raise ValueError(f'Unsupported keycap kit: {kit}')
sys.argv = [str(source), '--', '--keycaps', kit, '--output-dir', str(output)]
model = runpy.run_path(str(source))
keyboard = model['keyboard_contact']
bpy.ops.object.select_all(action='DESELECT')
for key in keyboard.children:
    if key.name.startswith('Key | '):
        key.select_set(True)
        for obj in key.children_recursive:
            obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(output / f'caps-{kit}.glb'), use_selection=True,
                          export_apply=True, export_materials='EXPORT', export_yup=True)
