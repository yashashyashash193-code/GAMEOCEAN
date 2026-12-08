"""Shared utilities for Turtle Trash Dash 3D asset generation and validation."""

import bpy
import bmesh
import json
import math
import os
import struct
from mathutils import Vector, Euler, Matrix


def clean_scene():
    """Remove all objects and orphan data blocks for a clean deterministic build."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    for coll_attr in ('meshes', 'materials', 'images', 'textures', 'cameras', 'lights', 'curves', 'actions'):
        coll = getattr(bpy.data, coll_attr, None)
        if coll is None:
            continue
        for item in list(coll):
            coll.remove(item, do_unlink=True)


def srgb_to_linear(c):
    """Convert single sRGB channel [0..1] to linear light."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear(hex_str):
    """Convert '#RRGGBB' sRGB hex string to linear (r, g, b, 1.0)."""
    h = hex_str.lstrip('#')
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), 1.0)


def make_image_rgba(name, width, height, rgba_floats, is_data=False):
    """Create and pack a PNG image into Blender data from flat RGBA floats [0..1]."""
    img = bpy.data.images.new(name=name, width=width, height=height, alpha=True)
    if is_data:
        img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(rgba_floats)
    img.pack()
    return img


def make_normal_from_height(name, width, height, heights, strength=1.5):
    """Generate a packed tangent-space normal map PNG from a 2D float height list."""
    out = [0.0] * (width * height * 4)
    for y in range(height):
        ym = (y - 1) % height
        yp = (y + 1) % height
        row_m = ym * width
        row_p = yp * width
        row = y * width
        for x in range(width):
            xm = (x - 1) % width
            xp = (x + 1) % width
            dx = (heights[row + xp] - heights[row + xm]) * strength
            dy = (heights[row_p + x] - heights[row_m + x]) * strength
            nx, ny, nz = -dx, -dy, 1.0
            inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
            idx = (row + x) * 4
            out[idx] = nx * inv * 0.5 + 0.5
            out[idx + 1] = ny * inv * 0.5 + 0.5
            out[idx + 2] = nz * inv * 0.5 + 0.5
            out[idx + 3] = 1.0
    return make_image_rgba(name, width, height, out, is_data=True)


def ensure_uvs(obj, mode='BOX', scale=1.0):
    """Create clean UVs on mesh object ('BOX', 'CYLINDER', or 'PLANAR_Z')."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co * scale
            if mode == 'CYLINDER':
                u = (math.atan2(co.y, co.x) / math.tau + 0.5) % 1.0
                v = (co.z * 0.5 + 0.5)
            elif mode == 'PLANAR_Z':
                u = co.x * 0.5 + 0.5
                v = co.y * 0.5 + 0.5
            else:
                if az >= ax and az >= ay:
                    u, v = co.x * 0.5 + 0.5, co.y * 0.5 + 0.5
                elif ax >= ay:
                    u, v = co.y * 0.5 + 0.5, co.z * 0.5 + 0.5
                else:
                    u, v = co.x * 0.5 + 0.5, co.z * 0.5 + 0.5
            loop[uv_layer].uv = (u, v)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def make_material(
    name,
    hex_color,
    roughness=0.5,
    metallic=0.0,
    alpha=1.0,
    emissive_hex=None,
    emissive_scale=1.0,
    backface_culling=None,
    color_image=None,
    normal_image=None,
    normal_strength=1.0,
):
    """Create a glTF-safe Principled BSDF material (r128 compatible), with optional packed textures."""
    mat = bpy.data.materials.new(name=name)
    if not mat.use_nodes:
        mat.use_nodes = True

    nt = mat.node_tree
    bsdf = None
    for node in nt.nodes:
        if node.type == 'BSDF_PRINCIPLED':
            bsdf = node
            break
    if bsdf is None:
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')

    lin = hex_to_linear(hex_color)
    bsdf.inputs['Base Color'].default_value = lin
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Alpha'].default_value = alpha
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.0

    if color_image is not None:
        tex_node = nt.nodes.new('ShaderNodeTexImage')
        tex_node.image = color_image
        nt.links.new(tex_node.outputs['Color'], bsdf.inputs['Base Color'])

    if normal_image is not None:
        ntex_node = nt.nodes.new('ShaderNodeTexImage')
        ntex_node.image = normal_image
        nmap_node = nt.nodes.new('ShaderNodeNormalMap')
        nmap_node.inputs['Strength'].default_value = normal_strength
        nt.links.new(ntex_node.outputs['Color'], nmap_node.inputs['Color'])
        nt.links.new(nmap_node.outputs['Normal'], bsdf.inputs['Normal'])

    if emissive_hex:
        el = hex_to_linear(emissive_hex)
        bsdf.inputs['Emission Color'].default_value = (
            el[0] * emissive_scale,
            el[1] * emissive_scale,
            el[2] * emissive_scale,
            1.0,
        )
        bsdf.inputs['Emission Strength'].default_value = 1.0
    else:
        bsdf.inputs['Emission Color'].default_value = (0.0, 0.0, 0.0, 1.0)
        bsdf.inputs['Emission Strength'].default_value = 0.0

    if alpha < 0.999:
        if hasattr(mat, 'blend_method'):
            mat.blend_method = 'BLEND'
        if hasattr(mat, 'surface_render_method'):
            mat.surface_render_method = 'BLENDED'
        mat.use_backface_culling = False if backface_culling is None else backface_culling
    else:
        mat.use_backface_culling = True if backface_culling is None else backface_culling

    return mat


def create_mesh_object(name, bm, material=None, location=(0.0, 0.0, 0.0)):
    """Create a mesh object from a bmesh, recalc normals, and link to active scene."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name=name + '_Mesh')
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = Vector(location)
    if material is not None:
        obj.data.materials.append(material)
    return obj


def shade_polygons(obj, smooth=True):
    """Set smooth or flat shading on all polygons of a mesh object."""
    mesh = obj.data
    vals = [smooth] * len(mesh.polygons)
    mesh.polygons.foreach_set('use_smooth', vals)
    mesh.update()


def apply_all_modifiers(obj):
    """Apply all modifiers on obj in object mode."""
    if not obj.modifiers:
        return
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)


def apply_rotation_scale(obj):
    """Bake rotation and scale into mesh vertices while preserving origin/pivot."""
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)


def set_origin_world(obj, world_pos):
    """Shift object origin to world_pos without moving mesh geometry in world space."""
    world_pos = Vector(world_pos)
    mat_inv = obj.matrix_world.inverted()
    delta_local = mat_inv @ world_pos
    for v in obj.data.vertices:
        v.co -= delta_local
    obj.matrix_world.translation = world_pos


def clean_mesh_hygiene(obj, triangulate_ngons=True, merge_dist=0.0):
    """Ensure outward normals, no duplicate overlapping faces, and no curved n-gons."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if merge_dist > 0.0:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge_dist)
    if triangulate_ngons:
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def count_tris(obj):
    """Return exact triangle count of a mesh object."""
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def scene_tri_count():
    """Return total triangle count across all mesh objects in the scene."""
    return sum(count_tris(o) for o in bpy.data.objects if o.type == 'MESH')


def scene_bbox():
    """Compute world-space bounding box (min, max, size, center) in Blender coords."""
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        eval_obj = obj.evaluated_get(deps)
        mesh = eval_obj.to_mesh()
        mat = obj.matrix_world
        for v in mesh.vertices:
            pts.append(mat @ v.co)
        eval_obj.to_mesh_clear()
    if not pts:
        return Vector(), Vector(), Vector(), Vector()
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx, mx - mn, (mn + mx) * 0.5


def recenter_scene_at_origin(shift_z=True):
    """Shift top-level objects so the scene bounding-box center is at (0,0,0)."""
    mn, mx, _, ctr = scene_bbox()
    offset = Vector((ctr.x, ctr.y, ctr.z if shift_z else 0.0))
    for obj in bpy.data.objects:
        if obj.parent is None:
            obj.location -= offset


def purge_unused():
    """Remove unused materials, cameras, lights, empties, and orphan meshes."""
    for obj in list(bpy.data.objects):
        if obj.type != 'MESH':
            bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)


def export_glb(filepath):
    """Export current scene as clean, uncompressed, r128-compatible GLB."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    purge_unused()

    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            apply_all_modifiers(obj)
            apply_rotation_scale(obj)
            clean_mesh_hygiene(obj)

    bpy.ops.object.select_all(action='DESELECT')
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            obj.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format='GLB',
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_materials='EXPORT',
        export_vertex_color='MATERIAL',
        export_attributes=False,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_skins=False,
        export_morph=False,
        export_unused_images=False,
        export_unused_textures=False,
        export_draco_mesh_compression_enable=False,
        export_meshopt_compression_enable=False,
        export_use_gltfpack=False,
        use_selection=True,
    )


FORBIDDEN_EXTS = {
    'KHR_draco_mesh_compression',
    'EXT_meshopt_compression',
    'KHR_materials_transmission',
    'KHR_materials_emissive_strength',
    'KHR_texture_transform',
}


def inspect_glb(filepath):
    """Parse GLB binary directly to inspect triangle count, bbox, nodes, and extensions."""
    with open(filepath, 'rb') as f:
        magic, version, total_len = struct.unpack('<4sII', f.read(12))
        if magic != b'glTF':
            raise ValueError(f'Invalid GLB header in {filepath}')
        clen, ctype = struct.unpack('<II', f.read(8))
        if ctype != 0x4E4F534A:
            raise ValueError(f'Missing JSON chunk in {filepath}')
        gltf = json.loads(f.read(clen).decode('utf-8'))

    exts = set(gltf.get('extensionsUsed', [])) | set(gltf.get('extensionsRequired', []))
    bad_exts = sorted(exts & FORBIDDEN_EXTS)

    accessors = gltf.get('accessors', [])
    tris = 0
    gmin = [float('inf')] * 3
    gmax = [float('-inf')] * 3

    # Build node world matrices (glTF Y-up)
    nodes = gltf.get('nodes', [])
    parent_map = {}
    for idx, nd in enumerate(nodes):
        for ch in nd.get('children', []):
            parent_map[ch] = idx

    def node_local_mat(nd):
        if 'matrix' in nd:
            m = nd['matrix']
            return Matrix((
                (m[0], m[4], m[8], m[12]),
                (m[1], m[5], m[9], m[13]),
                (m[2], m[6], m[10], m[14]),
                (m[3], m[7], m[11], m[15]),
            ))
        t = nd.get('translation', [0.0, 0.0, 0.0])
        r = nd.get('rotation', [0.0, 0.0, 0.0, 1.0])  # xyzw
        s = nd.get('scale', [1.0, 1.0, 1.0])
        from mathutils import Quaternion
        q = Quaternion((r[3], r[0], r[1], r[2]))
        mat = Matrix.Translation(Vector(t)) @ q.to_matrix().to_4x4()
        mat = mat @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
        return mat

    world_mats = {}

    def get_world_mat(idx):
        if idx in world_mats:
            return world_mats[idx]
        lm = node_local_mat(nodes[idx])
        if idx in parent_map:
            wm = get_world_mat(parent_map[idx]) @ lm
        else:
            wm = lm
        world_mats[idx] = wm
        return wm

    meshes = gltf.get('meshes', [])
    for idx, nd in enumerate(nodes):
        if 'mesh' not in nd:
            continue
        wm = get_world_mat(idx)
        mesh = meshes[nd['mesh']]
        for prim in mesh.get('primitives', []):
            if 'indices' in prim:
                tris += accessors[prim['indices']]['count'] // 3
            else:
                pos_idx = prim['attributes']['POSITION']
                tris += accessors[pos_idx]['count'] // 3
            pos_acc = accessors[prim['attributes']['POSITION']]
            if 'min' in pos_acc and 'max' in pos_acc:
                bmin = pos_acc['min']
                bmax = pos_acc['max']
                for cx in (bmin[0], bmax[0]):
                    for cy in (bmin[1], bmax[1]):
                        for cz in (bmin[2], bmax[2]):
                            wp = wm @ Vector((cx, cy, cz))
                            for k in range(3):
                                if wp[k] < gmin[k]:
                                    gmin[k] = wp[k]
                                if wp[k] > gmax[k]:
                                    gmax[k] = wp[k]

    size = [gmax[k] - gmin[k] for k in range(3)]
    center = [(gmax[k] + gmin[k]) * 0.5 for k in range(3)]
    node_names = [n.get('name', '?') for n in nodes]
    mat_names = [m.get('name', '?') for m in gltf.get('materials', [])]
    size_kb = os.path.getsize(filepath) / 1024.0

    return {
        'file': os.path.basename(filepath),
        'tris': tris,
        'size_kb': size_kb,
        'gltf_size_xyz': tuple(round(v, 3) for v in size),
        'gltf_center_xyz': tuple(round(v, 3) for v in center),
        'blender_lwh': (round(size[2], 3), round(size[0], 3), round(size[1], 3)),
        'nodes': node_names,
        'materials': mat_names,
        'bad_exts': bad_exts,
        'exts': sorted(exts),
    }


def render_preview(preview_path, width=512, height=512):
    """Render current scene from behind-and-above (~25 deg down) under dim cyan underwater light."""
    os.makedirs(os.path.dirname(preview_path), exist_ok=True)
    mn, mx, sz, ctr = scene_bbox()
    diag = max(sz.length, 0.5)

    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = preview_path

    # ACES-like filmic tone mapping
    scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.35

    # Dark underwater world background
    world = scene.world
    if world is None:
        world = bpy.data.worlds.new('PreviewWorld')
        scene.world = world
    if not world.use_nodes:
        world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    if bg:
        bg.inputs['Color'].default_value = hex_to_linear('#061A2E')
        bg.inputs['Strength'].default_value = 0.65

    # Camera: behind (-Y) and above (+Z) looking toward +Y (~25 deg down), slight 15 deg off-center so silhouette + side detail read
    cam_data = bpy.data.cameras.new('PreviewCam')
    cam_data.lens = 42.0
    cam_obj = bpy.data.objects.new('PreviewCam', cam_data)
    scene.collection.objects.link(cam_obj)

    dist = diag * 1.45
    elev = math.radians(24.0)
    azim = math.radians(18.0)  # slight offset from pure rear so 3D form reads cleanly
    cam_dir = Vector((math.sin(azim) * math.cos(elev), -math.cos(azim) * math.cos(elev), math.sin(elev)))
    cam_obj.location = ctr + cam_dir * dist
    direction = (ctr - cam_obj.location).normalized()
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam_obj

    # Cool cyan directional light (from top-front-right)
    sun_data = bpy.data.lights.new('CyanDir', type='SUN')
    sun_data.color = (0.68, 0.93, 1.0)
    sun_data.energy = 2.6
    sun_obj = bpy.data.objects.new('CyanDir', sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Euler((math.radians(48), math.radians(18), math.radians(-30)), 'XYZ')

    # Soft turtle-proximity point light (cool-aqua fill from behind/above)
    pt_data = bpy.data.lights.new('TurtleFill', type='POINT')
    pt_data.color = (0.55, 0.87, 1.0)
    pt_data.energy = 120.0 * (diag * 0.5)
    pt_obj = bpy.data.objects.new('TurtleFill', pt_data)
    scene.collection.objects.link(pt_obj)
    pt_obj.location = ctr + Vector((-diag * 0.45, -diag * 0.65, diag * 0.4))

    bpy.ops.render.render(write_still=True)

    # Clean up preview camera and lights immediately
    for o in (cam_obj, sun_obj, pt_obj):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.cameras.remove(cam_data)
    bpy.data.lights.remove(sun_data)
    bpy.data.lights.remove(pt_data)
