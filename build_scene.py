import math
import argparse
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output'
OUT.mkdir(exist_ok=True)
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
GAP = 2.0
UNIT = 19.05
MAT_WIDTH = 965.2
MAT_DEPTH = 400.05
MAT_THICKNESS = 3.5
MAT_CORK = .8

parser = argparse.ArgumentParser(description='Build and render the Keycult TKL study.')
parser.add_argument('--keycaps', choices=('foundation', 'noire', 'dualshot2'), default='foundation')
parser.add_argument('--deskmat', choices=('wool', 'diffraction', 'disintegration'),
                    help='Choose a mat. Noire defaults to Disintegration, other kits to wool.')
parser.add_argument('--noire-ivory-accents', action='store_true',
                    help='Render the Noire deskmat close-up with ivory Esc and arrow caps.')
options = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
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
REAR_BASE_SETBACK = 6.4
SIDE_BEVEL_INSETS = [4.85, 4.60, 3.96, 2.77, 1.39, .44, .07, 0]
SIDE_UPPER_WALL = 15.0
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


def outline(x0, x1, y0, y1, radius, seam=None, steps=7):
    points = []
    corners = [
        (x1-radius, y0+radius, -90), (x1-radius, y1-radius, 0),
        (x0+radius, y1-radius, 90), (x0+radius, y0+radius, 180),
    ]
    for corner, (cx, cy, start) in enumerate(corners):
        for i in range(steps+1):
            angle = math.radians(start + i * 90 / steps)
            points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
        if seam is not None and corner in (0, 2):
            points.append((x1 if corner == 0 else x0, seam))
    return points


def shell(name, rings, materials, seam_positions=None):
    n = len(rings[0])
    faces = []
    indices = []

    def cap(layer, reverse):
        start = layer*n
        seam = None if seam_positions is None else seam_positions[layer]
        for material_index in range(1 if seam is None else 2):
            face = [start+i for i, (_, y, _) in enumerate(rings[layer])
                    if seam is None or y == seam or (y > seam) == bool(material_index)]
            faces.append(tuple(reversed(face)) if reverse else tuple(face))
            indices.append(material_index)

    cap(0, True)
    for layer in range(len(rings)-1):
        for i in range(n):
            j = (i+1) % n
            faces.append((layer*n+i, layer*n+j, (layer+1)*n+j, (layer+1)*n+i))
            y_pair = rings[layer][i][1], rings[layer][j][1]
            indices.append(int(seam_positions is not None and sum(y_pair)/2 > seam_positions[layer]))
    cap(len(rings)-1, False)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([metres(point) for ring in rings for point in ring], [], faces)
    mesh.update()
    for mat in materials:
        mesh.materials.append(mat)
    for polygon, index in zip(mesh.polygons, indices):
        polygon.material_index = index
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def stitched_deskmat(style, center_y):
    width, depth, thickness = 900, 400, 4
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
    coordinates = nodes.new('ShaderNodeTexCoord')
    grain = nodes.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value = 2400
    grain.inputs['Detail'].default_value = 1
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .18
    bump.inputs['Distance'].default_value = .00008
    cloth.node_tree.links.new(coordinates.outputs['Object'], grain.inputs['Vector'])
    cloth.node_tree.links.new(grain.outputs['Fac'], bump.inputs['Height'])
    cloth.node_tree.links.new(bump.outputs['Normal'], shader.inputs['Normal'])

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
    stitches.bevel_depth = .00012
    stitches.bevel_resolution = 2
    stitches.materials.append(thread)
    path = np.array(perimeter(0))
    path = np.vstack((path, path[0]))
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    count = round(length[-1]/1.25)
    for t in np.linspace(0, length[-1], count, endpoint=False):
        distances = (t + np.array([-.31, 0, .28, .38, .44, .51])) % length[-1]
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


def keyboard_case(mat):
    half = KEYBOARD_WIDTH/2
    rings = []
    for (height, side, radius), side_inset, front_inset in zip(
            LOWER_CASE_PROFILE, SIDE_BEVEL_INSETS, FRONT_LOWER_INSETS, strict=True):
        rise_fraction = height / LOWER_CASE_PROFILE[-1][0]
        ring = []
        for x, y in outline(-half+side, half-side, front_inset, KEYBOARD_DEPTH, radius):
            # Ease the side taper into the shorter front and rear profiles.
            side_weight = (abs(x) - (half-side-radius)) / radius
            side_weight = min(1.0, max(0.0, side_weight))
            side_weight = side_weight**2 * (3 - 2*side_weight)
            rear_side_height = CASE_REAR-SIDE_UPPER_WALL
            side_height = FRONT_BEVEL_RISE + (rear_side_height-FRONT_BEVEL_RISE)*y/KEYBOARD_DEPTH
            face_height = FRONT_BEVEL_RISE if y < KEYBOARD_DEPTH/2 else LOWER_CASE_PROFILE[-1][0]
            z = FEET + rise_fraction * (face_height + side_weight * (side_height-face_height))
            x -= math.copysign(side_weight * (side_inset-side), x)
            ring.append((x, y, z))
        rings.append(ring)

    # A shallow edge break on the deck, with small eased transitions
    # either side of the main machining facet.
    for inset, drop in [(0,.53), (.04,.43), (.10,.34), (.39,.08), (.49,.025), (.54,0)]:
        ring = []
        deck_front = FRONT_TOP_RECESS+inset
        deck_rear = KEYBOARD_DEPTH-inset
        for x, y in outline(-half+inset, half-inset, deck_front, deck_rear,
                            2.56-inset):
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
    for ring in rings:
        for i, (x, y, z) in enumerate(ring):
            rear_blend = max(0, 1-(KEYBOARD_DEPTH-y)/12)
            setback = REAR_BASE_SETBACK * max(0, 1-(z-FEET)/REAR_JOIN_HEIGHT)
            ring[i] = (x, y-rear_blend*setback, z)
    return shell('No. 2 TKL | lower perimeter bevel and eased deck edge', rings, [mat])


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
    top_rear_y = y1-2.65
    rings = []
    seam_positions = []
    # The front plane leans back with the wedge. The narrow, flat chamfer
    # follows the black bar over its full width and rolls around its corners.
    # The bar projects farther rearward above the stepped join.
    for side, front, rear, radius, absolute_z, top_drop, seam_depth in [
        (.49, .60, .65, 2.45, 0.0, None, 15.55),
        (.13, .14, .17, 2.90, .28, None, 15.55),
        (0, 0, 0, 3.09, .72, None, 15.55),
        (.26, 1.03, 1.03, 2.83, 8.86, None, 15.55),
        (.28, 1.15, 1.14, 2.82, 9.84, None, 23.00),
        (.31, 1.23, 2.22, 2.73, None, .73, 23.00),
        (.35, 1.29, 2.27, 2.68, None, .61, 23.00),
        (.68, 1.98, 2.58, 2.36, None, .08, 23.00),
        (.76, 2.10, 2.65, 2.27, None, 0, 23.00),
    ]:
        ring = []
        seam_y = seam if seam_depth == BAR_DEPTH else y0 + seam_depth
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
    obj['Machined front bevel projected width (mm, inferred)'] = .81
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
    center_y = 77.0
    mark = key_engraving_tool()
    mark.location = metres((0, center_y, surface_z))
    subtract(insert, mark)
    insert.data.materials.append(material('Baseplate | shallow key engraving', (.53, .54, .56), .23, 1.0))
    for face in insert.data.polygons:
        if abs(face.center.x) < .010 and abs(face.center.y-center_y/1000) < .016:
            if abs(face.center.z*1000 - (surface_z+.16)) < .015:
                face.material_index = len(insert.data.materials)-1


def grain(mat):
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get('Principled BSDF')
    shader.inputs['Specular IOR Level'].default_value = .29
    shader.inputs['Coat Weight'].default_value = .08
    shader.inputs['Coat Roughness'].default_value = .45
    coords = nodes.new('ShaderNodeTexCoord')

    def fibers(stretch_by, scale, detail, distortion):
        stretch = nodes.new('ShaderNodeVectorMath')
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = stretch_by
        links.new(coords.outputs['Generated'], stretch.inputs[0])
        noise = nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = scale
        noise.inputs['Detail'].default_value = detail
        noise.inputs['Distortion'].default_value = distortion
        links.new(stretch.outputs['Vector'], noise.inputs['Vector'])
        return noise.outputs['Fac']

    field = fibers((3.0, 10.0, 2.6), 2.05, 3, 1.3)
    streaks = fibers((10.0, 85.0, 16.0), 2.5, 2.5, 1.2)
    pores = fibers((78.0, 420.0, 62.0), 2.55, 2.2, .38)
    combine = nodes.new('ShaderNodeMixRGB')
    combine.inputs[0].default_value = .58
    links.new(field, combine.inputs[1])
    links.new(streaks, combine.inputs[2])
    color_nodes = nodes.new('ShaderNodeValToRGB')
    ramp = color_nodes.color_ramp
    ramp.elements[0].position = .22
    ramp.elements[0].color = (.018, .006, .0034, 1)
    ramp.elements[1].position = .78
    ramp.elements[1].color = (.098, .048, .024, 1)
    ramp.elements.new(.50).color = (.049, .0215, .012, 1)
    links.new(combine.outputs[0], color_nodes.inputs[0])
    links.new(color_nodes.outputs[0], shader.inputs['Base Color'])
    roughness = nodes.new('ShaderNodeMapRange')
    roughness.inputs['To Min'].default_value = .39
    roughness.inputs['To Max'].default_value = .62
    links.new(streaks, roughness.inputs['Value'])
    links.new(roughness.outputs['Result'], shader.inputs['Roughness'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .25
    bump.inputs['Distance'].default_value = .00007
    links.new(pores, bump.inputs['Height'])
    links.new(bump.outputs[0], shader.inputs['Normal'])


def felt_fiber_tile():
    """Pack a seamless mask of tangled, randomly oriented short wool fibers."""
    size = 1024
    fibers = 48000
    rng = np.random.default_rng(12873)
    centers = rng.uniform(0, size, (2, fibers))
    angle = rng.uniform(0, 2*math.pi, fibers)
    tangent = np.array([np.cos(angle), np.sin(angle)])
    normal = np.array([-tangent[1], tangent[0]])
    length = rng.uniform(5, 33, fibers)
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
    tile = bpy.data.images.new('Merino felt | tangled fibers, 52 mm repeat', size, size, alpha=False)
    tile.colorspace_settings.name = 'Non-Color'
    tile.pixels.foreach_set(rgba.ravel())
    tile.pack()
    return tile


def wool_texture(mat):
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get('Principled BSDF')
    shader.inputs['Sheen Weight'].default_value = .10
    shader.inputs['Sheen Tint'].default_value = (.15, .15, .145, 1)
    shader.inputs['Sheen Roughness'].default_value = .94
    shader.inputs['Specular IOR Level'].default_value = .045
    coords = nodes.new('ShaderNodeTexCoord')
    scale = nodes.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.inputs['Scale'].default_value = 1/.052
    links.new(coords.outputs['Object'], scale.inputs[0])
    fibers = nodes.new('ShaderNodeTexImage')
    fibers.image = felt_fiber_tile()
    links.new(scale.outputs['Vector'], fibers.inputs['Vector'])
    flecks = nodes.new('ShaderNodeTexNoise')
    flecks.inputs['Scale'].default_value = 410
    flecks.inputs['Detail'].default_value = 3.1
    links.new(coords.outputs['Object'], flecks.inputs['Vector'])
    mottling = nodes.new('ShaderNodeMixRGB')
    mottling.inputs[0].default_value = .36
    links.new(fibers.outputs['Color'], mottling.inputs[1])
    links.new(flecks.outputs['Fac'], mottling.inputs[2])
    ramp_node = nodes.new('ShaderNodeValToRGB')
    ramp = ramp_node.color_ramp
    ramp.elements[0].position = .25
    ramp.elements[0].color = (.0046, .0046, .0045, 1)
    ramp.elements[1].position = .66
    ramp.elements[1].color = (.045, .045, .044, 1)
    ramp.elements.new(.42).color = (.013, .013, .0126, 1)
    ramp.elements.new(.54).color = (.024, .024, .0233, 1)
    links.new(mottling.outputs[0], ramp_node.inputs[0])
    links.new(ramp_node.outputs[0], shader.inputs['Base Color'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .31
    bump.inputs['Distance'].default_value = .000036
    links.new(fibers.outputs['Color'], bump.inputs['Height'])
    links.new(bump.outputs[0], shader.inputs['Normal'])


bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'MILLIMETERS'
keycap_name = {'foundation': 'GMK Foundation CYL R2', 'noire': 'GMK CYL Noire R2',
               'dualshot2': 'GMK CYL Dualshot 2'}[keycap_kit]
scene['Study status'] = f'ISO WK with Cherry-profile CAD and {keycap_name}. Exterior case and finish approximated.'
scene['Cherry profile geometry'] = 'Santiago Castelo, endeavoursc/cherry-mx-keycaps (MIT), FBX at ac20c0f.'
bpy.data.texts.new('Cherry CAD license').write((ROOT / 'assets' / 'Cherry-MIT.txt').read_text())
scene['Foot assumptions (mm)'] = 'Keyboard 1.75 mm free height, 1.15 mm into wool. Rest pads 0.9 mm free height, 0.4 mm into wool. Rounded foot seats and placement inferred from underside photos.'
scene['Keyboard reference'] = 'https://resources.keycult.com/specs_no_2_tkl.html'
scene['Wrist rest reference'] = 'https://novelkeys.com/products/keycult-wrist-rests-r2'
scene['Wrist rest bar nominal depth (mm)'] = BAR_DEPTH
scene['Wrist rest bar note'] = 'Approximate top seam traced from the published drawing. Internal joint omitted.'
scene['Gap (mm)'] = GAP
scene['Keyboard opening and layout'] = 'ISO WK, shown with Swedish legends.'
scene['Materials'] = 'Appearance matched visually to vendor images. Custom procedural walnut and licensed Cherry-profile CAD. Physical samples not measured.'
scene['Foundation reference'] = 'https://www.swagkey.kr/1733221419/?idx=1575'

case_mat = material('Case | satin black anodized aluminum', (.012, .012, .012), .52, .60)
plate = material('Interior | dark placeholder', (0.025, 0.028, 0.032), 0.56)
rubber = material('Feet | silicone placeholder', (0.018, 0.018, 0.019), 0.83)
def srgb_channel(channel):
    channel /= 255
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def cap_color(name, rgb, roughness=0.46, specular=0.22):
    mat = material(keycap_name + ' | ' + name, tuple(map(srgb_channel, rgb)), roughness)
    mat.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value = specular
    return mat


cap_a = cap_color('warm ivory alphas', (171, 160, 137))
cap_b = cap_color('warm taupe modifiers', (111, 102, 87))
cap_black = cap_color('charcoal Esc', (53, 51, 45))
cap_green = cap_color('sage Shift', (96, 142, 106))
cap_red = cap_color('brick Control', (148, 40, 35))
cap_orange = cap_color('orange Super', (193, 81, 26))
cap_teal = cap_color('teal Alt', (25, 82, 91))
ink_on_light = cap_color('taupe legends', (43, 36, 24), 0.61, 0.035)
ink_on_dark = cap_color('CP-style cream legends', (239, 230, 207), 0.55, 0.07)
if keycap_kit == 'noire':
    noire_black = cap_color('CR-style black ABS', (23, 23, 24), .50, .14)
    noire_cream = cap_color('muted warm legends', (211, 202, 184), .50, .14)
    if options.noire_ivory_accents:
        noire_ivory = cap_color('Noire | warm ivory accent ABS', (229, 222, 204), .50, .14)
elif keycap_kit == 'dualshot2':
    dual_gray = cap_color('console gray', (121, 124, 128))
    dual_ink = cap_color('dark legends', (24, 25, 27), .55, .07)
    dual_accents = {
        'red': cap_color('red', (217, 46, 41)),
        'yellow': cap_color('yellow', (231, 180, 39)),
        'teal': cap_color('teal', (40, 169, 180)),
        'blue': cap_color('blue', (40, 123, 194)),
    }


def cap_style(label, foundation_mat):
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
    return foundation_mat, ink_on_light if foundation_mat == cap_a else ink_on_dark


legend_font = bpy.data.fonts.load(str(ROOT / 'assets' / 'AdwaitaSans-Regular.ttf'))
legend_font.pack()
bpy.data.texts.new('Adwaita font license').write((ROOT / 'assets' / 'Adwaita-LICENSE.txt').read_text())
wood = material('Walnut | provisional grain', (0.15, 0.062, 0.026), 0.44)
grain(wood)
black_bar = material('Bar | satin black anodized aluminum', (.0115, .0115, .0115), .49, .60)
wool = material('Deskmat | dense anthracite merino felt', (.015, .015, .0145), .98)
wool_texture(wool)
cork = material('Deskmat | thin natural cork backing', (.22, .128, .06), .93)
cork_shader = cork.node_tree.nodes.get('Principled BSDF')
cork_shader.inputs['Specular IOR Level'].default_value = .06
table = material('Backdrop | neutral graphite', (0.046, 0.049, 0.055), 0.86)

case = keyboard_case(case_mat)
insert_mat = material('Baseplate | mirror-polished stainless steel', (.64, .65, .67), .105, 1.0)
insert = case.copy()
insert.data = case.data.copy()
insert.name = 'No. 2 TKL | stainless steel baseplate'
insert.data.materials[0] = insert_mat
bpy.context.collection.objects.link(insert)
case['Front height without feet (mm)'] = CASE_FRONT
case['Rear height without feet (mm)'] = CASE_REAR
case['Additional feet (mm)'] = FEET
case['Typing angle (degrees)'] = TYPING_ANGLE
case['Upper rear side wall above taper (mm, inferred)'] = SIDE_UPPER_WALL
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
plate_half_width = 171.72
plate_front = 3.25
floor_shape = outline(-plate_half_width, plate_half_width, plate_front, 139.0, 1.32)
floor_pocket = flat_prism('Baseplate underside pocket tool', floor_shape, FEET-3.0, FEET+7.0)

for x0 in (-168.9, 148.1):
    x1 = x0+20.8
    for y0 in (2.65, 117.15):
        y1 = y0+4.0
        seat = outline(x0-.23, x1+.23, y0-.23, y1+.23, .95)
        # Keep aluminum behind the feet. The front slots open onto the rim.
        slot_front = plate_front-1.0 if y0 < plate_front else y0-.23
        plate_slot = outline(x0-.23, x1+.23, slot_front, y1+.23, .95)
        subtract(floor_pocket, flat_prism('Stainless foot clearance tool', plate_slot, -1, FEET+7.1))
        subtract(case, flat_prism('Silicone foot seat tool', seat, -1, FEET+.825))
        foot = flat_prism('Silicone foot', outline(x0, x1, y0, y1, .72), 0, FEET+.80, rubber)
        bevel(foot, .24)

# Divide a single outer envelope so the metal and the case meet on the same
# sloping rear face and the same underside plane.
rear_mask = rear_reveal('Rear stainless boundary', 172.0, FEET-2.0,
                        rear_join_z, 5.3, 134.2, 146.0)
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
        mesh_templates[name] = mesh, tree, (maximum[0] - minimum[0]) * 1000
    return mesh_templates[name]


def cap_object(label, template, x, y, mat):
    mesh, tree, width = cap_template(template)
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
    return obj, tree, width


def legend(cap, surface, label, x, y, size, ink, top_limit=None):
    if not label:
        return
    text = bpy.data.curves.new('Legend | ' + label, 'FONT')
    text.font = legend_font
    text.body = label
    text.size = size / 1000
    text.materials.append(ink)
    obj = bpy.data.objects.new('Legend source', text)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(text)
    if top_limit is not None:
        y = min(y, top_limit - max(vertex.co.y for vertex in mesh.vertices)*1000)
    place_legend(cap, surface, label, mesh, x, y)


def place_legend(cap, surface, label, mesh, x=0, y=0):
    obj = bpy.data.objects.new('Legend | ' + label, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = cap
    obj.matrix_parent_inverse = Matrix.Identity(4)
    for vertex in mesh.vertices:
        ray_x = vertex.co.x + x / 1000
        ray_y = vertex.co.y + y / 1000
        hit, _, _, _ = surface.ray_cast(Vector((ray_x, ray_y, .035)), Vector((0, 0, -1)))
        if hit is None:
            raise ValueError(f'Legend {label!r} outside cap at {ray_x*1000:.2f}, {ray_y*1000:.2f}')
        vertex.co = (ray_x, ray_y, hit.z + .000055)
    mesh.update()


def noire_esc_mark(cap, surface, ink):
    vertices = []
    faces = []
    for radius in (1.6, 2.6, 3.6, 4.6):
        start = len(vertices)
        for r in (radius-.23, radius+.23):
            vertices.append(metres((r, -3.8, 0)))
        for i in range(25):
            angle = i*math.pi/24
            for r in (radius-.23, radius+.23):
                vertices.append(metres((r*math.cos(angle), -2+r*math.sin(angle), 0)))
        for r in (radius-.23, radius+.23):
            vertices.append(metres((-r, -3.8, 0)))
        faces.extend((i, i+1, i+3, i+2) for i in range(start, len(vertices)-2, 2))
    dot = len(vertices)
    vertices.extend(metres((1.22*math.cos(i*math.tau/24), 4.65+1.22*math.sin(i*math.tau/24), 0))
                    for i in range(24))
    faces.append(tuple(range(dot, dot+24)))
    mesh = bpy.data.meshes.new('Noire | arch and dot novelty')
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(ink)
    place_legend(cap, surface, 'Noire arch and dot', mesh)


def noire_disintegration_esc(cap, surface, ink):
    vertices = []
    faces = []
    # Quarter circles on the black R1 key in the Noire R2 TKL kit.
    corners = (
        ('SW', 'NW', 'SW'),
        ('NE', 'NE', 'NW'),
        ('SE', 'NE', 'SE'),
    )
    starts = {'SW': 0, 'SE': 1, 'NE': 2, 'NW': 3}
    radius = 3.14
    pitch = 3.50
    for row, pattern in enumerate(corners):
        for column, corner in enumerate(pattern):
            x = (column-1)*pitch + (radius/2 if 'E' in corner else -radius/2)
            y = (1-row)*pitch + (radius/2 if 'N' in corner else -radius/2)
            start = len(vertices)
            vertices.append(metres((x, y, 0)))
            for step in range(13):
                angle = (starts[corner] + step/12)*math.pi/2
                vertices.append(metres((x+radius*math.cos(angle), y+radius*math.sin(angle), 0)))
            faces.append(tuple(range(start, len(vertices))))
    mesh = bpy.data.meshes.new('Noire | quarter-circle novelty')
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(ink)
    place_legend(cap, surface, 'Noire quarter-circle grid', mesh)


def noire_modifier_mark(cap, surface, ink, label):
    vertices = []
    faces = []

    def stroke(x0, y0, x1, y1):
        tangent = Vector((x1-x0, y1-y0))
        normal = tangent.orthogonal().normalized() * .23
        start = len(vertices)
        vertices.extend(metres((x, y, 0)) for x, y in (
            (x0-normal.x, y0-normal.y), (x1-normal.x, y1-normal.y),
            (x1+normal.x, y1+normal.y), (x0+normal.x, y0+normal.y),
        ))
        faces.append(tuple(range(start, start+4)))

    if label in ('Control', 'Super'):
        turn = 1 if label == 'Control' else -1
        for radius in (1.15, 1.93, 2.71, 3.49):
            start = len(vertices)
            for i in range(17):
                angle = math.pi - i*math.pi/32
                for r in (radius-.23, radius+.23):
                    vertices.append(metres((turn*(-2+r*math.cos(angle)),
                                            turn*(-1.1+r*math.sin(angle)), 0)))
            for r in (radius-.23, radius+.23):
                vertices.append(metres((turn*6.2, turn*(-1.1+r), 0)))
            faces.extend((i, i+2, i+3, i+1) for i in range(start, len(vertices)-2, 2))
        dot_x, dot_y = -4.85*turn, -2.85*turn
    else:
        for i in range(4):
            stroke(-3.8+i*1.43, -3.3, 1.9+i*1.43, 3.3)
        dot_x, dot_y = -5.0, 2.45
    dot = len(vertices)
    for i in range(24):
        angle = math.tau*i/24
        vertices.append(metres((dot_x+1.39*math.cos(angle), dot_y+1.39*math.sin(angle), 0)))
    faces.append(tuple(range(dot, dot+24)))
    mesh = bpy.data.meshes.new(f'Noire | {label} novelty')
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(ink)
    place_legend(cap, surface, f'Noire {label} novelty', mesh)


def noire_arrow(cap, surface, ink, label):
    angle = {'→': 0, '↑': math.pi/2, '←': math.pi, '↓': -math.pi/2}[label]
    points = [(-2.6, -.29), (.50, -.29), (.50, -1.45), (2.6, 0),
              (.50, 1.45), (.50, .29), (-2.6, .29)]
    mesh = bpy.data.meshes.new(f'Noire | {label}')
    mesh.from_pydata([metres((x*math.cos(angle)-y*math.sin(angle),
                             1.25+x*math.sin(angle)+y*math.cos(angle), 0))
                       for x, y in points], [], [tuple(range(len(points)))])
    mesh.materials.append(ink)
    place_legend(cap, surface, label, mesh)


dual_legends = {
    '§': ('½', '§'), '1': ('!', '1'), '2': ('"', '2'), '3': ('#', '3'),
    '4': ('¤', '4'), '5': ('%', '5'), '6': ('&', '6'), '7': ('/', '7'),
    '8': ('(', '8'), '9': (')', '9'), '0': ('=', '0'), '+': ('?', '+'),
    '´': ('`', '´'), '¨': ('^', '¨'), "'": ('*', "'"), '<': ('>', '<'),
    ',': (';', ','), '.': (':', '.'), '-': ('_', '-'),
}
modifier_legends = {'Backspace': '← Backspace', 'Tab': '⇥ Tab', 'Shift': '⇧ Shift'}
noire_modifier_legends = {'Super': 'System', 'Menu': 'Fn', 'PrtSc': 'Print', 'Scroll': 'Lock'}
noire_third_legends = {'2': '@', '3': '£', '4': '$', '5': '€', '7': '{', '8': '[',
                       '9': ']', '0': '}', '+': '\\', '¨': '~', '<': '|'}


def key(label, x, y, units, row, mat):
    mat, ink = cap_style(label, mat)
    profile = (1, 1, 2, 3, 4, 4)[row]
    if units == 6.25:
        template = 'Convex_6.25u'
    elif label in ('F', 'J') and profile == 3:
        template = 'R3_1u_Barred'
    else:
        template = f'R{profile}_{units:g}u'
    obj, surface, width = cap_object(label, template, x, y, mat)
    if keycap_kit == 'noire' and label == 'Esc':
        if deskmat_style == 'disintegration':
            noire_disintegration_esc(obj, surface, ink)
        else:
            noire_esc_mark(obj, surface, ink)
        return
    if keycap_kit == 'noire' and x < 0 and row == 5 and label in ('Control', 'Super', 'Alt'):
        noire_modifier_mark(obj, surface, ink, label)
        return
    if len(label) == 1 and label.isalpha():
        legend(obj, surface, label, -width/2+3.8, 2.45, 9.0, ink, top_limit=7.25)
        return
    if keycap_kit == 'noire':
        if label in ('←', '↓', '→', '↑'):
            noire_arrow(obj, surface, ink, label)
        elif label in dual_legends:
            shifted, normal = dual_legends[label]
            legend(obj, surface, shifted, -width/2+3.8, 2.75, 4.85, ink)
            legend(obj, surface, normal, -width/2+3.8, -2.1, 4.85, ink)
            if label in noire_third_legends:
                legend(obj, surface, noire_third_legends[label], -.1, -2.1, 3.5, ink)
        else:
            mark = noire_modifier_legends.get(label, label)
            legend(obj, surface, mark, -width/2+3.8, 1.75, 4.05, ink)
        return
    pos_x = -width / 2 + 4.0
    if label in dual_legends:
        marks = [(dual_legends[label][0], 2.45, 4.2), (dual_legends[label][1], -1.65, 4.2)]
    elif label in ('←', '↓', '→', '↑'):
        pos_x = -2.0
        marks = [(label, -1.35, 5.7)]
    else:
        marks = [(modifier_legends.get(label, label), 1.65, 3.75)]
    for mark, y_in_cap, size in marks:
        legend(obj, surface, mark, pos_x, y_in_cap, size, ink)


def iso_enter():
    width = 1.5 * UNIT
    y = 7 + 3 * UNIT
    mat, ink = cap_style('ISO Enter', cap_b)
    obj, surface, _ = cap_object('ISO Enter', 'R2-R3_ISO_Enter', main_right - width / 2, y, mat)
    if keycap_kit == 'noire':
        legend(obj, surface, 'Enter', -7.0, 9.0, 4.05, ink)
    else:
        legend(obj, surface, '↵ Enter', -7.0, 9.0, 3.75, ink)


bottom = [
    ('Control', 1.25, cap_red), ('Super', 1.25, cap_orange), ('Alt', 1.25, cap_teal),
    ('', 6.25, cap_a), ('Alt', 1.25, cap_teal), ('Super', 1.25, cap_b),
    ('Menu', 1.25, cap_b), ('Control', 1.25, cap_red),
]
if keycap_kit != 'foundation':
    bottom[4] = ('Alt Gr', 1.25, cap_b)
if keycap_kit == 'dualshot2':
    bottom[1] = ('Start', 1.25, cap_b)
    bottom[5] = ('Select', 1.25, cap_b)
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
mark_y = rest_y0+12.3
rest_slope = math.tan(math.radians(REST_ANGLE))
for vertex in mark.data.vertices:
    x, y, z = (axis*1000 for axis in vertex.co)
    y = mark_y-.40*y
    surface_z = REST_REAR-(rest_y1-2.65-y)*rest_slope
    vertex.co = metres((mark_x-.35*x, y, surface_z+.4*z))
mark.data.update()
subtract(body, mark)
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
mat_shape = outline(-MAT_WIDTH/2, MAT_WIDTH/2, mat_center_y-MAT_DEPTH/2,
                    mat_center_y+MAT_DEPTH/2, 9)
felt_depth = MAT_THICKNESS-MAT_CORK
deskmat = shell('Anthracite merino felt with cork backing | Medium Plus',
                [[(x, y, z) for x, y in mat_shape] for z in (-MAT_THICKNESS, -felt_depth, 0)],
                [wool, cork])
ring_size = len(mat_shape)
for face in deskmat.data.polygons[:ring_size+1]:
    face.material_index = 1
bevel(deskmat, .13)
scene['Deskmat reference'] = 'Dense anthracite Merino fiber and thin cork backing modeled from the supplied close-up. Medium Plus footprint, 38 × 15.75 in, retained as the layout assumption.'
mat_dimensions = (MAT_WIDTH, MAT_DEPTH, MAT_THICKNESS)
if deskmat_style != 'wool':
    bpy.data.objects.remove(deskmat, do_unlink=True)
    deskmat, mat_dimensions = stitched_deskmat(deskmat_style, mat_center_y)
    scene['Deskmat reference'] = 'apiarykeyboards Noire deskmat, cloth print over rubber with stitched edges. Oblotzky product artwork and NovelKeys product photography.'
scene['Edge geometry'] = 'The rounded front shoulder is about 12 mm above the underside. The deck edge is slightly behind that shoulder, and the side taper rises toward the rear. Estimated visually from the supplied photos.'
scene['Raw profile reference'] = 'https://keycult.com/products/no-2-tkl-raw-edition'
scene['Rear reference'] = 'https://keycult.com/pages/no-2-build-log and Keycult No. 2/TKL Rev. 2 Matte Black & Blue Waves product photos.'
scene['Rear revisions'] = 'The aluminum and stainless steel use a shared sloped rear envelope. The USB-C counterbore crosses the join. Dimensions are inferred visually.'
scene['Underside'] = 'The flat stainless underside meets the aluminum rim on the same plane and turns into the sloped rear wall. Open front foot notches, inset rear feet and an engraved key.'
scene['Stainless steel finish reference'] = 'https://geon.works/products/keycult-no-2-tkl-bottom'
scene['Lighting'] = 'Directional broad key, low fill and edge light; dark charcoal wool.'
level_box('Studio backdrop', -1500, 1500, -1500, 1500, -30, -MAT_THICKNESS-.1, table)

scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get('Background')
background.inputs['Color'].default_value = (.61, .61, .61, 1)
background.inputs['Strength'].default_value = .12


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


softbox('Key | soft directional light', (-270, -140, 320), (0, 20, 0), 21, .33, .24)
softbox('Fill | low neutral bounce', (300, 30, 275), (0, 25, 18), 4, .44, .40)
rim_light = softbox('Rim | soft edge light', (60, 310, 235), (0, 50, 25), 7, .37, .13)
softbox('Low grazing light for wool and edge breaks', (385, -100, 145), (0, 0, 12), 1.4, .22, .10)
profile_light = softbox('Side profile only | broad fill', (520, -22, 85), (0, 36, 20), 11, .38, .20)
profile_light.hide_render = True
profile_light.hide_viewport = True
rear_light = softbox('Rear detail only | broad fill', (35, 430, 160), (10, 130, 19), 11, .33, .19)
rear_light.hide_render = True
rear_light.hide_viewport = True
front_light = softbox('Wrist chamfer only | grazing strip', (165, -210, 135), (145, -58, 13), 4, .26, .065)
front_light.hide_render = True
front_light.hide_viewport = True
under_fill = softbox('Underside only | narrow edge fill', (235, 119, 310), (33, 68, 18), 4, .31, .12)
under_fill.hide_render = True
under_fill.hide_viewport = True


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
side = camera('02 | Orthographic right side', (680, 36, 25), (0, 36, 25), 255)
hero = camera('03 | Right three-quarter', (352, -450, 365), (0, 29, 8), 431, lens=54)
left = camera('04 | Left three-quarter, lower', (-400, -475, 215), (0, 25, 16), 430, lens=52)
detail = camera('05 | Foundation and walnut detail', (-135, -215, 200), (-66, 29, 6), 242)
rear = camera('06 | Rear stainless baseplate and USB-C', (308, 490, 166), (1, 86, 21), 440, lens=43)
front_edge = camera('07 | Wrist engraving, chamfer and stepped joint', (245, -250, 140), (123, -37, 12), 200, lens=72)
case_profile = camera('08 | Low front and side chassis profile', (300, -470, 105), (0, 55, 18), 440, lens=46)
corner = camera('09 | Low rear corner reference', (295, 251, 78), (69, 108, 20), 440, lens=38)
underside = camera('10 | Stainless underside and rear bend', (150, -88, 510), (0, 70, 26), 550)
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

noire_prefix = 'Keycult_No2_TKL_GMK_Noire_'
if comparison_only:
    name = noire_prefix + deskmat_style.title()
    mat_angle = camera('Deskmat comparison | right three-quarter', (495, -710, 615),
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
else:
    project = 'Keycult_No2_TKL_Reviderad.blend'
    views = foundation_views
if not comparison_only:
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / project))

for cam, name, height in views:
    scene.camera = cam
    profile_light.hide_render = cam not in (side, corner)
    rear_light.hide_render = cam not in (rear, corner)
    front_light.hide_render = cam != front_edge
    profile_rim.hide_render = cam not in (case_profile, front_face)
    for part in rest_parts:
        part.hide_render = cam in (case_profile, front_face)
    scene.render.resolution_y = height
    scene.render.filepath = str(OUT / name)
    bpy.ops.render.render(write_still=True)

if not comparison_only and keycap_kit in ('foundation', 'noire'):
    # Flip the assembled keyboard onto its keycaps to match the underside photos.
    keyboard_contact.rotation_euler.x = math.pi - math.atan2(CASE_REAR-CASE_FRONT, KEYBOARD_DEPTH)
    keyboard_contact.location = metres((0, KEYBOARD_DEPTH, 0))
    bpy.context.view_layer.update()
    footprint_z = min((obj.matrix_world @ Vector(vertex)).z
                      for obj in keyboard_contact.children_recursive if obj.type == 'MESH'
                      for vertex in obj.bound_box)
    keyboard_contact.location.z = -.0005 - footprint_z
    for part in rest_parts:
        part.hide_render = True
    front_light.hide_render = True
    profile_rim.hide_render = True
    under_fill.hide_render = False
    # Keep the large softbox reflection below white so the cut edges of the key read.
    rim_light.data.energy *= .18
    under_fill.data.energy *= .45
    scene.camera = underside
    scene.render.resolution_y = 870
    prefix = noire_prefix if keycap_kit == 'noire' else 'Keycult_No2_TKL_'
    scene.render.filepath = str(OUT / (prefix + 'Undersida.png'))
    bpy.ops.render.render(write_still=True)
