"""Export the current Noire scene with portable surface maps for the viewer."""
import json
import math
import runpy
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / 'build_scene.py'
output = ROOT / 'web' / 'public'
output.mkdir(exist_ok=True, parents=True)
# Use the same materials, geometry and camera calibration as the stills.
sys.argv = [str(source), '--', '--keycaps', 'noire', '--output-dir', str(output)]
model = runpy.run_path(str(source))


def center_of_volume(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    center = Vector()
    volume = 0.0
    matrix = obj.matrix_world
    for tri in mesh.loop_triangles:
        a, b, c = (matrix @ mesh.vertices[i].co for i in tri.vertices)
        tetra = a.dot(b.cross(c)) / 6
        center += (a + b + c) * (tetra / 4)
        volume += tetra
    if abs(volume) < 1e-10:
        raise ValueError(f'No closed volume for {obj.name}')
    return center / volume


def body_properties(parts, root):
    mass = sum(weight for weight, _, _ in parts)
    center = sum((point * weight for weight, point, _ in parts), Vector()) / mass
    dimensions = np.array([sizes for _, _, sizes in parts])
    offsets = np.array([point - center for _, point, _ in parts])
    weights = np.array([weight for weight, _, _ in parts])[:, None]
    second = np.sum(weights * (dimensions**2 / 12 + offsets**2), axis=0)
    inertia = np.sum(second) - second
    center -= root.matrix_world.translation
    return {'mass': round(mass, 4), 'center': [center.x, center.z, -center.y],
            'inertia': [inertia[0], inertia[2], inertia[1]]}


keyboard = model['keyboard_contact']
rest = model['rest_contact']
deskmat = model['deskmat']
case, steel, body = (model[name] for name in ('case', 'insert', 'body'))
bpy.context.view_layer.update()
# Use the published metric values. The listed imperial Alu/SS value differs.
steel_mass = (3.84 - 2.64) * 7900 / (7900 - 2700)
keys = [obj.matrix_world.translation for obj in keyboard.children if obj.name.startswith('Key | ')]
key_center = sum(keys, Vector()) / len(keys)
key_center.z -= .003  # PCB, plate and switches sit below the key tops.
keyboard_mass = body_properties([
    (steel_mass, center_of_volume(steel), (.347, .138, .008)),
    (3.84 - steel_mass - .26, center_of_volume(case), (.355, .143, .024)),
    (.26, key_center, (.338, .131, .014)),
], keyboard)


def rest_mass_properties():
    # Integrate the modeled wedge with the aluminum/wood boundary at each
    # height. Outside rounding, underside rebates and hidden holes are approximate.
    width = model['REST_WIDTH'] / 1000
    depth = model['REST_DEPTH'] / 1000
    height = model['REST_REAR'] / 1000
    y0 = model['rest_y0'] / 1000
    slope = math.tan(math.radians(model['REST_ANGLE']))
    y, z = np.meshgrid((np.arange(320) + .5) * depth / 320,
                       (np.arange(160) + .5) * height / 160)
    front = .00013 + z * .129
    rear = depth - (.00013 + z * .126)
    inside = (y >= front) & (y <= rear) & (z <= height - (depth - model['REST_TOP_REAR_INSET'] / 1000 - y)*slope)
    seam = np.interp(z, (0, .00902, .01018, height), (.01555, .01555, .02342, .023))
    cell_volume = (width - .0014) * depth * height / y.size
    masses = np.where(y < seam, 2700, 610) * cell_volume * inside
    mass = masses.sum()
    cy, cz = (np.sum(masses * axis) / mass for axis in (y, z))
    x2 = mass * (width - .0014)**2 / 12
    y2 = np.sum(masses * (y - cy)**2)
    z2 = np.sum(masses * (z - cz)**2)
    return {'mass': round(float(mass), 4), 'center': [0, float(cz), -(y0 + float(cy))],
            'inertia': [float(y2 + z2), float(x2 + y2), float(x2 + z2)]}


def pixels_of(image):
    width, height = image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    return pixels.reshape(height, width, 4)


def image_from(name, rgb, color_space):
    height, width = rgb.shape[:2]
    image = bpy.data.images.new(name, width, height, alpha=False)
    image.colorspace_settings.name = color_space
    pixels = np.ones((height, width, 4), dtype=np.float32)
    pixels[:, :, :3] = rgb
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    return image


def normal_image(name, height, scale_x, scale_y):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * scale_x / 2
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * scale_y / 2
    normal = np.stack((-dx, -dy, np.ones_like(dx)), axis=2)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    return image_from(name, normal * .5 + .5, 'Non-Color')


def link_normal(material, image, uv_name=None):
    nodes, links = material.node_tree.nodes, material.node_tree.links
    texture = nodes.new('ShaderNodeTexImage')
    texture.image = image
    normal = nodes.new('ShaderNodeNormalMap')
    if uv_name:
        uv = nodes.new('ShaderNodeUVMap')
        uv.uv_map = normal.uv_map = uv_name
        links.new(uv.outputs[0], texture.inputs['Vector'])
    links.new(texture.outputs['Color'], normal.inputs['Color'])
    links.new(normal.outputs[0], nodes.get('Principled BSDF').inputs['Normal'])


# glTF stores resolved PBR textures instead of Blender's node graphs.
cloth = bpy.data.materials['Deskmat | Disintegration printed textile']
nodes, links = cloth.node_tree.nodes, cloth.node_tree.links
shader = nodes.get('Principled BSDF')
print_node = next(node for node in nodes if node.type == 'TEX_IMAGE' and 'plain weave' not in node.image.name)
mask = pixels_of(print_node.image)[:, :, :1]
linear = np.array([.008, .008, .010]) + mask * (np.array([.66, .64, .58]) - [.008, .008, .010])
srgb = np.where(linear < .0031308, linear * 12.92, 1.055 * linear**(1 / 2.4) - .055)
print_node.image = image_from('Disintegration | print albedo', srgb, 'sRGB')
links.new(print_node.outputs['Color'], shader.inputs['Base Color'])
weave = pixels_of(bpy.data.images['Deskmat | plain weave height'])[:, :, 0]
# A tiny repeat texture is distributed separately. Three.js repeats it in
# physical meters so the print UVs work with the core glTF texture set.
weave_image = normal_image('Disintegration | weave normal', weave, 4.95, 4.95)
weave_image.filepath_raw = str(output / 'weave.png')
weave_image.file_format = 'PNG'
weave_image.save()
links.remove(shader.inputs['Normal'].links[0])

wood = model['wood']
grain = pixels_of(bpy.data.images['Walnut | roughness (R) and pore relief (G)'])
wood_shader = wood.node_tree.nodes.get('Principled BSDF')
wood_nodes, wood_links = wood.node_tree.nodes, wood.node_tree.links
roughness_texture = wood_nodes.new('ShaderNodeTexImage')
roughness_texture.image = image_from('Walnut | roughness', np.repeat(
    (.34 + .58 * grain[:, :, :1]), 3, axis=2), 'Non-Color')
channels = wood_nodes.new('ShaderNodeSeparateColor')
wood_links.new(roughness_texture.outputs['Color'], channels.inputs['Color'])
wood_links.new(channels.outputs['Green'], wood_shader.inputs['Roughness'])
link_normal(wood, normal_image('Walnut | pore normal', grain[:, :, 1], 1.0, 1.0))
# Exporter ignores procedural roughness on metal, so use the sampled midpoint.
for material in bpy.data.materials:
    if material.node_tree is None:
        continue
    shader = material.node_tree.nodes.get('Principled BSDF')
    if shader and shader.inputs['Roughness'].is_linked:
        socket = shader.inputs['Roughness']
        mapping = socket.links[0].from_node
        if mapping.type == 'MAP_RANGE':
            socket.default_value = (mapping.inputs['To Min'].default_value +
                                    mapping.inputs['To Max'].default_value) / 2
            material.node_tree.links.remove(socket.links[0])

keyboard.name = 'Keyboard'
rest.name = 'Wrist rest'
deskmat.name = 'Deskmat'
edge = bpy.data.objects['Overlock stitching along rounded perimeter']
edge.name = 'Mat stitching'
edge.data.bevel_resolution = 0
bpy.ops.object.select_all(action='DESELECT')
edge.select_set(True)
bpy.context.view_layer.objects.active = edge
bpy.ops.object.convert(target='MESH')
edge = bpy.context.view_layer.objects.active
# Converting the seam by itself leaves the original hierarchy selectable.
for obj in [keyboard, *keyboard.children_recursive, rest, *rest.children_recursive, deskmat, edge]:
    if obj.type in {'MESH', 'EMPTY'}:
        obj.select_set(True)

bpy.ops.export_scene.gltf(filepath=str(output / 'noire.glb'), use_selection=True,
                          export_apply=True, export_materials='EXPORT',
                          export_format='GLB', export_yup=True)


def web_coords(vector):
    return [vector[0], vector[2], -vector[1]]


def camera_info(camera, target, height):
    return {'position': web_coords(camera.location), 'target': web_coords(target),
            'fov': math.degrees(2 * math.atan(math.tan(camera.data.angle_x / 2) * height / 1400)),
            'aspect': 1400 / height}


close_target = model['metres']((38, 24, 12))
camera = model['camera']('Web comparison camera', (365, -430, 345), (38, 24, 12), 460, lens=51)
overhead = model['top']
rear_target = model['metres']((1, 86, 21))
metadata = {
    'keyboard': keyboard_mass, 'rest': rest_mass_properties(),
    'camera': camera_info(camera, close_target, 900),
    'rear': camera_info(model['rear'], rear_target, 900),
    'overhead': {'position': web_coords(overhead.location),
                 'target': [0, 0, -overhead.location.y],
                 'width': overhead.data.ortho_scale, 'aspect': 1400 / 915},
    'restGap': model['GAP'] / 1000,
    'matCenterZ': -model['mat_center_y'] / 1000,
}
(output / 'scene.json').write_text(json.dumps(metadata, indent=2) + '\n')
print(metadata, flush=True)
