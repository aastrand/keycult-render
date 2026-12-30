import math
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output'
KEYBOARD_WIDTH = 355.0
KEYBOARD_DEPTH = 143.0
CASE_FRONT = 19.8
CASE_REAR = 40.56
FEET = 1.75
KEYBOARD_SINK = 1.50
REST_FEET = 0.9
REST_SINK = 0.40
TYPING_ANGLE = 8.5
REST_WIDTH = 356.0
REST_DEPTH = 68.5
REST_REAR = 20.0
REST_ANGLE = 8.0
BAR_DEPTH = 23.0
GAP = .15  # The rest sits against the keyboard. A hairline keeps the meshes apart.
REST_TOP_REAR_INSET = 3.63
WALNUT_PATCH = (364.0, 91.0)
WALNUT_PIXELS = (1024, 4096)
WALNUT_DARK = (.292, .160, .065)
WALNUT_LIGHT = (.390, .226, .094)
UNIT = 19.05
MAT_WIDTH = 965.2
MAT_DEPTH = 400.05
MAT_THICKNESS = 3.5
MAT_CORK = .8
NOIRE_MAT_DEPTH = 400
# Disintegration's bottom row divider is centered at y=703 in the 800 px print.
NOIRE_MAT_FRONT_CLEARANCE = 48.5

REFERENCE_KITS = {
    'botanical': 'GMK CYL Botanical 2',
    'striker': 'GMK CYL Striker 2',
    'oblivion': 'GMK CYL Oblivion v3.1 Git Base',
    '80082': 'GMK CYL 8008 2 Standard',
    'metropolis': 'GMK CYL Metropolis R2',
    'wob': 'GMK CYL NorDe WoB',
    'bow': 'GMK CYL Minimal 2 BoW',
}
KEYCAP_NAMES = {'foundation': 'GMK Foundation CYL R2', 'noire': 'GMK CYL Noire R2',
                'dualshot2': 'GMK CYL Dualshot 2', **REFERENCE_KITS}

parser = argparse.ArgumentParser(description='Build and render the Keycult TKL study.')
parser.add_argument('--keycaps', choices=KEYCAP_NAMES, default='foundation')
parser.add_argument('--deskmat', choices=('wool', 'diffraction', 'disintegration'),
                    help='Choose a mat. Noire defaults to Disintegration, other kits to wool.')
parser.add_argument('--noire-ivory-accents', action='store_true',
                    help='Render the Noire deskmat close-up with ivory Esc and arrow caps.')
parser.add_argument('--output-dir', type=Path, default=OUT,
                    help='Directory for the Blender scene and rendered views.')
options = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT = options.output_dir.expanduser().resolve()
OUT.mkdir(parents=True, exist_ok=True)
keycap_kit = options.keycaps
deskmat_style = options.deskmat or ('disintegration' if keycap_kit == 'noire' else 'wool')
comparison_only = options.deskmat in ('diffraction', 'disintegration') or options.noire_ivory_accents
if deskmat_style != 'wool' and keycap_kit != 'noire':
    parser.error('Diffraction and Disintegration require --keycaps noire')
if options.noire_ivory_accents and deskmat_style == 'wool':
    parser.error('--noire-ivory-accents requires a Noire deskmat')

# The side taper deepens toward the rear. The lower rear wall has its own
# continuous slope across both the aluminum and the stainless steel.
LOWER_CASE_PROFILE = [
    (0.0, 4.10, 1.12),
    (0.23, 3.79, 1.26),
    (0.78, 3.19, 1.45),
    (1.72, 2.30, 1.73),
    (3.05, 1.26, 2.02),
    (4.38, .48, 2.31),
    (5.39, .09, 2.49),
    (5.95, 0, 2.56),
]
REAR_JOIN_HEIGHT = 15.2
REAR_WALL_DRAFT = 2.35
REAR_UNDERSIDE_BREAK = 122.0
REAR_UNDERSIDE_RISE = 3.0
REAR_UNDERSIDE_BLEND = 4.0
SIDE_BEVEL_INSETS = [3.1, 2.50, 2.18, 1.71, 1.19, .66, .23, 0]
SIDE_FRONT_UPPER_WALL = 9.0
SIDE_REAR_UPPER_WALL = 11.0
FRONT_LOWER_INSETS = [1.50, 1.20, .84, .48, .23, .08, .02, 0]
FRONT_BEVEL_RISE = 12.2
FRONT_TOP_RECESS = 1.05


def metres(point):
    return tuple(value / 1000 for value in point)


def material(name, color, roughness, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Metallic'].default_value = metallic
    shader.inputs['Roughness'].default_value = roughness
    return mat


def varied_roughness(mat, scale, low, high):
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    coordinate = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 1.0
    remap = nodes.new('ShaderNodeMapRange')
    remap.inputs['To Min'].default_value = low
    remap.inputs['To Max'].default_value = high
    links.new(coordinate.outputs['Object'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], remap.inputs['Value'])
    links.new(remap.outputs['Result'], nodes.get('Principled BSDF').inputs['Roughness'])


def black_anodized_aluminum(name, reflectance):
    mat = material(name, (reflectance,)*3, .46, .18)
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Specular IOR Level'].default_value = .30
    varied_roughness(mat, 11000, .435, .485)
    return mat


def studio_floor(height, center_y):
    table = material('Studio floor | graphite fading to black', (.039, .039, .039), .9)
    nodes, links = table.node_tree.nodes, table.node_tree.links
    surface = nodes.get('Principled BSDF')
    surface.inputs['Specular IOR Level'].default_value = .14
    geometry = nodes.new('ShaderNodeNewGeometry')
    distance = nodes.new('ShaderNodeVectorMath')
    distance.operation = 'DISTANCE'
    distance.inputs[1].default_value = metres((0, center_y, height))
    fade = nodes.new('ShaderNodeMapRange')
    fade.interpolation_type = 'SMOOTHERSTEP'
    fade.inputs['From Min'].default_value = .43
    fade.inputs['From Max'].default_value = 1.65
    black = nodes.new('ShaderNodeEmission')
    black.inputs['Strength'].default_value = 0
    mix = nodes.new('ShaderNodeMixShader')
    links.new(geometry.outputs['Position'], distance.inputs[0])
    links.new(distance.outputs['Value'], fade.inputs['Value'])
    links.new(fade.outputs['Result'], mix.inputs[0])
    links.new(surface.outputs['BSDF'], mix.inputs[1])
    links.new(black.outputs['Emission'], mix.inputs[2])
    links.new(mix.outputs['Shader'], nodes.get('Material Output').inputs['Surface'])
    # The rim is beyond every camera's clip range. The world and the unlit
    # part of the floor both return black to camera rays.
    bpy.ops.mesh.primitive_plane_add(size=24, location=metres((0, center_y, height)))
    floor = bpy.context.object
    floor.name = 'Studio floor | seamless graphite'
    floor.data.materials.append(table)


def bevel(obj, width, segments=4):
    modifier = obj.modifiers.new('Edge radius (visual proxy)', 'BEVEL')
    modifier.width = width / 1000
    modifier.segments = segments
    modifier.harden_normals = True
    normals = obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
    normals.keep_sharp = True


def solid(name, lower, upper, mat=None, cap_faces=None):
    verts = [metres(p) for p in lower + upper]
    mesh = bpy.data.meshes.new(name)
    count = len(lower)
    caps = cap_faces if cap_faces is not None else [tuple(range(count))]
    faces = [tuple(reversed(cap)) for cap in caps]
    faces += [tuple(count+i for i in cap) for cap in caps]
    for i in range(count):
        j = (i + 1) % count
        faces.append((i, j, count + j, count + i))
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mat:
        mesh.materials.append(mat)
    return obj


def wedge(name, x0, x1, y0, y1, base, front, rear, mat=None):
    return solid(name, [
        (x0, y0, base), (x1, y0, base), (x1, y1, base), (x0, y1, base),
    ], [
        (x0, y0, front), (x1, y0, front), (x1, y1, rear), (x0, y1, rear),
    ], mat)


def level_box(name, x0, x1, y0, y1, lower, upper, mat=None):
    return wedge(name, x0, x1, y0, y1, lower, upper, upper, mat)


def flat_prism(name, profile, lower, upper, mat=None):
    return solid(name, [(x, y, lower) for x, y in profile],
                 [(x, y, upper) for x, y in profile], mat)


def outline(x0, x1, y0, y1, radius, seam=None, steps=7, stations=()):
    points = []
    corners = [
        (x1-radius, y0+radius, -90), (x1-radius, y1-radius, 0),
        (x0+radius, y1-radius, 90), (x0+radius, y0+radius, 180),
    ]
    for corner, (cx, cy, start) in enumerate(corners):
        for i in range(steps+1):
            angle = math.radians(start + i * 90 / steps)
            points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
        if corner in (0, 2):
            edge_stations = (seam,) if seam is not None else stations
            if corner == 0:
                points.extend((x1, y) for y in edge_stations)
            else:
                points.extend((x0, y) for y in reversed(edge_stations))
    return points


def shell(name, rings, materials, seam_positions=None, lower_breaks=()):
    vertices = []
    vertex_indices = []
    extra_breaks = set(lower_breaks[1:])
    for level, ring in enumerate(rings):
        indices = {}
        for i, point in enumerate(ring):
            if level and point[1] in extra_breaks:
                continue
            indices[i] = len(vertices)
            vertices.append(metres(point))
        vertex_indices.append(indices)
    faces = []
    indices = []

    def cap(layer, reverse):
        seam = None if seam_positions is None else seam_positions[layer]
        if layer == 0 and lower_breaks:
            boundaries = (-math.inf, *lower_breaks, math.inf)
            for low, high in zip(boundaries, boundaries[1:]):
                face = [index for i, index in vertex_indices[layer].items()
                        if low <= rings[layer][i][1] <= high]
                faces.append(tuple(reversed(face)))
                indices.append(0)
            return
        for material_index in range(1 if seam is None else 2):
            face = [index for i, index in vertex_indices[layer].items()
                    if seam is None or rings[layer][i][1] == seam
                    or (rings[layer][i][1] > seam) == bool(material_index)]
            faces.append(tuple(reversed(face)) if reverse else tuple(face))
            indices.append(material_index if seam_positions is not None else 0)

    cap(0, True)
    for layer in range(len(rings)-1):
        low, high = vertex_indices[layer:layer+2]
        loop = tuple(high)
        for i, j in zip(loop, (*loop[1:], loop[0])):
            # Only the bottom needs the extra facet segments. Join them into
            # the original side panels without subdividing the switch deck.
            span = [index for k, index in low.items()
                    if (i <= k <= j if i < j else k >= i or k <= j)]
            if j < i:
                span = span[1:] + span[:1]
            faces.append((*span, high[j], high[i]))
            y_pair = rings[layer][i][1], rings[layer][j][1]
            indices.append(int(seam_positions is not None and sum(y_pair)/2 > seam_positions[layer]))
    cap(len(rings)-1, False)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for mat in materials:
        mesh.materials.append(mat)
    for polygon, index in zip(mesh.polygons, indices):
        polygon.material_index = index
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def deskmat_weave(material):
    """Make an axis-aligned plain-weave height map in deskmat object space."""
    resolution = 128
    phase = (np.arange(resolution) + .5) * (2 * math.pi / resolution)
    crowns = np.exp(-2.8 * np.sin(phase)**2)
    crossing = np.outer(np.cos(phase), np.cos(phase))
    warp = crowns[None, :] * (.64 + .36 * crossing)
    weft = crowns[:, None] * (.64 - .36 * crossing)
    height = np.maximum(warp, weft)

    tile = bpy.data.images.new('Deskmat | plain weave height', resolution, resolution,
                               alpha=False)
    tile.colorspace_settings.name = 'Non-Color'
    pixels = np.ones((resolution, resolution, 4), dtype=np.float32)
    pixels[:, :, :3] = height[:, :, None]
    tile.pixels.foreach_set(pixels.ravel())
    tile.pack()

    nodes, links = material.node_tree.nodes, material.node_tree.links
    coordinates = nodes.new('ShaderNodeTexCoord')
    scale = nodes.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.inputs['Scale'].default_value = 1 / .00038  # Two yarns at 0.19 mm pitch.
    links.new(coordinates.outputs['Object'], scale.inputs[0])
    weave = nodes.new('ShaderNodeTexImage')
    weave.image = tile
    links.new(scale.outputs['Vector'], weave.inputs['Vector'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .35
    bump.inputs['Distance'].default_value = .000042
    links.new(weave.outputs['Color'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], nodes.get('Principled BSDF').inputs['Normal'])


def stitched_deskmat(style, center_y):
    width, depth, thickness = 900, NOIRE_MAT_DEPTH, 4
    radius = 14
    tag = style.title()
    rubber_mat = material('Deskmat | black rubber backing', (.008, .008, .009), .89)
    border = material('Deskmat | black cloth binding', (.010, .010, .012), .91)
    cloth = material(f'Deskmat | {tag} printed textile', (.012, .012, .014), .91)
    nodes = cloth.node_tree.nodes
    image = nodes.new('ShaderNodeTexImage')
    image.image = bpy.data.images.load(str(ROOT / 'assets' / f'noire-{style}-print.png'))
    image.image.colorspace_settings.name = 'Non-Color'
    image.image.pack()
    colors = nodes.new('ShaderNodeMixRGB')
    colors.inputs[1].default_value = (.008, .008, .010, 1)
    colors.inputs[2].default_value = (.66, .64, .58, 1)
    cloth.node_tree.links.new(image.outputs['Color'], colors.inputs[0])
    shader = nodes.get('Principled BSDF')
    cloth.node_tree.links.new(colors.outputs[0], shader.inputs['Base Color'])
    shader.inputs['Sheen Weight'].default_value = .10
    shader.inputs['Specular IOR Level'].default_value = .23
    deskmat_weave(cloth)

    def perimeter(inset):
        return outline(-width/2+inset, width/2-inset, center_y-depth/2+inset,
                       center_y+depth/2-inset, radius-inset, steps=16)

    rings = [[(x, y, z) for x, y in perimeter(inset)]
             for inset, z in ((.35, -thickness), (0, -3.55), (0, -1.05), (.90, 0))]
    mat = shell(f'GMK Noire | {tag} | 900 × 400 × 4 mm', rings, [border, rubber_mat, cloth])
    cap_size = len(rings[0])
    for face in mat.data.polygons[:cap_size+1]:
        face.material_index = 1
    mat.data.polygons[-1].material_index = 2
    uv = mat.data.uv_layers.new(name='Print')
    for loop in mat.data.loops:
        x, y, _ = mat.data.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (x*1000/width + .5, (y*1000-center_y)/depth + .5)

    thread = material('Deskmat | black edge stitching', (.021, .020, .022), .87)
    stitches = bpy.data.curves.new('Overlock stitching along rounded perimeter', 'CURVE')
    stitches.dimensions = '3D'
    stitches.bevel_depth = .000086
    stitches.bevel_resolution = 2
    stitches.materials.append(thread)
    path = np.array(perimeter(0))
    path = np.vstack((path, path[0]))
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    stitch_pitch = .39
    count = round(length[-1]/stitch_pitch)
    stitch_offsets = np.array([-.31, 0, .28, .38, .44, .51]) * (stitch_pitch/1.25)
    for t in np.linspace(0, length[-1], count, endpoint=False):
        distances = (t + stitch_offsets) % length[-1]
        x, y = (np.interp(distances, length, axis) for axis in path.T)
        dx, dy = x[-1]-x[0], y[-1]-y[0]
        nx, ny = -dy/math.hypot(dx, dy), dx/math.hypot(dx, dy)
        spline = stitches.splines.new('POLY')
        spline.points.add(3)
        for i, inset, z, point in zip((1, 2, 3, 4), (1.72, .87, .30, -.03),
                                      (.035, .045, -.52, -1.12), spline.points, strict=True):
            point.co = (*metres((x[i]+nx*inset, y[i]+ny*inset, z)), 1)
    bpy.context.collection.objects.link(bpy.data.objects.new(stitches.name, stitches))
    return mat, (width, depth, thickness)


def side_shoulder_height(y):
    front = CASE_FRONT-SIDE_FRONT_UPPER_WALL
    rear = CASE_REAR-SIDE_REAR_UPPER_WALL
    return front + (rear-front)*y/KEYBOARD_DEPTH


def keyboard_case(mat):
    half = KEYBOARD_WIDTH/2
    lower_breaks = tuple(REAR_UNDERSIDE_BREAK + REAR_UNDERSIDE_BLEND * step / 12
                         for step in range(13))
    rear_slope = REAR_UNDERSIDE_RISE / (KEYBOARD_DEPTH - REAR_UNDERSIDE_BREAK
                                      - REAR_UNDERSIDE_BLEND / 2)
    rings = []
    for (height, side, radius), side_inset, front_inset in zip(
            LOWER_CASE_PROFILE, SIDE_BEVEL_INSETS, FRONT_LOWER_INSETS, strict=True):
        rise_fraction = height / LOWER_CASE_PROFILE[-1][0]
        ring = []
        for x, y in outline(-half+side, half-side, front_inset, KEYBOARD_DEPTH,
                            radius, stations=lower_breaks):
            # Ease the side taper into the shorter front and rear profiles.
            side_weight = (abs(x) - (half-side-radius)) / radius
            side_weight = min(1.0, max(0.0, side_weight))
            side_weight = side_weight**2 * (3 - 2*side_weight)
            side_height = side_shoulder_height(y)
            face_height = FRONT_BEVEL_RISE if y < KEYBOARD_DEPTH/2 else LOWER_CASE_PROFILE[-1][0]
            z = FEET + rise_fraction * (face_height + side_weight * (side_height-face_height))
            x -= math.copysign(side_weight, x) * (side_inset-side)
            ring.append((x, y, z))
        rings.append(ring)

    # A shallow edge break on the deck, with small eased transitions
    # either side of the main machining facet.
    for inset, drop in [(0,.53), (.04,.43), (.10,.34), (.39,.08), (.49,.025), (.54,0)]:
        ring = []
        deck_front = FRONT_TOP_RECESS+inset
        deck_rear = KEYBOARD_DEPTH-inset
        for x, y in outline(-half+inset, half-inset, deck_front, deck_rear,
                            2.56-inset, stations=lower_breaks):
            normalized_depth = (y-deck_front)/(deck_rear-deck_front)
            deck_height = FEET + CASE_FRONT + (CASE_REAR-CASE_FRONT)*normalized_depth
            ring.append((x, y, deck_height-drop))
        rings.append(ring)

    # Split the long wall at the shoulder before shaping its rearward taper.
    deck_index = len(LOWER_CASE_PROFILE)
    lower_height = LOWER_CASE_PROFILE[-1][0]
    fraction = (REAR_JOIN_HEIGHT-lower_height) / (CASE_REAR-.53-lower_height)
    shoulder = [
        tuple(a + (b-a)*fraction for a, b in zip(low, high))
        for low, high in zip(rings[deck_index-1], rings[deck_index])
    ]
    rings.insert(deck_index, shoulder)
    for level, ring in enumerate(rings):
        for i, (x, y, z) in enumerate(ring):
            rear_blend = max(0, 1-(KEYBOARD_DEPTH-y)/12)
            wall_rise = max(0, z-FEET-2.0)
            setback = REAR_WALL_DRAFT * wall_rise / (CASE_REAR-2.0)
            y -= rear_blend*setback
            if level < deck_index:
                # Blend from zero slope into the rear facet without a crease.
                run = max(0, y - REAR_UNDERSIDE_BREAK)
                blend = min(run, REAR_UNDERSIDE_BLEND)
                ramp = rear_slope * (run - blend + blend**2 / (2 * REAR_UNDERSIDE_BLEND))
                weight = max(0, 1-(z-FEET)/REAR_JOIN_HEIGHT)
                z += ramp * weight
            ring[i] = (x, y, z)
    return shell('No. 2 TKL | continuous chassis envelope', rings, [mat],
                 lower_breaks=lower_breaks)


def rear_reveal(name, half_width, lower, seam, radius, front_y, back_y):
    shoulder = half_width-radius
    center_z = seam-radius
    corner = [(shoulder+radius*math.cos(math.radians(angle)),
               center_z+radius*math.sin(math.radians(angle)))
              for angle in range(0, 91, 9)]
    right = [(half_width, lower), *corner]
    profile = right + [(-x, z) for x, z in reversed(right)]
    return solid(name, [(x, back_y, z) for x, z in profile],
                 [(x, front_y, z) for x, z in profile])


def wrist_shell(mat_bar, mat_wood, y0, y1, seam):
    half = REST_WIDTH/2
    slope = math.tan(math.radians(REST_ANGLE))
    top_rear_y = y1-REST_TOP_REAR_INSET
    rings = []
    seam_positions = []
    # The front plane leans back with the wedge. The narrow, flat chamfer
    # follows the whole top edge, including the walnut at the rear and sides.
    # The bar projects farther rearward above the stepped join.
    for side, front, rear, radius, absolute_z, top_drop, seam_depth in [
        (.72, .78, .78, 2.24, 0.0, None, 15.55),
        (.13, .13, .13, 2.90, .81, None, 15.55),
        (0, 0, 0, 3.09, 1.00, None, 15.55),
        (.09, 1.14, 1.15, 3.00, 9.02, None, 15.55),
        (.10, 1.29, 1.30, 2.98, 10.18, None, 23.42),
        (.12, 1.35, 2.54, 2.88, None, .94, 23.35),
        (.20, 1.42, 2.65, 2.82, None, .82, 23.28),
        (.95, 2.23, 3.52, 2.36, None, .08, 23.04),
        (1.05, 2.35, REST_TOP_REAR_INSET, 2.26, None, 0, 23.00),
    ]:
        ring = []
        seam_y = seam + seam_depth - BAR_DEPTH
        seam_positions.append(seam_y)
        for x, y in outline(-half+side, half-side, y0+front, y1-rear, radius, seam_y):
            z = absolute_z if absolute_z is not None else REST_REAR - (top_rear_y-y)*slope - top_drop
            ring.append((x,y,z))
        rings.append(ring)
    obj = shell('R2 TKL | flat front chamfer, stepped aluminum-to-walnut joint',
                rings, [mat_bar, mat_wood], seam_positions)
    for face in obj.data.polygons[2:-2]:
        if abs(face.normal.x) > .10:
            face.use_smooth = True
    obj['Aluminum depth at top (mm, inferred)'] = 23.0
    obj['Aluminum depth at bottom (mm, inferred)'] = 15.55
    obj['Machined front bevel projected width (mm, inferred)'] = 1.0
    return obj


def xz_prism(name, x0, x1, z0, z1, radius, near_y, far_y, mat=None):
    profile = outline(x0, x1, z0, z1, radius, steps=10)
    return solid(name, [(x, far_y, z) for x, z in profile],
                 [(x, near_y, z) for x, z in profile], mat)


def subtract(obj, cutter):
    bpy.context.view_layer.objects.active = obj
    modifier = obj.modifiers.new('Switch opening', 'BOOLEAN')
    modifier.operation = 'DIFFERENCE'
    modifier.object = cutter
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def union(obj, addition):
    bpy.context.view_layer.objects.active = obj
    modifier = obj.modifiers.new('Continuous baseplate', 'BOOLEAN')
    modifier.operation = 'UNION'
    modifier.object = addition
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(addition, do_unlink=True)


def key_engraving_tool():
    def disc(x, y, radius):
        angles = [2*math.pi*step/40 for step in range(40)]
        return [(x+radius*math.cos(angle), y+radius*math.sin(angle)) for angle in angles]

    def cutter(profile):
        return flat_prism('Key engraving tool', profile, -.55, .16)

    lobes = ((-2.85, -4.35), (2.85, -4.35), (0, -8.65))
    mark = cutter(outline(-1.07, 1.07, -7.5, 12.1, .48))
    for x, y in lobes:
        union(mark, cutter(disc(x, y, 3.8)))
    for x0, x1, y0, y1 in [
        (-3.35, 3.35, .15, 2.25),
        (-4.65, 4.65, 7.7, 9.55),
        (-4.65, -2.75, 5.4, 12.35),
        (2.75, 4.65, 5.4, 12.35),
    ]:
        union(mark, cutter(outline(x0, x1, y0, y1, .48)))
    for x, y in lobes:
        subtract(mark, flat_prism('Key engraving hole tool', disc(x, y, 1.65), -.65, .26))
    return mark


def engrave_key(insert, surface_z):
    center_y = 70.0
    mark = key_engraving_tool()
    mark.location = metres((0, center_y, surface_z))
    mark.rotation_euler.z = math.pi
    subtract(insert, mark)
    insert.data.materials.append(material('Baseplate | shallow key engraving', (.53, .54, .56), .23, 1.0))
    for face in insert.data.polygons:
        if abs(face.center.x) < .010 and abs(face.center.y-center_y/1000) < .016:
            if abs(face.center.z*1000 - (surface_z+.16)) < .015:
                face.material_index = len(insert.data.materials)-1


def smooth_noise(rng, shape, cells):
    """Gaussian-filtered noise in 0..1. Cells give the feature size in pixels (y, x)."""
    fy = np.fft.fftfreq(shape[0])[:, None]
    fx = np.fft.rfftfreq(shape[1])[None, :]
    falloff = np.exp(-2*((fy*cells[0])**2 + (fx*cells[1])**2))
    field = np.fft.irfft2(np.fft.rfft2(rng.standard_normal(shape))*falloff, s=shape)
    return np.clip(.5 + field/field.std()*.2, 0, 1)


def walnut_maps():
    """Generate color and surface maps at real scale, with open pores shared by both."""
    height, width = WALNUT_PIXELS
    scale = width/WALNUT_PATCH[0]
    rng = np.random.default_rng(4117)

    # Slowly wandering growth layers leave broad bands and a few open cathedrals.
    layers = smooth_noise(rng, (height, width), (15*scale, 95*scale))
    wander = smooth_noise(rng, (height, width), (3*scale, 26*scale))
    rings = .5 + .5*np.sin(2*math.pi*(layers*9 + wander*1.1))
    mottle = smooth_noise(rng, (height, width), (2.6*scale, 34*scale))
    fibers = smooth_noise(rng, (height, width), (.13*scale, 4*scale))
    figure = np.clip(.38*rings + .62*mottle, 0, 1)

    # Walnut's pores read as short, dark, sunken dashes along the grain.
    count = 40000
    x, y = rng.uniform(0, width, count), rng.uniform(0, height, count)
    crowding = figure[y.astype(int), x.astype(int)]
    keep = rng.uniform(0, 1, count) < 1.12-crowding
    x, y = x[keep], y[keep]
    count = len(x)
    length = np.clip(rng.lognormal(.55, .5, count), .6, 5.5)*scale
    half_width = rng.uniform(.03, .085, count)*scale
    depth = rng.uniform(.3, 1, count)**2
    tilt = rng.normal(0, .022, count)
    pores = np.zeros((height, width), dtype=np.float32)
    for step in np.linspace(-.5, .5, 81):
        px = np.rint(x + length*step).astype(int) % width
        center = y + length*step*tilt
        row = np.floor(center).astype(int)
        taper = np.sqrt(np.maximum(0, 1-(2*step)**2))
        for offset in range(-2, 4):
            distance = np.abs(row+offset-center)
            value = depth*np.clip(half_width*taper+.5-distance, 0, 1)
            np.maximum.at(pores, ((row+offset) % height, px), value)

    dark, light = np.array(WALNUT_DARK), np.array(WALNUT_LIGHT)
    color = dark + (light-dark)*figure[:, :, None]
    color *= (1 + .30*(fibers-.5))[:, :, None]
    color *= 1 - pores[:, :, None]*np.array([.52, .57, .60])
    # Red drives roughness and green drives relief.
    surface = np.zeros((height, width, 3))
    surface[:, :, 0] = .52 + .30*(fibers-.5) + .16*(.5-figure) + .42*pores
    surface[:, :, 1] = .80 + .22*(fibers-.5) - .75*pores

    images = []
    for name, pixels, space in [('Walnut | color and open pores', color, 'sRGB'),
                                ('Walnut | roughness (R) and pore relief (G)', surface, 'Non-Color')]:
        rgba = np.ones((height, width, 4), dtype=np.float32)
        rgba[:, :, :3] = np.clip(pixels, 0, 1)
        image = bpy.data.images.new(name, width, height, alpha=False)
        image.colorspace_settings.name = space
        image.pixels.foreach_set(rgba.ravel())
        image.pack()
        images.append(image)
    return images


def walnut_material():
    mat = material('Walnut | open pores and matte oiled finish', (.17, .073, .024), .6)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get('Principled BSDF')
    shader.inputs['Specular IOR Level'].default_value = .22
    coords = nodes.new('ShaderNodeTexCoord')
    color, surface = (nodes.new('ShaderNodeTexImage') for _ in range(2))
    color.image, surface.image = walnut_maps()
    for node in (color, surface):
        node.interpolation = 'Cubic'
        links.new(coords.outputs['UV'], node.inputs['Vector'])
    links.new(color.outputs['Color'], shader.inputs['Base Color'])
    channels = nodes.new('ShaderNodeSeparateColor')
    links.new(surface.outputs['Color'], channels.inputs['Color'])

    roughness = nodes.new('ShaderNodeMapRange')
    roughness.inputs['To Min'].default_value = .34
    roughness.inputs['To Max'].default_value = .92
    links.new(channels.outputs['Red'], roughness.inputs['Value'])
    links.new(roughness.outputs['Result'], shader.inputs['Roughness'])

    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .75
    bump.inputs['Distance'].default_value = .00012
    links.new(channels.outputs['Green'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], shader.inputs['Normal'])
    return mat


def map_wrist_grain(body):
    uv = body.data.uv_layers.new(name='Walnut grain | along the wrist rest')
    patch_x, patch_y = WALNUT_PATCH
    for face in body.data.polygons:
        if face.material_index != 1:
            continue
        end_face = abs(face.normal.x) > .58
        rear_face = not end_face and abs(face.normal.y) > .58
        for index in face.loop_indices:
            vertex = body.data.vertices[body.data.loops[index].vertex_index]
            x, y, z = (axis*1000 for axis in vertex.co)
            if end_face:
                # Compress the grain on the ends so the pores read as cut fibers.
                u, v = .5 + 2.6*y/patch_x, z/patch_y
            else:
                # Fold the grain over the rear edge without stretching it.
                u = .5 + x/patch_x
                v = (y + REST_DEPTH + (REST_REAR-z if rear_face else 0))/patch_y
            uv.data[index].uv = (u, v)


def felt_fiber_tile():
    """Pack a seamless mask of tangled, randomly oriented short wool fibers."""
    size = 2048
    fibers = 108000
    rng = np.random.default_rng(12873)
    centers = rng.uniform(0, size, (2, fibers))
    angle = rng.uniform(0, 2*math.pi, fibers)
    tangent = np.array([np.cos(angle), np.sin(angle)])
    normal = np.array([-tangent[1], tangent[0]])
    length = rng.triangular(8, 21, 45, fibers)
    curl = rng.uniform(-5, 5, fibers)
    tone = rng.choice([.08, .27, .47, .63, .82], fibers, p=[.10, .35, .37, .15, .03])
    strokes = np.zeros((size, size), dtype=np.float32)
    coverage = np.zeros_like(strokes)
    for step in np.linspace(-.5, .5, 36):
        x, y = centers + tangent*(length*step) + normal*(curl*np.cos(step*math.pi))
        ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
        dx, dy = x-ix, y-iy
        opacity = .35 + .65*math.cos(step*math.pi)
        for ox, wx in ((0, 1-dx), (1, dx)):
            for oy, wy in ((0, 1-dy), (1, dy)):
                pixels = ((iy+oy) % size, (ix+ox) % size)
                weight = opacity*wx*wy
                np.add.at(strokes, pixels, tone*weight)
                np.add.at(coverage, pixels, weight)
    mask = (strokes+.52)/(coverage+1.4)
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = mask[:, :, None]
    tile = bpy.data.images.new('Merino felt | tangled fibers, 38 mm repeat', size, size, alpha=False)
    tile.colorspace_settings.name = 'Non-Color'
    tile.pixels.foreach_set(rgba.ravel())
    tile.pack()
    return tile


def wool_texture(mat):
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get('Principled BSDF')
    shader.inputs['Sheen Weight'].default_value = .13
    shader.inputs['Sheen Tint'].default_value = (.116, .114, .112, 1)
    shader.inputs['Sheen Roughness'].default_value = .94
    shader.inputs['Specular IOR Level'].default_value = .045
    coords = nodes.new('ShaderNodeTexCoord')
    scale = nodes.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.inputs['Scale'].default_value = 1/.038
    links.new(coords.outputs['Object'], scale.inputs[0])
    fibers = nodes.new('ShaderNodeTexImage')
    fibers.image = felt_fiber_tile()
    fibers.projection = 'BOX'
    fibers.projection_blend = .20
    links.new(scale.outputs['Vector'], fibers.inputs['Vector'])
    flecks = nodes.new('ShaderNodeTexNoise')
    flecks.inputs['Scale'].default_value = 1450
    flecks.inputs['Detail'].default_value = 2.2
    links.new(coords.outputs['Object'], flecks.inputs['Vector'])
    mottling = nodes.new('ShaderNodeMixRGB')
    mottling.inputs[0].default_value = .34
    links.new(fibers.outputs['Color'], mottling.inputs[1])
    links.new(flecks.outputs['Fac'], mottling.inputs[2])
    ramp_node = nodes.new('ShaderNodeValToRGB')
    ramp = ramp_node.color_ramp
    ramp.elements[0].position = .25
    ramp.elements[0].color = (.0035, .0035, .0035, 1)
    ramp.elements[1].position = .66
    ramp.elements[1].color = (.035, .035, .034, 1)
    ramp.elements.new(.42).color = (.0075, .0075, .0074, 1)
    ramp.elements.new(.54).color = (.022, .022, .0215, 1)
    links.new(mottling.outputs[0], ramp_node.inputs[0])
    links.new(ramp_node.outputs[0], shader.inputs['Base Color'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .53
    bump.inputs['Distance'].default_value = .000044
    links.new(fibers.outputs['Color'], bump.inputs['Height'])
    nap = nodes.new('ShaderNodeBump')
    nap.inputs['Strength'].default_value = .22
    nap.inputs['Distance'].default_value = .000032
    links.new(bump.outputs[0], nap.inputs['Normal'])
    links.new(flecks.outputs['Fac'], nap.inputs['Height'])
    links.new(nap.outputs[0], shader.inputs['Normal'])


def felt_height(x, y, center_y, corner, cells):
    """Evaluate the pressed felt relief in millimetres."""
    coord = np.stack((x, y), axis=-1)
    height = np.full(x.shape, .018)
    for pitch, weight, grid in cells:
        p = coord/pitch
        i = np.floor(p).astype(int)
        t = p-i
        t = t*t*(3-2*t)
        a, b = i[..., 0] % grid.shape[0], i[..., 1] % grid.shape[1]
        c, d = (a+1) % grid.shape[0], (b+1) % grid.shape[1]
        u, v = t[..., 0], t[..., 1]
        height += weight*((grid[a, b]*(1-u) + grid[c, b]*u)*(1-v)
                          + (grid[a, d]*(1-u) + grid[c, d]*u)*v)
    margin_x = MAT_WIDTH/2 - np.abs(x)
    margin_y = MAT_DEPTH/2 - np.abs(y-center_y)
    corner_offset = np.stack((corner-margin_x, corner-margin_y), axis=-1)
    signed_edge = np.linalg.norm(np.maximum(corner_offset, 0), axis=-1)
    signed_edge += np.minimum(np.max(corner_offset, axis=-1), 0)
    return height*np.clip((corner-signed_edge)/1.4, 0, 1)


def wool_relief(wool, center_y, corner, cells):
    """Build the felt surface in geometry so grazing light casts short shadows."""
    cols = math.ceil(MAT_WIDTH/1.1) + 1
    rows = math.ceil(MAT_DEPTH/1.1) + 1
    x, y = np.meshgrid(np.linspace(-MAT_WIDTH/2+.065, MAT_WIDTH/2-.065, cols),
                       np.linspace(-MAT_DEPTH/2+.065, MAT_DEPTH/2-.065, rows))
    # Map the corners of the rectangular grid onto rounded arcs.
    u = np.maximum(0, (np.abs(x)-(MAT_WIDTH/2-corner))/corner)
    v = np.maximum(0, (np.abs(y)-(MAT_DEPTH/2-corner))/corner)
    x += np.sign(x)*corner*u*(np.sqrt(1-v*v/2)-1)
    y += np.sign(y)*corner*v*(np.sqrt(1-u*u/2)-1)
    y += center_y
    z = felt_height(x, y, center_y, corner, cells) + .002
    positions = np.stack((x, y, z), axis=-1).astype(np.float32)*.001

    face_count = (cols-1)*(rows-1)
    a = np.arange(cols*rows, dtype=np.int32).reshape(rows, cols)[:-1, :-1]
    loops = np.stack((a, a+1, a+cols+1, a+cols), axis=-1)
    mesh = bpy.data.meshes.new('Merino felt | compressed pile relief')
    mesh.vertices.add(cols*rows)
    mesh.vertices.foreach_set('co', positions.ravel())
    mesh.loops.add(4*face_count)
    mesh.loops.foreach_set('vertex_index', loops.ravel())
    mesh.polygons.add(face_count)
    mesh.polygons.foreach_set('loop_start', 4*np.arange(face_count, dtype=np.int32))
    mesh.polygons.foreach_set('use_smooth', np.ones(face_count, dtype=bool))
    mesh.update(calc_edges=True)
    mesh.materials.append(wool)
    surface = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(surface)
    return surface


def wool_nap(outline_mm, center_y, corner, cells):
    """Lay a short, tangled pile over the compressed felt and its cut edge."""
    rng = np.random.default_rng(12874)
    count = 530000
    roots = rng.uniform((-MAT_WIDTH/2, -MAT_DEPTH/2), (MAT_WIDTH/2, MAT_DEPTH/2), (count, 2))
    rounded_corner = np.maximum(np.abs(roots) - (MAT_WIDTH/2-corner, MAT_DEPTH/2-corner), 0)
    roots = roots[np.sum(rounded_corner**2, axis=1) < corner**2]
    roots[:, 1] += center_y
    angle = rng.uniform(0, 2*math.pi, len(roots))
    direction = np.column_stack((np.cos(angle), np.sin(angle)))

    perimeter = np.asarray(outline_mm)
    segments = np.roll(perimeter, -1, axis=0) - perimeter
    lengths = np.linalg.norm(segments, axis=1)
    edge_count = 15600
    segment = rng.choice(len(perimeter), edge_count, p=lengths/lengths.sum())
    edge = perimeter[segment] + segments[segment]*rng.random((edge_count, 1))
    tangent = segments[segment]/lengths[segment, None]
    outward = np.column_stack((tangent[:, 1], -tangent[:, 0]))
    edge -= outward*rng.uniform(.12, .43, (edge_count, 1))
    edge_direction = outward*rng.uniform(.45, .90, (edge_count, 1))
    edge_direction += tangent*rng.uniform(-.6, .6, (edge_count, 1))

    root_count = len(roots)
    direction = np.concatenate((direction, edge_direction))
    roots = np.concatenate((roots, edge))
    normal = np.column_stack((-direction[:, 1], direction[:, 0]))
    count = len(roots)
    step = np.linspace(0, 1, 4)
    length = rng.triangular(.32, .88, 1.85, count)
    length[root_count:] *= .55
    curl = rng.uniform(-.36, .36, count)
    xy = roots[:, None, :] + direction[:, None, :]*length[:, None, None]*step[None, :, None]
    xy += normal[:, None, :]*curl[:, None, None]*np.sin(math.pi*step)[None, :, None]
    height = rng.triangular(.17, .50, .98, count)
    height[root_count:] *= .58
    z = -.025 + height[:, None]*np.sin(step*math.pi*.85)
    z += rng.uniform(-.07, .13, (count, 1))*step
    z += felt_height(xy[:, :, 0], xy[:, :, 1], center_y, corner, cells)
    # Follow the cut face instead of starting the whole fringe on the top.
    z[root_count:] -= rng.uniform(0, .30, (edge_count, 1))
    radius = rng.uniform(.022, .064, (count, 1))*np.array([.72, 1, .87, .15])

    strands = bpy.data.hair_curves.new('Merino felt | short pile')
    strands.add_curves([len(step)]*count)
    points = np.dstack((xy, z))*.001
    strands.attributes['position'].data.foreach_set('vector', points.astype(np.float32).ravel())
    radii = strands.attributes.new('radius', 'FLOAT', 'POINT')
    radii.data.foreach_set('value', (radius*.001).astype(np.float32).ravel())
    fibers = bpy.data.objects.new(strands.name, strands)
    bpy.context.collection.objects.link(fibers)

    fiber = bpy.data.materials.new('Deskmat | anthracite wool pile')
    fiber.use_nodes = True
    nodes, links = fiber.node_tree.nodes, fiber.node_tree.links
    nodes.remove(nodes.get('Principled BSDF'))
    shader = nodes.new('ShaderNodeBsdfHairPrincipled')
    shader.parametrization = 'COLOR'
    shader.inputs['Roughness'].default_value = .78
    shader.inputs['Radial Roughness'].default_value = .85
    shader.inputs['IOR'].default_value = 1.36
    shader.inputs['Coat'].default_value = 0
    shader.inputs['Random Roughness'].default_value = .16
    info = nodes.new('ShaderNodeHairInfo')
    shades = nodes.new('ShaderNodeValToRGB')
    shades.color_ramp.elements[0].color = (.013, .013, .0127, 1)
    shades.color_ramp.elements[1].color = (.055, .054, .052, 1)
    shades.color_ramp.elements.new(.85).color = (.026, .0257, .0252, 1)
    links.new(info.outputs['Random'], shades.inputs[0])
    links.new(shades.outputs['Color'], shader.inputs['Color'])
    # The entangled pile scatters light broadly. Keep the hair lobe for the
    # grazing highlight without giving every filament a glossy rim.
    scatter = nodes.new('ShaderNodeBsdfDiffuse')
    scatter.inputs['Roughness'].default_value = .75
    links.new(shades.outputs['Color'], scatter.inputs['Color'])
    surface = nodes.new('ShaderNodeMixShader')
    surface.inputs[0].default_value = .68
    links.new(shader.outputs[0], surface.inputs[1])
    links.new(scatter.outputs[0], surface.inputs[2])
    links.new(surface.outputs[0], nodes.get('Material Output').inputs['Surface'])
    strands.materials.append(fiber)
    return fibers


bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'MILLIMETERS'
keycap_name = KEYCAP_NAMES[keycap_kit]
scene['Study status'] = f'ISO WK with Cherry-profile CAD and {keycap_name}. Exterior case and finish approximated.'
scene['Cherry profile geometry'] = 'Santiago Castelo, endeavoursc/cherry-mx-keycaps (MIT), FBX at ac20c0f.'
bpy.data.texts.new('Cherry CAD license').write((ROOT / 'assets' / 'Cherry-MIT.txt').read_text())
scene['Foot assumptions (mm)'] = 'Keyboard 1.75 mm free height, 1.15 mm into wool. Rest pads 0.9 mm free height, 0.4 mm into wool. Rounded foot seats and placement inferred from underside photos.'
scene['Keyboard reference'] = 'https://resources.keycult.com/specs_no_2_tkl.html'
scene['Wrist rest reference'] = 'https://novelkeys.com/products/keycult-wrist-rests-r2'
scene['Walnut texture source'] = 'Generated pore and grain maps, matched to the NovelKeys wrist rest images'
scene['Wrist rest bar nominal depth (mm)'] = BAR_DEPTH
scene['Wrist rest bar note'] = 'Approximate top seam traced from the published drawing. Internal joint omitted.'
scene['Gap (mm)'] = GAP
scene['Keyboard opening and layout'] = 'ISO WK, shown with Swedish legends.'
scene['Materials'] = 'Appearance matched visually to vendor images. Custom procedural walnut and licensed Cherry-profile CAD. Physical samples not measured.'
scene['Foundation reference'] = 'https://www.swagkey.kr/1733221419/?idx=1575'

case_mat = black_anodized_aluminum('Case | satin black anodized aluminum', .009)
plate = material('Interior | dark placeholder', (0.025, 0.028, 0.032), 0.56)
rubber = material('Feet | silicone placeholder', (0.018, 0.018, 0.019), 0.83)
def srgb_channel(channel):
    channel /= 255
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def cap_color(name, rgb, roughness=0.46, specular=0.22):
    mat = material(keycap_name + ' | ' + name, tuple(map(srgb_channel, rgb)), roughness)
    mat.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value = specular
    return mat


# Manufacturer RGB swatches for the standard ABS resins. BV is documented
# as a stock code, with no numerical swatch in the GMK RGB table.
GMK_RGB = {
    'CP': (255, 254, 253), 'BJ': (159, 158, 151), '3A': (191, 227, 186),
    'P3': (185, 37, 0), 'V2': (244, 117, 23), 'TU1': (9, 116, 147),
    '3C': (230, 187, 197), '2B': (150, 153, 155), 'N9': (49, 51, 55),
    'RO2': (255, 40, 17), 'N6': (252, 200, 22), 'TU2': (37, 205, 197),
    'N5': (39, 139, 245),
}


# Display swatches supply the base colors under studio lighting. Keep the
# reference RGB and the scene input separate for resins with both values.
GMK_DISPLAY_RGB = {
    'CP': (225, 219, 209), 'BJ': (145, 134, 122), 'BV': (53, 51, 45),
    '3A': (127, 165, 128), 'P3': (188, 37, 30), 'V2': (238, 105, 0),
    'TU1': (0, 98, 122), '3C': (200, 126, 116), '2B': (114, 116, 116),
    'N9': (57, 59, 59), 'RO2': (221, 17, 38), 'N6': (229, 161, 0),
    'TU2': (0, 164, 169), 'N5': (0, 132, 194),
}


def gmk_abs(code, name):
    rgb = GMK_DISPLAY_RGB[code]
    mat = cap_color(f'{code} {name}', rgb)
    mat['GMK resin code'] = code
    mat['Display RGB'] = rgb
    if code in GMK_RGB:
        mat['GMK standard RGB'] = GMK_RGB[code]
    return mat


cap_a = gmk_abs('CP', 'ivory')
cap_b = gmk_abs('BJ', 'beige-gray')
cap_black = gmk_abs('BV', 'dark gray')
cap_green = gmk_abs('3A', 'light green')
cap_red = gmk_abs('P3', 'red')
cap_orange = gmk_abs('V2', 'orange')
cap_teal = gmk_abs('TU1', 'deep teal')
cap_pink = gmk_abs('3C', 'pink')
if keycap_kit == 'noire':
    noire_legend_refs = json.loads((ROOT / 'assets' / 'noire-r2-legends.json').read_text())
    noire_black = cap_color('CR-style black ABS', (23, 23, 24), .50, .14)
    noire_cream = cap_color('muted warm legends', (211, 202, 184), .50, .14)
    if options.noire_ivory_accents:
        noire_ivory = cap_color('Noire | warm ivory accent ABS', (229, 222, 204), .50, .14)
else:
    kit_legend_refs = json.loads((ROOT / 'assets' / f'{keycap_kit}-legends.json').read_text())
    if keycap_kit == 'dualshot2':
        dual_gray = gmk_abs('2B', 'console gray')
        dual_ink = gmk_abs('N9', 'dark gray')
        dual_accents = {
            'red': gmk_abs('RO2', 'red'), 'yellow': gmk_abs('N6', 'yellow'),
            'teal': gmk_abs('TU2', 'teal'), 'blue': gmk_abs('N5', 'blue'),
        }


# Representative card swatches group keys that share the same plastic even
# when the renderer shades individual rows differently.
KIT_SWATCHES = {
    'botanical': ((216,220,224), (66,87,78), (164,185,176)),
    'striker': ((43,78,133), (59,64,90), (229,235,243)),
    'oblivion': ((104,109,112), (79,79,79), (189,185,176), (190,81,73),
                 (55,127,148), (194,151,82), (154,174,113), (158,154,175)),
    '80082': ((114,125,141), (37,41,52), (211,81,110)),
    'metropolis': ((42,51,58), (70,211,182), (239,178,81), (187,74,55),
                   (75,52,24), (160,80,74)),
    'wob': ((34,34,35), (231,230,224)),
    'bow': ((222,219,214), (23,22,21)),
}


def traced_kit_material(rgb):
    swatch = min(KIT_SWATCHES[keycap_kit],
                 key=lambda color: sum((a-b)**2 for a,b in zip(rgb, color)))
    name = f'{keycap_name} | #{bytes(swatch).hex()}'
    return bpy.data.materials.get(name) or cap_color(name, swatch, .50, .14)


def traced_key_id(label, units, x):
    if label == 'Shift':
        return 'Shift left' if units == 1.25 else 'Shift right'
    if label in ('Super', 'Control') and x > 0:
        return label + ' right'
    return label or 'Space'


def cap_style(label, foundation_mat, units=1, x=0):
    if keycap_kit in REFERENCE_KITS:
        face = kit_legend_refs[traced_key_id(label, units, x)]
        return traced_kit_material(face['cap_rgb']), traced_kit_material(face['ink_rgb'])
    if keycap_kit == 'noire':
        if options.noire_ivory_accents and label in ('Esc', '←', '↓', '→', '↑'):
            return noire_ivory, noire_black
        return noire_black, noire_cream
    if keycap_kit == 'dualshot2':
        arrows = {'←': 'yellow', '↑': 'red', '↓': 'teal', '→': 'blue'}
        marks = {'Esc': 'red', 'Backspace': 'red', 'Tab': 'yellow', 'Caps Lock': 'teal',
                 'ISO Enter': 'teal', 'Shift': 'blue'}
        if label in arrows:
            return dual_accents[arrows[label]], dual_ink
        return dual_gray, dual_accents[marks[label]] if label in marks else dual_ink
    return foundation_mat, cap_b if foundation_mat == cap_a else cap_a


wood = walnut_material()
black_bar = black_anodized_aluminum('Bar | satin black anodized aluminum', .008)
cork = material('Deskmat | thin natural cork backing', (.22, .128, .06), .93)
cork_shader = cork.node_tree.nodes.get('Principled BSDF')
cork_shader.inputs['Specular IOR Level'].default_value = .06

case = keyboard_case(case_mat)
insert_mat = material('Baseplate | mirror-polished stainless steel', (.61, .615, .622), .065, 1.0)
varied_roughness(insert_mat, 14000, .055, .075)
insert = case.copy()
insert.data = case.data.copy()
insert.name = 'No. 2 TKL | stainless steel baseplate'
insert.data.materials[0] = insert_mat
bpy.context.collection.objects.link(insert)
case['Front height without feet (mm)'] = CASE_FRONT
case['Rear height without feet (mm)'] = CASE_REAR
case['Additional feet (mm)'] = FEET
case['Typing angle (degrees)'] = TYPING_ANGLE
case['Upper rear side wall above taper (mm, inferred)'] = SIDE_REAR_UPPER_WALL
case['Front roundover rise (mm, inferred)'] = FRONT_BEVEL_RISE
field_left = -174
nav_left = field_left + 15.25 * UNIT
main_right = field_left + 15 * UNIT
nav_right = nav_left + 3 * UNIT
nav_front = 7 + 3 * UNIT
function_row_front = 111.5
function_groups = [(0, 1), (2, 6), (6.5, 10.5), (11, 15)]
function_openings = [
    (field_left + start * UNIT, field_left + end * UNIT, function_row_front, function_row_front + UNIT)
    for start, end in function_groups
]
openings = [
    (field_left, main_right, 7, 7 + 5 * UNIT),
    *function_openings,
    (nav_left, nav_right, function_row_front, function_row_front + UNIT),
    (nav_left, nav_right, nav_front, nav_front + 2 * UNIT),
    (nav_left, nav_right, 7, 7 + UNIT),
    (nav_left + UNIT, nav_left + 2 * UNIT, 7 + UNIT, 7 + 2 * UNIT),
]
assert all(a[1] < b[0] for a, b in zip(function_openings, function_openings[1:]))
assert function_openings[-1][1] < nav_left
for x0, x1, y0, y1 in openings:
    subtract(case, level_box('Temporary cutter', x0, x1, y0, y1, 10, 52))
rear_join_z = FEET + REAR_JOIN_HEIGHT
rear_x = 88.0
plate_half_width = 173.4
plate_front = 3.25
floor_shape = outline(-plate_half_width, plate_half_width, plate_front, 145.0, 1.32)
floor_pocket = flat_prism('Baseplate underside pocket tool', floor_shape, FEET-3.0, FEET+7.0)

for x0 in (-172.2, 151.4):
    x1 = x0+20.8
    for y0 in (2.65, 117.15):
        y1 = y0+4.0
        seat = outline(x0-.23, x1+.23, y0-.23, y1+.23, .95)
        # Keep aluminum behind the feet. The front slots open onto the rim.
        slot_front = plate_front-1.0 if y0 < plate_front else y0-.35
        plate_slot = outline(x0-.35, x1+.35, slot_front, y1+.35, 1.07)
        subtract(floor_pocket, flat_prism('Stainless foot clearance tool', plate_slot, -1, FEET+7.1))
        subtract(case, flat_prism('Silicone foot seat tool', seat, -1, FEET+.825))
        foot = flat_prism('Silicone foot', outline(x0, x1, y0, y1, .72), 0, FEET+.80, rubber)
        bevel(foot, .24)

# Divide a single outer envelope so the metal and the case meet on the same
# sloping rear face and the same underside plane.
rear_mask = rear_reveal('Rear stainless boundary', plate_half_width, FEET-2.0,
                        rear_join_z, 3.8, 133.6, 146.0)
union(floor_pocket, rear_mask)
partition = insert.modifiers.new('Stainless portion of the case envelope', 'BOOLEAN')
partition.operation = 'INTERSECT'
partition.object = floor_pocket
bpy.context.view_layer.objects.active = insert
bpy.ops.object.modifier_apply(modifier=partition.name)
subtract(case, floor_pocket)
engrave_key(insert, FEET)

for component in (case, insert):
    bore = xz_prism('USB-C counterbore tool', rear_x-6.25, rear_x+6.25,
                    rear_join_z-4.1, rear_join_z+4.1, 3.95, 137.2, 146)
    subtract(component, bore)
bevel(insert, .11, 4)
connector_metal = material('USB-C | dark nickel shell', (.085, .096, .112), .34, .82)
port_shadow = material('USB-C | recessed cavity', (.004, .0045, .006), .82)
housing = xz_prism('USB-C | back of machined recess', rear_x-6.1, rear_x+6.1,
                   rear_join_z-3.95, rear_join_z+3.95, 3.8, 137.16, 137.43, port_shadow)
connector = xz_prism('USB-C | connector shell', rear_x-4.42, rear_x+4.42,
                     rear_join_z-1.65, rear_join_z+1.65, 1.55, 137.32, 139.0, connector_metal)
subtract(connector, xz_prism('USB-C | socket opening tool', rear_x-4.03, rear_x+4.03,
                             rear_join_z-1.32, rear_join_z+1.32, 1.22, 137.46, 140.6))
bevel(connector, .1, 3)
level_box('USB-C | internal tongue', rear_x-3.07, rear_x+3.07, 137.38, 138.69,
          rear_join_z-.26, rear_join_z+.25, port_shadow)
for face in case.data.polygons:
    # Blend the outer front and side roundovers. Keep the deck, rear face and
    # switch openings flat.
    outer_side = abs(face.center.x) > .172 and face.center.x * face.normal.x > .085
    front_wall = face.center.y < .004 and face.normal.y < -.45
    if (outer_side or front_wall) and abs(face.normal.z) < .96:
        face.use_smooth = True
side_shoulder = case.data.attributes.new('bevel_weight_edge', 'FLOAT', 'EDGE')
for edge in case.data.edges:
    points = [case.data.vertices[index].co for index in edge.vertices]
    if abs(points[0].y - points[1].y) < .001:
        continue
    on_shoulder = []
    for point in points:
        x, y, z = (axis * 1000 for axis in point)
        shoulder_z = FEET + side_shoulder_height(y)
        on_shoulder.append(abs(x) > 177.4 and abs(z-shoulder_z) < .45)
    if all(on_shoulder):
        side_shoulder.data[edge.index].value = 1.0
shoulder_roundover = case.modifiers.new('Side facet shoulder roundover', 'BEVEL')
shoulder_roundover.width = .00055
shoulder_roundover.segments = 4
shoulder_roundover.limit_method = 'WEIGHT'
shoulder_roundover.loop_slide = False
bevel(case, .16, 4)
case_top = lambda y: FEET + CASE_FRONT + (CASE_REAR - CASE_FRONT) * y / KEYBOARD_DEPTH
for i, (x0, x1, y0, y1) in enumerate(openings, 1):
    floor = wedge(f'Switch bed {i}', x0 + .05, x1 - .05, y0 + .05, y1 - .05,
                  8, case_top(y0) - 3.5, case_top(y1) - 3.5, plate)
typing_slope = math.tan(math.radians(TYPING_ANGLE))
source_path = ROOT / 'assets' / 'cherry-keycaps.fbx'
existing_objects = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=str(source_path))
imported_objects = set(bpy.data.objects) - existing_objects
source_objects = {obj.name: obj for obj in imported_objects if obj.type == 'MESH'}
mesh_templates = {}
colored_templates = {}


def cap_template(name):
    if name not in mesh_templates:
        source = source_objects[name]
        mesh = source.data.copy()
        mesh.materials.clear()
        points = [source.matrix_world @ vertex.co for vertex in mesh.vertices]
        minimum = [min(v[i] for v in points) for i in range(3)]
        maximum = [max(v[i] for v in points) for i in range(3)]
        center_x = (minimum[0] + maximum[0]) / 2
        center_y = (minimum[2] + maximum[2]) / 2
        for vertex, point in zip(mesh.vertices, points):
            vertex.co = (point.x - center_x, point.z - center_y, maximum[1] - point.y)
        mesh.validate()
        mesh.update()
        for polygon in mesh.polygons:
            polygon.use_smooth = True
        tree = BVHTree.FromPolygons(
            [vertex.co.copy() for vertex in mesh.vertices],
            [tuple(poly.vertices) for poly in mesh.polygons],
        )
        mesh_templates[name] = mesh, tree
    return mesh_templates[name]


def cap_object(label, template, x, y, mat):
    mesh, tree = cap_template(template)
    template_material = (template, mat.name)
    if template_material not in colored_templates:
        colored = mesh.copy()
        colored.name = template + ' | ' + mat.name
        colored.materials.append(mat)
        colored_templates[template_material] = colored
    obj = bpy.data.objects.new('Key | ' + (label or 'Space'), colored_templates[template_material])
    bpy.context.collection.objects.link(obj)
    obj.rotation_euler.x = math.radians(TYPING_ANGLE)
    center_y = y
    obj.location = metres((x, center_y, case_top(center_y) - 0.67))
    obj['Cherry CAD mesh'] = template
    return obj, tree


def place_legend(cap, surface, label, mesh):
    obj = bpy.data.objects.new('Legend | ' + label, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = cap
    obj.matrix_parent_inverse = Matrix.Identity(4)
    for vertex in mesh.vertices:
        ray_x, ray_y = vertex.co.xy
        hit, _, _, _ = surface.ray_cast(Vector((ray_x, ray_y, .035)), Vector((0, 0, -1)))
        if hit is None:
            raise ValueError(f'Legend {label!r} outside cap at {ray_x*1000:.2f}, {ray_y*1000:.2f}')
        vertex.co = (ray_x, ray_y, hit.z + .000055)
    mesh.update()


def place_traced_legend(cap, surface, name, polygons, ink):
    vertices = []
    triangles = []
    for polygon in polygons:
        points = []
        loops = []
        for index, ring in enumerate(polygon):
            loops.append(tuple(range(len(points), len(points)+len(ring))))
            # Potrace writes holes clockwise. Blender needs counterclockwise
            # constraints to report membership in both the outline and its hole.
            points.extend(Vector(point) for point in (ring if index == 0 else reversed(ring)))
        # Add interior vertices so long strokes follow the cylindrical dish.
        xs, ys = zip(*(tuple(point) for point in points))
        for col in range(math.ceil(min(xs)), math.ceil(max(xs))):
            for row in range(math.ceil(min(ys)), math.ceil(max(ys))):
                points.append(Vector((col, row)))
        coords, _, faces, _, _, input_faces = delaunay_2d_cdt(points, [], loops, 1, .001)
        offset = len(vertices)
        vertices.extend(metres((point.x, point.y, 0)) for point in coords)
        # A hole lies within two input rings. Keep even-depth islands too.
        triangles.extend(tuple(offset + index for index in face) for face, hits in zip(faces, input_faces)
                         if len(hits) % 2)
    if not triangles:
        raise ValueError(f'No traced ink for {name}')
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], triangles)
    mesh.materials.append(ink)
    place_legend(cap, surface, name, mesh)


def noire_legend(cap, surface, label, x, units, ink):
    if not label:
        return
    if label == 'Esc':
        reference = 'Esc disintegration' if deskmat_style == 'disintegration' else 'Esc diffraction'
    elif label == 'Shift':
        reference = 'Shift left' if units == 1.25 else 'Shift right'
    elif x < 0 and label in ('Control', 'Super', 'Alt'):
        reference = label + ' novelty'
    else:
        reference = 'System' if label == 'Super' else label
    cap['Noire legend reference'] = reference
    place_traced_legend(cap, surface, f'Noire R2 {reference}',
                        noire_legend_refs[reference]['polygons'], ink)


def kit_legend(cap, surface, label, units, mat, ink, x=0):
    if keycap_kit in REFERENCE_KITS:
        reference = traced_key_id(label, units, x)
        outline = kit_legend_refs[reference]
        cap['Legend reference'] = reference
        cap['Legend kit card'] = outline['source']
        if outline['polygons']:
            place_traced_legend(cap, surface, f'{keycap_name} {reference}', outline['polygons'], ink)
        return
    if not label:
        return
    reference = label
    if label == 'Shift':
        reference = 'Shift left' if units == 1.25 else 'Shift right'
    elif label == 'Super' and mat == cap_orange:
        reference = 'Super accent'
    outline = kit_legend_refs[reference]
    cap['Legend reference'] = reference
    cap['Legend kit card'] = outline['source']
    place_traced_legend(cap, surface, f'{keycap_name} {reference}', outline['polygons'], ink)


def key(label, x, y, units, row, mat):
    mat, ink = cap_style(label, mat, units, x)
    profile = (1, 1, 2, 3, 4, 4)[row]
    if units == 6.25:
        template = 'Convex_6.25u'
    elif label in ('F', 'J') and profile == 3:
        template = 'R3_1u_Barred'
    else:
        template = f'R{profile}_{units:g}u'
    obj, surface = cap_object(label, template, x, y, mat)
    if keycap_kit == 'noire':
        noire_legend(obj, surface, label, x, units, ink)
    else:
        kit_legend(obj, surface, label, units, mat, ink, x)

def iso_enter():
    width = 1.5 * UNIT
    y = 7 + 3 * UNIT
    mat, ink = cap_style('ISO Enter', cap_b)
    obj, surface = cap_object('ISO Enter', 'R2-R3_ISO_Enter', main_right - width / 2, y, mat)
    if keycap_kit == 'noire':
        noire_legend(obj, surface, 'ISO Enter', 0, 1.5, ink)
    else:
        kit_legend(obj, surface, 'ISO Enter', 1.5, mat, ink)


bottom = [
    ('Control', 1.25, cap_red), ('Super', 1.25, cap_orange), ('Alt', 1.25, cap_teal),
    ('', 6.25, cap_a), ('Alt Gr', 1.25, cap_b), ('Super', 1.25, cap_b),
    ('Menu', 1.25, cap_pink), ('Control', 1.25, cap_red),
]
if keycap_kit == 'dualshot2':
    bottom[1] = ('Start', 1.25, cap_b)
    bottom[5] = ('Select', 1.25, cap_b)
    bottom[6] = ('Fn', 1.25, cap_b)
rows = [
    bottom,
    [('Shift', 1.25, cap_green)] + [(letter, 1, cap_a) for letter in '<ZXCVBNM,.-'] + [('Shift', 2.75, cap_green)],
    [('Caps Lock', 1.75, cap_b)] + [(letter, 1, cap_a) for letter in "ASDFGHJKLÖÄ'"],
    [('Tab', 1.5, cap_b)] + [(letter, 1, cap_a) for letter in 'QWERTYUIOPÅ¨'],
    [(letter, 1, cap_a) for letter in '§1234567890+´'] + [('Backspace', 2, cap_b)],
]
for row, keys in enumerate(rows):
    x = field_left
    for label, width, cap_material in keys:
        key(label, x + width * UNIT / 2, 7 + (row + .5) * UNIT,
            width, [5, 4, 3, 2, 1][row], cap_material)
        x += width * UNIT
    missing_units = {2: 1.25, 3: 1.5}.get(row, 0)
    assert math.isclose(x + missing_units * UNIT, main_right)
iso_enter()

function_keys = [(0, 'Esc')] + [
    (start + column, f'F{group * 4 + column + 1}')
    for group, (start, _) in enumerate(function_groups[1:])
    for column in range(4)
]
for offset, label in function_keys:
    caps = cap_black if label == 'Esc' else cap_a if offset < 6 or offset > 10 else cap_b
    key(label, field_left + (offset + .5) * UNIT, 111.5 + UNIT / 2, 1, 0, caps)
navigation_rows = [
    (7 + .5 * UNIT, 5, ['←', '↓', '→']),
    (7 + 1.5 * UNIT, 4, ['', '↑', '']),
    (nav_front + .5 * UNIT, 2, ['Delete', 'End', 'PgDn']),
    (nav_front + 1.5 * UNIT, 1, ['Insert', 'Home', 'PgUp']),
    (111.5 + .5 * UNIT, 0, ['PrtSc', 'Scroll', 'Pause']),
]
for y, profile, labels in navigation_rows:
    for column, label in enumerate(labels):
        if label:
            key(label, nav_left + (column + .5) * UNIT, y, 1, profile, cap_b)

def key_center_y(label):
    return bpy.data.objects['Key | ' + label].location.y * 1000

assert math.isclose(key_center_y('Delete') - key_center_y('↑'), 2 * UNIT, abs_tol=.001)
assert math.isclose(key_center_y('Delete'), key_center_y('Q'), abs_tol=.001)
assert math.isclose(key_center_y('Insert'), key_center_y('1'), abs_tol=.001)
key_count = sum(obj.name.startswith('Key | ') for obj in bpy.context.collection.objects)
assert key_count == 88, key_count

for obj in imported_objects:
    bpy.data.objects.remove(obj, do_unlink=True)

keyboard_objects = tuple(obj for obj in bpy.context.collection.objects if obj.parent is None)
keyboard_contact = bpy.data.objects.new('Keyboard | wool compression', None)
bpy.context.collection.objects.link(keyboard_contact)
keyboard_contact.empty_display_size = 0.007
for obj in keyboard_objects:
    obj.parent = keyboard_contact
keyboard_contact.location.z = -KEYBOARD_SINK / 1000

rest_y0 = -GAP - REST_DEPTH
rest_y1 = -GAP
seam = rest_y0 + BAR_DEPTH
body = wrist_shell(black_bar, wood, rest_y0, rest_y1, seam)
mark = key_engraving_tool()
mark_x = REST_WIDTH/2-12.0
mark_y = rest_y0+12.7
rest_slope = math.tan(math.radians(REST_ANGLE))
for vertex in mark.data.vertices:
    x, y, z = (axis*1000 for axis in vertex.co)
    y = mark_y-.413*y
    surface_z = REST_REAR-(rest_y1-REST_TOP_REAR_INSET-y)*rest_slope
    vertex.co = metres((mark_x-.35*x, y, surface_z+.4*z))
mark.data.update()
subtract(body, mark)
map_wrist_grain(body)
rest_parts = [body]
for x0, y0 in [(-161, rest_y0 + 8), (140, rest_y0 + 8), (-161, rest_y1 - 15), (140, rest_y1 - 15)]:
    pad = level_box('Wrist rest | anti-slip pad (assumed)', x0, x0 + 21, y0, y0 + 7, -REST_FEET, .06, rubber)
    bevel(pad, .32)
    rest_parts.append(pad)
rest_contact = bpy.data.objects.new('Wrist rest | wool compression', None)
bpy.context.collection.objects.link(rest_contact)
rest_contact.empty_display_size = 0.007
for obj in rest_parts:
    obj.parent = rest_contact
rest_contact.location.z = (REST_FEET - REST_SINK) / 1000
body['Full support width (mm)'] = REST_WIDTH
body['Full support depth (mm)'] = REST_DEPTH
body['Rear height (mm)'] = REST_REAR
body['Tilt (degrees)'] = REST_ANGLE

mat_center_y = (KEYBOARD_DEPTH+rest_y0)/2
if deskmat_style == 'wool':
    wool = material('Deskmat | dense anthracite merino felt', (.015, .015, .0145), .98)
    wool_texture(wool)
    corner_radius = 9
    mat_shape = outline(-MAT_WIDTH/2, MAT_WIDTH/2, mat_center_y-MAT_DEPTH/2,
                        mat_center_y+MAT_DEPTH/2, corner_radius)
    felt_depth = MAT_THICKNESS-MAT_CORK
    deskmat = shell('Anthracite merino felt with cork backing | Medium Plus',
                    [[(x, y, z) for x, y in mat_shape] for z in (-MAT_THICKNESS, -felt_depth, 0)],
                    [wool, cork])
    for face in deskmat.data.polygons[:len(mat_shape)+1]:
        face.material_index = 1
    bevel(deskmat, .13)
    rng = np.random.default_rng(12875)
    relief_cells = [(3.2, .16, rng.random((327, 137))**1.8),
                    (1.8, .12, rng.random((563, 239))**1.8)]
    wool_relief(wool, mat_center_y, corner_radius, relief_cells).parent = deskmat
    wool_nap(mat_shape, mat_center_y, corner_radius, relief_cells).parent = deskmat
    scene['Deskmat reference'] = 'Oakywood Felt&Cork Desk Mat in Anthracite, used for the compressed merino and cork finish. https://oakywood.shop/products/felt-cork-desk-mat'
    mat_dimensions = (MAT_WIDTH, MAT_DEPTH, MAT_THICKNESS)
else:
    mat_center_y = rest_y0 + NOIRE_MAT_DEPTH/2 - NOIRE_MAT_FRONT_CLEARANCE
    deskmat, mat_dimensions = stitched_deskmat(deskmat_style, mat_center_y)
    scene['Deskmat reference'] = 'apiarykeyboards Noire deskmat, cloth print over rubber with stitched edges. Oblotzky product artwork and NovelKeys product photography.'
    scene['Noire build clearance from front of mat (mm)'] = NOIRE_MAT_FRONT_CLEARANCE
scene['Edge geometry'] = 'The rounded front shoulder is about 12 mm above the underside. The side band is about 9 mm deep at the front and 11 mm at the rear, with a 0.55 mm roundover into the lower facet. The sides of the lower perimeter are entirely aluminum.'
scene['Raw profile reference'] = 'https://keycult.com/products/no-2-tkl-raw-edition'
scene['Rear reference'] = 'https://keycult.com/pages/no-2-build-log and Keycult No. 2/TKL Rev. 2 Matte Black & Blue Waves product photos.'
scene['Rear revisions'] = 'The rear wall leans forward by about 2.35 mm at the deck. Aluminum and stainless steel share this plane, and the USB-C counterbore crosses their join. The draft is estimated from photographs.'
scene['Underside'] = 'A flat support plane blends over 4 mm into the rear facet, rising 3 mm in total over the final 21 mm to the heel. The inset baseplate profile is estimated from Keycult references.'
scene['Stainless steel finish reference'] = 'https://novelkeys.com/products/keycult-no-2-tkl'
scene['Underside contour reference'] = 'https://keycult.com/products/no-2-rev-2-waves'
scene['Lighting'] = 'Directional broad key, low fill and edge light over a seamless graphite floor.'
studio_floor(-mat_dimensions[2]-.1, mat_center_y)

scene.world.use_nodes = True
w_nodes, w_links = scene.world.node_tree.nodes, scene.world.node_tree.links
background = w_nodes.get('Background')
background.inputs['Color'].default_value = (.61, .61, .61, 1)
background.inputs['Strength'].default_value = .12
camera_black = w_nodes.new('ShaderNodeBackground')
camera_black.inputs['Strength'].default_value = 0
light_path = w_nodes.new('ShaderNodeLightPath')
world_mix = w_nodes.new('ShaderNodeMixShader')
w_links.new(light_path.outputs['Is Camera Ray'], world_mix.inputs[0])
w_links.new(background.outputs['Background'], world_mix.inputs[1])
w_links.new(camera_black.outputs['Background'], world_mix.inputs[2])
w_links.new(world_mix.outputs['Shader'], w_nodes.get('World Output').inputs['Surface'])


def point_at(obj, target, up='Y'):
    obj.rotation_euler = (Vector(metres(target)) - obj.location).to_track_quat('-Z', up).to_euler()


def softbox(name, xyz, target, watts, width, depth):
    light = bpy.data.lights.new(name, 'AREA')
    light.energy = watts
    light.shape = 'RECTANGLE'
    light.size, light.size_y = width, depth
    obj = bpy.data.objects.new(name, light)
    bpy.context.collection.objects.link(obj)
    obj.location = metres(xyz)
    point_at(obj, target)
    return obj


def underside_reflector():
    # A graduated card spans the reflections of both the base and its bend.
    # Only glossy rays see it, so it leaves the camera and desk lighting free.
    bpy.ops.mesh.primitive_plane_add(size=1, location=metres((-270, 410, 113)),
                                     rotation=(math.pi / 2, 0, 0))
    card = bpy.context.object
    card.name = 'Underside only | graduated reflection card'
    card.scale = (.76, .35, 1)
    card.visible_camera = False
    card.visible_diffuse = False
    card.visible_shadow = False
    card.hide_render = True
    card.hide_viewport = True

    mat = bpy.data.materials.new('Studio | graduated steel reflection')
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.remove(nodes.get('Principled BSDF'))
    uv = nodes.new('ShaderNodeTexCoord')
    axis = nodes.new('ShaderNodeVectorMath')
    axis.operation = 'DOT_PRODUCT'
    axis.inputs[1].default_value = (.78, .22, 0)
    fade = nodes.new('ShaderNodeMapRange')
    fade.interpolation_type = 'SMOOTHERSTEP'
    fade.inputs['From Min'].default_value = .30
    fade.inputs['From Max'].default_value = .64
    fade.inputs['To Min'].default_value = .72
    fade.inputs['To Max'].default_value = 5.8
    emission = nodes.new('ShaderNodeEmission')
    links.new(uv.outputs['UV'], axis.inputs[0])
    links.new(axis.outputs['Value'], fade.inputs['Value'])
    links.new(fade.outputs['Result'], emission.inputs['Strength'])
    links.new(emission.outputs['Emission'], nodes.get('Material Output').inputs['Surface'])
    card.data.materials.append(mat)
    return card


softbox('Key | soft directional light', (-270, -140, 320), (0, 20, 0), 21, .33, .24)
softbox('Fill | low neutral bounce', (300, 30, 275), (0, 25, 18), 4, .44, .40)
softbox('Rim | soft edge light', (60, 310, 235), (0, 50, 25), 7, .37, .13)
softbox('Low grazing light for wool and edge breaks', (385, -100, 145), (0, 0, 12), 1.4, .22, .10)
if deskmat_style == 'wool':
    felt_light = softbox('Felt only | low sidelight', (270, -320, 55), (-100, -50, 0), 4, .32, .045)
    felt_receivers = bpy.data.collections.new('Felt sidelight receivers')
    for obj in [deskmat, *deskmat.children]:
        felt_receivers.objects.link(obj)
    felt_light.light_linking.receiver_collection = felt_receivers
profile_light = softbox('Rear corner only | broad fill', (520, -22, 85), (0, 36, 20), 11, .38, .20)
profile_light.hide_render = True
profile_light.hide_viewport = True
side_light = softbox('Side profile only | broad fill', (-420, 40, 100), (0, 36, 17), 6.5, .37, .16)
side_light.hide_render = True
side_light.hide_viewport = True
rear_light = softbox('Rear detail only | broad fill', (35, 430, 160), (10, 130, 19), 11, .33, .19)
rear_light.hide_render = True
rear_light.hide_viewport = True
front_light = softbox('Wrist chamfer only | grazing strip', (165, -210, 135), (145, -58, 13), 4, .26, .065)
front_light.hide_render = True
front_light.hide_viewport = True
under_plate = underside_reflector()


def camera(name, xyz, target, scale, rotation=None, lens=None):
    cam = bpy.data.cameras.new(name)
    cam.type = 'PERSP' if lens else 'ORTHO'
    if lens:
        cam.lens = lens
    cam.ortho_scale = scale / 1000
    cam.clip_start = .001
    cam.clip_end = 10
    obj = bpy.data.objects.new(name, cam)
    bpy.context.collection.objects.link(obj)
    obj.location = metres(xyz)
    if rotation is None:
        point_at(obj, target)
    else:
        obj.rotation_euler = rotation
    return obj


top = camera('01 | Orthographic top', (0, 36, 600), (0, 36, 0), 414, (0, 0, 0))
side = camera('02 | Low left side and mat contact', (-480, 39, 66), (0, 38, 10), 255, lens=44)
hero = camera('03 | Right three-quarter', (352, -450, 365), (0, 29, 8), 431, lens=54)
left = camera('04 | Left three-quarter, lower', (-400, -475, 215), (0, 25, 16), 430, lens=52)
detail = camera('05 | Foundation and walnut detail', (-135, -215, 200), (-66, 29, 6), 242)
rear = camera('06 | Rear stainless baseplate and USB-C', (308, 490, 166), (1, 86, 21), 440, lens=43)
front_edge = camera('07 | Wrist engraving, chamfer and stepped joint', (245, -250, 140), (123, -37, 12), 200, lens=72)
case_profile = camera('08 | Low front and side chassis profile', (300, -470, 105), (0, 55, 18), 440, lens=46)
corner = camera('09 | Low rear corner reference', (295, 251, 78), (69, 108, 20), 440, lens=38)
underside = camera('10 | Stainless underside on edge', (210, 600, 156),
                   (0, 48, 73), 465, lens=49)
full_mat = camera('11 | Full desk mat and keyboard', (0, mat_center_y, 950),
                  (0, mat_center_y, 0), 1045, (0, 0, 0))
front_face = camera('12 | Direct front profile', (0, -530, 145), (0, 38, 19), 410)
profile_rim = softbox('Chassis profile only | grazing strip', (335, -305, 53), (40, 48, 10), 4, .45, .09)
profile_rim.hide_render = True
profile_rim.hide_viewport = True
scene.render.engine = 'CYCLES'
scene.cycles.samples = 36
scene.cycles.use_denoising = True
scene.render.image_settings.file_format = 'PNG'
scene.render.resolution_percentage = 100
scene.render.resolution_x = 1400
scene.render.resolution_y = 950
scene.view_settings.view_transform = 'AgX'
scene.view_settings.exposure = -2.85

bpy.context.view_layer.update()
for obj, expected in [(case, (355, 143, 40.56)), (body, (356, 68.5, 20)),
                      (deskmat, mat_dimensions)]:
    axes = list(zip(*(vertex.co for vertex in obj.data.vertices)))
    nominal = [(max(axis) - min(axis)) * 1000 for axis in axes]
    finished = [number * 1000 for number in obj.dimensions]
    assert all(abs(a - b) < .02 for a, b in zip(nominal, expected)), (obj.name, nominal, expected)
    assert all(abs(a - b) < .7 for a, b in zip(finished, expected)), (obj.name, finished, expected)
    print(f'Dimensions verified for {obj.name}: nominal {nominal}; rounded {finished}', flush=True)

bpy.ops.object.select_all(action='DESELECT')
scene.camera = hero
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
scene.render.filepath = '//Keycult_No2_Render.png'
bpy.context.preferences.filepaths.save_version = 0
foundation_views = [
    (front_face, 'Keycult_No2_TKL_Framsida.png', 535),
    (full_mat, 'Keycult_No2_TKL_Deskmat.png', 720),
    (case_profile, 'Keycult_No2_TKL_Chassiprofil.png', 890),
    (side, 'Keycult_No2_TKL_Sidoprofil.png', 500),
    (hero, 'Keycult_No2_TKL_Snedvy.png', 950),
    (rear, 'Keycult_No2_TKL_Baksida.png', 900),
    (corner, 'Keycult_No2_TKL_Bakhorn_Svart_Rostfritt.png', 840),
    (top, 'Keycult_No2_TKL_Ovanifran.png', 915),
    (left, 'Keycult_No2_TKL_Snedvy_Vanster.png', 950),
    (detail, 'Keycult_No2_TKL_Detalj.png', 900),
    (front_edge, 'Keycult_No2_TKL_Framfas.png', 850),
]

foundation_prefix = 'Keycult_No2_TKL_GMK_Foundation_R2_'
noire_prefix = 'Keycult_No2_TKL_GMK_Noire_'
if comparison_only:
    name = noire_prefix + deskmat_style.title()
    mat_angle = camera('Deskmat comparison | right three-quarter', (495, mat_center_y-746.25, 615),
                       (0, mat_center_y, 0), 990, lens=34)
    mat_angle.data.shift_y = -.065
    mat_top = camera('Deskmat comparison | overhead', (0, mat_center_y, 950),
                     (0, mat_center_y, 0), 980, (0, 0, 0))
    mat_close = camera('Deskmat comparison | close right three-quarter', (365, -430, 345),
                       (38, 24, 12), 460, lens=51)
    views = [
        (mat_angle, f'{name}_Snedvy.png', 830),
        (mat_top, f'{name}_Ovanifran.png', 700),
        (mat_close, f'{name}_Snedvy_Nara.png', 900),
    ]
    if options.noire_ivory_accents:
        views = [(mat_close, f'{name}_VitaAccenter_Snedvy_Nara.png', 900)]
elif keycap_kit == 'noire':
    project = 'Keycult_No2_TKL_GMK_Noire.blend'
    views = [(cam, name.replace('Keycult_No2_TKL_', noire_prefix, 1), height)
             for cam, name, height in foundation_views]
elif keycap_kit == 'dualshot2':
    project = 'Keycult_No2_TKL_GMK_Dualshot_2.blend'
    views = [
        (hero, 'Keycult_No2_TKL_GMK_Dualshot_2_Snedvy.png', 950),
        (top, 'Keycult_No2_TKL_GMK_Dualshot_2_Ovanifran.png', 915),
    ]
elif keycap_kit in REFERENCE_KITS:
    prefix = 'Keycult_No2_TKL_' + keycap_name.replace(' ', '_')
    project = prefix + '.blend'
    views = [(hero, prefix + '_Angle.png', 950), (top, prefix + '_Top.png', 915)]
else:
    project = foundation_prefix.rstrip('_') + '.blend'
    views = [(cam, name.replace('Keycult_No2_TKL_', foundation_prefix, 1), height)
             for cam, name, height in foundation_views]
if __name__ == '__main__':
    if not comparison_only:
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT / project))

    for cam, name, height in views:
        scene.camera = cam
        profile_light.hide_render = cam != corner
        side_light.hide_render = cam != side
        rear_light.hide_render = cam not in (rear, corner)
        front_light.hide_render = cam != front_edge
        profile_rim.hide_render = cam not in (case_profile, front_face)
        for part in rest_parts:
            part.hide_render = cam in (case_profile, front_face)
        scene.render.resolution_y = height
        scene.render.filepath = str(OUT / name)
        bpy.ops.render.render(write_still=True)

    if not comparison_only and keycap_kit in ('foundation', 'noire'):
        # Stand the board on its long front edge so the baseplate reflects the studio.
        keyboard_contact.rotation_euler.x = math.pi / 2
        keyboard_contact.location = metres((0, 64, 0))
        bpy.context.view_layer.update()
        footprint_z = min((obj.matrix_world @ Vector(vertex)).z
                          for obj in keyboard_contact.children_recursive if obj.type == 'MESH'
                          for vertex in obj.bound_box)
        keyboard_contact.location.z = -.0005 - footprint_z
        for part in rest_parts:
            part.hide_render = True
        front_light.hide_render = True
        profile_rim.hide_render = True
        profile_light.hide_render = True
        rear_light.hide_render = True
        under_plate.hide_render = False
        side_light.hide_render = True
        for light in scene.objects:
            if light.type == 'LIGHT':
                light.visible_glossy = False
        scene.camera = underside
        scene.render.resolution_y = 870
        prefix = noire_prefix if keycap_kit == 'noire' else foundation_prefix
        scene.render.filepath = str(OUT / (prefix + 'Undersida.png'))
        bpy.ops.render.render(write_still=True)
