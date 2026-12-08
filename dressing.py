"""Phase 2 tunnel dressing kit: small reusable tileable props (<800 tris each)."""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
import utils


def _build_crystal_cluster(export_dir, preview_dir):
    rng = random.Random(5101)
    utils.clean_scene()

    mat_rock = utils.make_material('Mat_Crystal_Base', '#1B2C4C', roughness=0.82)
    mat_cyan = utils.make_material('Mat_Crystal_Cyan', '#4EF0FF', roughness=0.18, emissive_hex='#4EF0FF', emissive_scale=1.0)
    mat_purp = utils.make_material('Mat_Crystal_Purple', '#B67EFF', roughness=0.18, emissive_hex='#B67EFF', emissive_scale=1.0)

    bm = bmesh.new()
    # Rock mound base
    res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.45)
    for v in res['verts']:
        v.co.z = max(0.0, v.co.z * 0.55)
        v.co.x *= 1.15
        v.co.y *= 1.05
        for f in v.link_faces:
            f.material_index = 0

    # 6 faceted hexagonal crystal shards radiating upward
    shard_specs = [
        (0.0, 0.0, 0.12, 1.35, 0.08, 0.05, 1),
        (-0.22, 0.14, 0.09, 0.95, 0.42, 0.25, 2),
        (0.24, -0.10, 0.09, 1.02, -0.38, -0.20, 1),
        (0.15, 0.22, 0.075, 0.78, -0.25, 0.45, 2),
        (-0.18, -0.20, 0.075, 0.82, 0.30, -0.40, 1),
        (0.02, -0.26, 0.065, 0.65, 0.10, -0.55, 2),
    ]
    for sx, sy, rad, h, rx, ry, m_idx in shard_specs:
        segs = 6
        rot = Matrix.Rotation(rx, 4, 'Y') @ Matrix.Rotation(ry, 4, 'X')
        base_r = []
        mid_r = []
        for s in range(segs):
            a = s / segs * math.tau
            p_b = rot @ Vector((math.cos(a) * rad, math.sin(a) * rad, 0.0)) + Vector((sx, sy, 0.05))
            p_m = rot @ Vector((math.cos(a) * rad * 0.78, math.sin(a) * rad * 0.78, h * 0.76)) + Vector((sx, sy, 0.05))
            base_r.append(bm.verts.new(p_b))
            mid_r.append(bm.verts.new(p_m))
        tip = bm.verts.new((rot @ Vector((0.0, 0.0, h))) + Vector((sx, sy, 0.05)))
        for s in range(segs):
            sn = (s + 1) % segs
            f1 = bm.faces.new((base_r[s], base_r[sn], mid_r[sn], mid_r[s]))
            f2 = bm.faces.new((mid_r[s], mid_r[sn], tip))
            f1.material_index = m_idx
            f2.material_index = m_idx
        f_b = bm.faces.new(list(reversed(base_r)))
        f_b.material_index = m_idx

    obj = utils.create_mesh_object('Crystal_Cluster', bm)
    obj.data.materials.append(mat_rock)
    obj.data.materials.append(mat_cyan)
    obj.data.materials.append(mat_purp)
    utils.shade_polygons(obj, smooth=False)
    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/crystal_cluster.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/crystal_cluster.png')
    return utils.inspect_glb(out_path)


def _build_lava_vent(export_dir, preview_dir):
    rng = random.Random(5102)
    utils.clean_scene()

    mat_rock = utils.make_material('Mat_Vent_Basalt', '#26171B', roughness=0.88)
    mat_lava = utils.make_material('Mat_Vent_Lava', '#FF6B22', roughness=0.25, emissive_hex='#FF6B22', emissive_scale=1.0)

    bm = bmesh.new()
    segs = 10
    levels = 6
    rings = []
    for lv in range(levels + 1):
        t = lv / levels
        z = t * 1.65
        r_base = 0.85 * (1.0 - 0.52 * t)
        if lv == levels - 1:
            r_base *= 1.06
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            r = r_base + rng.uniform(-0.04, 0.04)
            rv.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        rings.append(rv)

    for lv in range(levels):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[lv][s], rings[lv][sn], rings[lv + 1][sn], rings[lv + 1][s]))
            f.material_index = 0

    # Inner glowing crater rim & core
    rim_in = []
    for s in range(segs):
        a = s / segs * math.tau
        rim_in.append(bm.verts.new((math.cos(a) * 0.28, math.sin(a) * 0.28, 1.48)))
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((rings[-1][s], rings[-1][sn], rim_in[sn], rim_in[s]))
        f.material_index = 1
    f_core = bm.faces.new(rim_in)
    f_core.material_index = 1
    f_bot = bm.faces.new(list(reversed(rings[0])))
    f_bot.material_index = 0

    # 3 vertical glowing magma cracks on chimney flanks
    for k in range(3):
        ang = k * math.tau / 3.0 + 0.5
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res['verts']:
            v.co.x *= 0.08
            v.co.y *= 0.10
            v.co.z *= 0.65
            v.co += Vector((math.cos(ang) * 0.54, math.sin(ang) * 0.54, 0.72))
            for f in v.link_faces:
                f.material_index = 1

    obj = utils.create_mesh_object('Lava_Vent', bm)
    obj.data.materials.append(mat_rock)
    obj.data.materials.append(mat_lava)
    utils.shade_polygons(obj, smooth=False)
    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/lava_vent.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/lava_vent.png')
    return utils.inspect_glb(out_path)


def _build_coral_branch(export_dir, preview_dir):
    utils.clean_scene()
    mat_coral = utils.make_material('Mat_Coral_Branch', '#FF7A66', roughness=0.58)
    mat_tip = utils.make_material('Mat_Coral_Tip', '#FFB866', roughness=0.45, emissive_hex='#FF7A66', emissive_scale=0.35)

    bm = bmesh.new()

    def add_limb(p0, p1, r0, r1, mat_idx=0):
        tang = (p1 - p0).normalized()
        ref = Vector((0, 1, 0)) if abs(tang.y) < 0.9 else Vector((1, 0, 0))
        u = tang.cross(ref).normalized()
        v = tang.cross(u).normalized()
        segs = 6
        ring0 = [bm.verts.new(p0 + (u * math.cos(s / segs * math.tau) + v * math.sin(s / segs * math.tau)) * r0) for s in range(segs)]
        ring1 = [bm.verts.new(p1 + (u * math.cos(s / segs * math.tau) + v * math.sin(s / segs * math.tau)) * r1) for s in range(segs)]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((ring0[s], ring0[sn], ring1[sn], ring1[s]))
            f.material_index = mat_idx
        f_b = bm.faces.new(list(reversed(ring0)))
        f_t = bm.faces.new(ring1)
        f_b.material_index = mat_idx
        f_t.material_index = mat_idx

    # Stylized branching coral tree
    limbs = [
        (Vector((0, 0, 0)), Vector((0, 0, 0.55)), 0.16, 0.12, 0),
        (Vector((0, 0, 0.52)), Vector((-0.36, 0.12, 1.05)), 0.11, 0.08, 0),
        (Vector((0, 0, 0.52)), Vector((0.34, -0.10, 1.00)), 0.11, 0.08, 0),
        (Vector((-0.35, 0.11, 1.02)), Vector((-0.56, 0.20, 1.45)), 0.075, 0.055, 1),
        (Vector((-0.35, 0.11, 1.02)), Vector((-0.18, -0.05, 1.48)), 0.075, 0.055, 1),
        (Vector((0.33, -0.09, 0.98)), Vector((0.55, -0.18, 1.42)), 0.075, 0.055, 1),
        (Vector((0.33, -0.09, 0.98)), Vector((0.16, 0.15, 1.44)), 0.075, 0.055, 1),
    ]
    for p0, p1, r0, r1, mi in limbs:
        add_limb(p0, p1, r0, r1, mi)
        if mi == 1:
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r1 * 1.15)
            for v in res['verts']:
                v.co += p1
                for f in v.link_faces:
                    f.material_index = 1

    obj = utils.create_mesh_object('Coral_Branch', bm)
    obj.data.materials.append(mat_coral)
    obj.data.materials.append(mat_tip)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/coral_branch.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/coral_branch.png')
    return utils.inspect_glb(out_path)


def _build_kelp_strand(export_dir, preview_dir):
    utils.clean_scene()
    mat_stalk = utils.make_material('Mat_Kelp_Stalk', '#1D4D3E', roughness=0.65)
    mat_leaf = utils.make_material('Mat_Kelp_Leaf', '#4EA854', roughness=0.52, backface_culling=False)

    bm = bmesh.new()
    steps = 10
    segs = 5
    rings = []
    centers = []
    for i in range(steps + 1):
        t = i / steps
        z = t * 3.2
        cx = math.sin(t * 4.5) * 0.18
        cy = math.cos(t * 3.8) * 0.12
        centers.append(Vector((cx, cy, z)))
        rad = 0.08 * (1.0 - 0.5 * t)
        rings.append([bm.verts.new((cx + math.cos(s / segs * math.tau) * rad, cy + math.sin(s / segs * math.tau) * rad, z)) for s in range(segs)])

    for i in range(steps):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.material_index = 0
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    bm.faces.new(rings[-1]).material_index = 0

    # Alternating wavy kelp blades along stalk
    for i in range(2, steps):
        side = 1.0 if i % 2 == 0 else -1.0
        base = centers[i]
        v0 = bm.verts.new(base)
        v1 = bm.verts.new(base + Vector((side * 0.25, 0.06, 0.16)))
        v2 = bm.verts.new(base + Vector((side * 0.48, -0.05, 0.28)))
        v3 = bm.verts.new(base + Vector((side * 0.20, -0.04, 0.02)))
        f1 = bm.faces.new((v0, v1, v2, v3))
        f1.material_index = 1

    obj = utils.create_mesh_object('Kelp_Strand', bm)
    obj.data.materials.append(mat_stalk)
    obj.data.materials.append(mat_leaf)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/kelp_strand.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/kelp_strand.png')
    return utils.inspect_glb(out_path)


def _build_wreck_rib(export_dir, preview_dir):
    utils.clean_scene()
    mat_rust = utils.make_material('Mat_Wreck_Rust', '#362B22', roughness=0.72, metallic=0.45)
    mat_barnacle = utils.make_material('Mat_Wreck_Barnacle', '#8CE8D0', roughness=0.35, emissive_hex='#8CE8D0', emissive_scale=0.85)

    bm = bmesh.new()
    # Curved ship hull rib beam spanning ~2.4 units in Z
    steps = 10
    rings = []
    for i in range(steps + 1):
        t = i / steps
        ang = -0.7 + t * 1.4
        px = (1.0 - math.cos(ang)) * 1.4
        pz = math.sin(ang) * 1.6
        # Rectangular I-beam cross section
        w, d = 0.14, 0.18
        pts = [
            Vector((px - w, -d, pz)),
            Vector((px + w, -d, pz)),
            Vector((px + w, d, pz)),
            Vector((px - w, d, pz)),
        ]
        rings.append([bm.verts.new(p) for p in pts])

    for i in range(steps):
        for s in range(4):
            sn = (s + 1) % 4
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.material_index = 0
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    bm.faces.new(rings[-1]).material_index = 0

    # Glowing barnacle clusters along hull rib
    for t_b, off_y in ((0.22, -0.18), (0.52, 0.18), (0.78, -0.15)):
        ang = -0.7 + t_b * 1.4
        px = (1.0 - math.cos(ang)) * 1.4
        pz = math.sin(ang) * 1.6
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.09)
        for v in res['verts']:
            v.co += Vector((px, off_y, pz))
            for f in v.link_faces:
                f.material_index = 1

    obj = utils.create_mesh_object('Wreck_Rib', bm)
    obj.data.materials.append(mat_rust)
    obj.data.materials.append(mat_barnacle)
    utils.shade_polygons(obj, smooth=False)
    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/wreck_rib.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/wreck_rib.png')
    return utils.inspect_glb(out_path)


def _build_rock_stalactite(export_dir, preview_dir):
    rng = random.Random(5106)
    utils.clean_scene()
    mat_rock = utils.make_material('Mat_Stalactite_Rock', '#1B2C4C', roughness=0.86)

    bm = bmesh.new()
    segs = 7
    levels = 5
    rings = []
    for lv in range(levels):
        t = lv / levels  # 0 top base -> 1 near tip
        z = 0.95 - t * 1.80
        r_base = 0.48 * (1.0 - t * 0.86)
        rv = []
        for s in range(segs):
            a = s / segs * math.tau + lv * 0.18
            r = r_base + rng.uniform(-0.04, 0.04) * (1.0 - t)
            rv.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        rings.append(rv)

    tip = bm.verts.new((0.0, 0.0, -0.95))
    bm.faces.new(rings[0])
    for lv in range(levels - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[lv][s], rings[lv + 1][s], rings[lv + 1][sn], rings[lv][sn]))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((rings[-1][s], tip, rings[-1][sn]))

    obj = utils.create_mesh_object('Rock_Stalactite', bm, material=mat_rock)
    utils.shade_polygons(obj, smooth=False)
    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/rock_stalactite.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/rock_stalactite.png')
    return utils.inspect_glb(out_path)


def build(export_dir, preview_dir=None):
    """Build and export all 6 Phase 2 tunnel dressing props."""
    return [
        _build_crystal_cluster(export_dir, preview_dir),
        _build_lava_vent(export_dir, preview_dir),
        _build_coral_branch(export_dir, preview_dir),
        _build_kelp_strand(export_dir, preview_dir),
        _build_wreck_rib(export_dir, preview_dir),
        _build_rock_stalactite(export_dir, preview_dir),
    ]
