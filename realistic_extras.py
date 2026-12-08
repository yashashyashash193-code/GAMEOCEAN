"""Realistic extra assets: 8 new trash hazards, 3 sea-life/ally assets, 4 biome tunnel props."""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
import utils


def _add_tube(bm, pts, radii, segs=6, cap_start=True, cap_end=True, mat_idx=0):
    """Sweep a closed polygonal tube along 3D points."""
    rings = []
    n = len(pts)
    for i in range(n):
        p = pts[i]
        if i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[i + 1] - pts[i - 1]).normalized()
        if tang.length < 1e-6:
            tang = Vector((0, 0, 1))
        ref = Vector((0, 1, 0)) if abs(tang.y) < 0.9 else Vector((1, 0, 0))
        u_dir = tang.cross(ref).normalized()
        v_dir = tang.cross(u_dir).normalized()
        r = radii[i]
        rings.append([
            bm.verts.new(p + (u_dir * math.cos(s / segs * math.tau) + v_dir * math.sin(s / segs * math.tau)) * r)
            for s in range(segs)
        ])
    for i in range(n - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s])).material_index = mat_idx
    if cap_start:
        bm.faces.new(list(reversed(rings[0]))).material_index = mat_idx
    if cap_end:
        bm.faces.new(rings[-1]).material_index = mat_idx


# =====================================================================
# 1. cup_plastic.glb — Clear iced-coffee cup with dome lid, sleeve & straw
# =====================================================================
def _build_cup_plastic(export_dir, preview_dir):
    utils.clean_scene()
    mat_cup = utils.make_material('Mat_Cup_Clear', '#C8E6F5', roughness=0.14, alpha=0.72, backface_culling=False)
    mat_sleeve = utils.make_material('Mat_Cup_Sleeve', '#C49A6C', roughness=0.78)
    mat_straw = utils.make_material('Mat_Cup_Straw', '#2EB872', roughness=0.30)

    # Cup + dome lid
    bm = bmesh.new()
    segs = 20
    prof = [
        (-0.55, 0.25), (-0.52, 0.27), (-0.15, 0.34), (0.28, 0.40),
        (0.32, 0.43), (0.35, 0.43), (0.37, 0.40),
        (0.55, 0.30), (0.64, 0.14), (0.65, 0.06),
    ]
    rings = []
    for z, r_base in prof:
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            r = r_base
            if -0.25 < z < 0.28:
                dent = math.exp(-((z - 0.04) ** 2) * 24.0) * (max(0.0, math.cos(a - 0.5)) ** 3)
                r *= 1.0 - 0.22 * dent
            rv.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        rings.append(rv)
    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    cup = utils.create_mesh_object('Cup_Body', bm, material=mat_cup)
    utils.shade_polygons(cup, smooth=True)

    # Corrugated sleeve around middle
    sbm = bmesh.new()
    sr0, sr1 = [], []
    for s in range(segs):
        a = s / segs * math.tau
        dent0 = math.exp(-((-0.14 - 0.04) ** 2) * 24.0) * (max(0.0, math.cos(a - 0.5)) ** 3)
        dent1 = math.exp(-((0.18 - 0.04) ** 2) * 24.0) * (max(0.0, math.cos(a - 0.5)) ** 3)
        r0 = 0.348 * (1.0 - 0.20 * dent0)
        r1 = 0.392 * (1.0 - 0.20 * dent1)
        sr0.append(sbm.verts.new((math.cos(a) * r0, math.sin(a) * r0, -0.14)))
        sr1.append(sbm.verts.new((math.cos(a) * r1, math.sin(a) * r1, 0.18)))
    for s in range(segs):
        sn = (s + 1) % segs
        sbm.faces.new((sr0[s], sr0[sn], sr1[sn], sr1[s]))
    sleeve = utils.create_mesh_object('Cup_Sleeve', sbm, material=mat_sleeve)
    utils.shade_polygons(sleeve, smooth=True)
    sleeve.parent = cup

    # Angled straw poking out
    stbm = bmesh.new()
    _add_tube(stbm, [Vector((0.0, 0.0, -0.25)), Vector((0.08, -0.04, 0.65)), Vector((0.28, -0.10, 1.05))], [0.032, 0.032, 0.032], segs=8)
    straw = utils.create_mesh_object('Cup_Straw', stbm, material=mat_straw)
    utils.shade_polygons(straw, smooth=True)
    straw.parent = cup

    utils.recenter_scene_at_origin(shift_z=True)
    out = f'{export_dir}/cup_plastic.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/cup_plastic.png')
    return utils.inspect_glb(out)


# =====================================================================
# 2. tire.glb — Discarded car tire with sculpted tread & sea barnacles
# =====================================================================
def _build_tire(export_dir, preview_dir):
    utils.clean_scene()
    sz = 128
    rgba = [0.0] * (sz * sz * 4)
    heights = [0.0] * (sz * sz)
    for y in range(sz):
        v = y / sz
        for x in range(sz):
            u = x / sz
            tread = 1.0 if (int(u * 18) + int(v * 6)) % 2 == 0 else 0.35
            idx = (y * sz + x) * 4
            k = 0.82 + 0.25 * tread
            rgba[idx], rgba[idx + 1], rgba[idx + 2], rgba[idx + 3] = 0.11 * k, 0.12 * k, 0.14 * k, 1.0
            heights[y * sz + x] = tread
    col = utils.make_image_rgba('Tire_Col', sz, sz, rgba)
    norm = utils.make_normal_from_height('Tire_Norm', sz, sz, heights, strength=2.6)

    mat_rubber = utils.make_material('Mat_Tire_Rubber', '#1E2024', roughness=0.78, color_image=col, normal_image=norm, normal_strength=0.95)
    mat_barn = utils.make_material('Mat_Tire_Barnacle', '#CBD4C2', roughness=0.72)

    bm = bmesh.new()
    maj_segs = 24
    min_segs = 10
    r_maj = 0.56
    r_min = 0.24
    rings = []
    for i in range(maj_segs):
        a = i / maj_segs * math.tau
        ca, sa = math.cos(a), math.sin(a)
        ctr = Vector((ca * r_maj, 0.0, sa * r_maj))
        rad_dir = Vector((ca, 0.0, sa))
        y_dir = Vector((0.0, 1.0, 0.0))
        sec = []
        for j in range(min_segs):
            b = j / min_segs * math.tau
            # Squared tire profile + tread notches on outer circumference
            cb, sb = math.cos(b), math.sin(b)
            tread_bump = 0.03 * (1.0 if (i % 2 == 0 and cb > 0.4) else 0.0)
            pt = ctr + rad_dir * (cb * (r_min + tread_bump)) + y_dir * (sb * r_min * 1.18)
            sec.append(bm.verts.new(pt))
        rings.append(sec)
    for i in range(maj_segs):
        inext = (i + 1) % maj_segs
        for j in range(min_segs):
            jn = (j + 1) % min_segs
            bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jn], rings[i][jn])).material_index = 0

    # Sea barnacle clusters clinging to tread
    for ang, bx in ((0.6, 0.16), (2.2, -0.18), (4.1, 0.12)):
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.075)
        for v in res['verts']:
            v.co += Vector((math.cos(ang) * 0.78, bx, math.sin(ang) * 0.78))
            for f in v.link_faces:
                f.material_index = 1

    obj = utils.create_mesh_object('Tire', bm)
    obj.data.materials.append(mat_rubber)
    obj.data.materials.append(mat_barn)
    utils.ensure_uvs(obj, mode='CYLINDER', scale=1.5)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/tire.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/tire.png')
    return utils.inspect_glb(out)


# =====================================================================
# 3. barrel_toxic.glb — Dented rusted 55-gallon chemical/oil drum
# =====================================================================
def _build_barrel(export_dir, preview_dir):
    utils.clean_scene()
    sz = 128
    rgba = [0.0] * (sz * sz * 4)
    heights = [0.0] * (sz * sz)
    for y in range(sz):
        v = y / sz
        for x in range(sz):
            u = x / sz
            rust = 0.5 + 0.5 * math.sin(u * 27.0 + v * 19.0) * math.cos(v * 33.0 - u * 11.0)
            idx = (y * sz + x) * 4
            if 0.42 < v < 0.58:
                # Yellow hazard stripe
                r, g, b = 0.88 * (0.85 + 0.15 * rust), 0.70 * (0.85 + 0.15 * rust), 0.14
            else:
                # Weathered steel + rust patches
                r = 0.24 + 0.42 * (rust ** 2)
                g = 0.26 + 0.18 * (rust ** 2)
                b = 0.28 + 0.06 * (rust ** 2)
            rgba[idx], rgba[idx + 1], rgba[idx + 2], rgba[idx + 3] = r, g, b, 1.0
            heights[y * sz + x] = rust
    col = utils.make_image_rgba('Barrel_Col', sz, sz, rgba)
    norm = utils.make_normal_from_height('Barrel_Norm', sz, sz, heights, strength=2.0)

    mat_drum = utils.make_material('Mat_Barrel_Steel', '#5C483E', roughness=0.58, metallic=0.62, color_image=col, normal_image=norm, normal_strength=0.8)
    mat_rim = utils.make_material('Mat_Barrel_Rim', '#3E4248', roughness=0.45, metallic=0.75)

    bm = bmesh.new()
    segs = 20
    prof = [
        (-0.68, 0.44, 1), (-0.65, 0.45, 1), (-0.62, 0.43, 0),
        (-0.24, 0.43, 0), (-0.21, 0.46, 1), (-0.18, 0.43, 0),
        (0.18, 0.43, 0), (0.21, 0.46, 1), (0.24, 0.43, 0),
        (0.62, 0.43, 0), (0.65, 0.45, 1), (0.68, 0.44, 1),
    ]
    rings = []
    for z, r_base, _ in prof:
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            dent = math.exp(-((z - 0.05) ** 2) * 14.0) * (max(0.0, math.cos(a - 0.8)) ** 3)
            r = r_base * (1.0 - 0.16 * dent)
            rv.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        rings.append(rv)
    for i in range(len(rings) - 1):
        mi = prof[i][2]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s])).material_index = mi
    bm.faces.new(list(reversed(rings[0]))).material_index = 1
    bm.faces.new(rings[-1]).material_index = 1

    obj = utils.create_mesh_object('Barrel_Drum', bm)
    obj.data.materials.append(mat_drum)
    obj.data.materials.append(mat_rim)
    utils.ensure_uvs(obj, mode='CYLINDER', scale=0.75)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/barrel_toxic.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/barrel_toxic.png')
    return utils.inspect_glb(out)


# =====================================================================
# 4. foam_box.glb — Cracked expanded-polystyrene takeaway container
# =====================================================================
def _build_foam_box(export_dir, preview_dir):
    utils.clean_scene()
    sz = 128
    heights = [0.0] * (sz * sz)
    for y in range(sz):
        for x in range(sz):
            u, v = x / sz * 22.0, y / sz * 22.0
            du = (u % 1.0) - 0.5
            dv = (v % 1.0) - 0.5
            heights[y * sz + x] = max(0.0, 1.0 - math.hypot(du, dv) * 2.0)
    norm = utils.make_normal_from_height('Foam_Norm', sz, sz, heights, strength=1.8)
    mat_foam = utils.make_material('Mat_Foam_White', '#E8EEF2', roughness=0.82, normal_image=norm, normal_strength=0.65)

    bm = bmesh.new()
    # Bottom tray (tapered clamshell box)
    res1 = bmesh.ops.create_cube(bm, size=1.0)
    for v in res1['verts']:
        taper = 1.0 if v.co.z > 0 else 0.84
        v.co.x *= 0.92 * taper
        v.co.y *= 0.72 * taper
        v.co.z = v.co.z * 0.24 - 0.10
        # Broken jagged corner
        if v.co.x > 0.35 and v.co.y > 0.20 and v.co.z > -0.05:
            v.co.x -= 0.14
            v.co.z -= 0.08

    # Hinged top lid half-ajar
    res2 = bmesh.ops.create_cube(bm, size=1.0)
    rot = Matrix.Rotation(math.radians(-38), 4, 'X')
    for v in res2['verts']:
        taper = 0.86 if v.co.z > 0 else 1.0
        v.co.x *= 0.94 * taper
        v.co.y = (v.co.y - 0.5) * 0.74 * taper
        v.co.z *= 0.14
        v.co = rot @ v.co + Vector((0.0, 0.36, 0.08))

    obj = utils.create_mesh_object('Foam_Box', bm, material=mat_foam)
    utils.ensure_uvs(obj, mode='BOX', scale=1.2)
    utils.shade_polygons(obj, smooth=False)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/foam_box.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/foam_box.png')
    return utils.inspect_glb(out)


# =====================================================================
# 5. mask_medical.glb — Pleated surgical face mask with ear loops
# =====================================================================
def _build_mask_medical(export_dir, preview_dir):
    utils.clean_scene()
    mat_cloth = utils.make_material('Mat_Mask_Blue', '#58A8E8', roughness=0.78, backface_culling=False)
    mat_strap = utils.make_material('Mat_Mask_Strap', '#EAEFF5', roughness=0.65)

    bm = bmesh.new()
    nx, nz = 12, 10
    grid = []
    for iz in range(nz + 1):
        vz = (iz / nz) * 2.0 - 1.0  # -1..+1
        row = []
        for ix in range(nx + 1):
            vx = (ix / nx) * 2.0 - 1.0
            # Pleated ridges + organic billow in current
            pleat = 0.045 * math.sin(vz * math.pi * 3.0)
            billow = 0.16 * math.cos(vx * 1.1) + 0.06 * math.sin(vx * 2.5 + vz * 1.5)
            row.append(bm.verts.new((vx * 0.56, billow + pleat, vz * 0.36)))
        grid.append(row)
    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new((grid[iz][ix], grid[iz][ix + 1], grid[iz + 1][ix + 1], grid[iz + 1][ix])).material_index = 0

    # Elastic ear loops on left & right
    for side in (-1.0, 1.0):
        pts = []
        for k in range(10):
            t = k / 9.0
            ang = -math.pi * 0.5 + t * math.pi
            px = side * (0.55 + 0.30 * math.cos(ang))
            py = 0.06 * math.sin(t * math.pi)
            pz = math.sin(ang) * 0.30
            pts.append(Vector((px, py, pz)))
        _add_tube(bm, pts, [0.016] * len(pts), segs=5, mat_idx=1)

    # Nose bridge white strip along top
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res['verts']:
        v.co.x *= 0.60
        v.co.y = v.co.y * 0.025 + 0.12
        v.co.z = v.co.z * 0.04 + 0.35
        for f in v.link_faces:
            f.material_index = 1

    obj = utils.create_mesh_object('Mask_Medical', bm)
    obj.data.materials.append(mat_cloth)
    obj.data.materials.append(mat_strap)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/mask_medical.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/mask_medical.png')
    return utils.inspect_glb(out)


# =====================================================================
# 6. straw_bundle.glb — Tangled bundle of bent striped drinking straws
# =====================================================================
def _build_straw_bundle(export_dir, preview_dir):
    utils.clean_scene()
    mats = [
        utils.make_material('Mat_Straw_Red', '#E84242', roughness=0.25),
        utils.make_material('Mat_Straw_Yellow', '#F2C838', roughness=0.25),
        utils.make_material('Mat_Straw_Blue', '#389CF0', roughness=0.25),
        utils.make_material('Mat_Straw_Green', '#42D07A', roughness=0.25),
    ]
    bm = bmesh.new()
    specs = [
        (0, Vector((-0.25, -0.05, -0.55)), Vector((0.12, 0.04, 0.25)), Vector((0.45, 0.18, 0.45))),
        (1, Vector((0.22, 0.08, -0.52)), Vector((-0.08, -0.05, 0.28)), Vector((-0.42, -0.12, 0.50))),
        (2, Vector((-0.05, 0.18, -0.58)), Vector((0.02, -0.06, 0.20)), Vector((0.15, -0.38, 0.48))),
        (3, Vector((0.08, -0.20, -0.48)), Vector((-0.10, 0.08, 0.24)), Vector((-0.36, 0.30, 0.42))),
        (0, Vector((-0.34, 0.12, -0.20)), Vector((0.04, 0.0, 0.15)), Vector((0.35, -0.10, 0.35))),
    ]
    for mi, p0, p1, p2 in specs:
        pts = [p0, p0.lerp(p1, 0.5), p1, p1 + (p2 - p1) * 0.15, p2]
        rads = [0.036, 0.036, 0.044, 0.044, 0.036]
        _add_tube(bm, pts, rads, segs=7, mat_idx=mi)

    obj = utils.create_mesh_object('Straw_Bundle', bm)
    for m in mats:
        obj.data.materials.append(m)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/straw_bundle.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/straw_bundle.png')
    return utils.inspect_glb(out)


# =====================================================================
# 7. jug_detergent.glb — Crushed HDPE laundry detergent jug with handle
# =====================================================================
def _build_jug_detergent(export_dir, preview_dir):
    utils.clean_scene()
    mat_jug = utils.make_material('Mat_Jug_Yellow', '#E8B828', roughness=0.38)
    mat_cap = utils.make_material('Mat_Jug_Cap', '#D93232', roughness=0.35)
    mat_label = utils.make_material('Mat_Jug_Label', '#2A78D8', roughness=0.45)

    bm = bmesh.new()
    segs = 18
    prof = [(-0.62, 0.34), (-0.56, 0.38), (0.05, 0.36), (0.38, 0.28), (0.50, 0.14), (0.55, 0.14)]
    rings = []
    for z, rb in prof:
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            dent = math.exp(-((z + 0.05) ** 2) * 18.0) * (max(0.0, math.cos(a + 0.6)) ** 3)
            rx = rb * 1.15 * (1.0 - 0.22 * dent)
            ry = rb * 0.78 * (1.0 - 0.22 * dent)
            rv.append(bm.verts.new((math.cos(a) * rx, math.sin(a) * ry, z)))
        rings.append(rv)
    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s])).material_index = 0
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    bm.faces.new(rings[-1]).material_index = 0

    # Molded side handle loop
    _add_tube(bm, [
        Vector((0.28, 0.0, 0.32)), Vector((0.50, 0.0, 0.22)),
        Vector((0.52, 0.0, -0.15)), Vector((0.34, 0.0, -0.28)),
    ], [0.065, 0.06, 0.06, 0.065], segs=6, mat_idx=0)

    # Red screw cap
    res_c = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14, radius1=0.155, radius2=0.145, depth=0.18)
    for v in res_c['verts']:
        v.co.z += 0.62
        for f in v.link_faces:
            f.material_index = 1

    # Front label patch
    res_l = bmesh.ops.create_cube(bm, size=1.0)
    for v in res_l['verts']:
        v.co.x *= 0.42
        v.co.y = v.co.y * 0.04 - 0.28
        v.co.z = v.co.z * 0.48 - 0.10
        for f in v.link_faces:
            f.material_index = 2

    obj = utils.create_mesh_object('Jug_Detergent', bm)
    obj.data.materials.append(mat_jug)
    obj.data.materials.append(mat_cap)
    obj.data.materials.append(mat_label)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/jug_detergent.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/jug_detergent.png')
    return utils.inspect_glb(out)


# =====================================================================
# 8. buoy_broken.glb — Cracked weathered marine mooring buoy
# =====================================================================
def _build_buoy_broken(export_dir, preview_dir):
    utils.clean_scene()
    mat_orange = utils.make_material('Mat_Buoy_Orange', '#E05528', roughness=0.52)
    mat_white = utils.make_material('Mat_Buoy_White', '#DCE2E8', roughness=0.55)
    mat_iron = utils.make_material('Mat_Buoy_Iron', '#423832', roughness=0.68, metallic=0.65)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=18, v_segments=14, radius=0.48)
    for v in bm.verts:
        v.co.z *= 1.25
        # Crushed crack dent on top-right
        if v.co.x > 0.15 and v.co.z > 0.15:
            v.co *= 0.78
    for f in bm.faces:
        c = f.calc_center_median()
        f.material_index = 1 if abs(c.z) < 0.16 else 0

    # Rusted iron eye ring on top
    res_r = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=0.11, radius2=0.09, depth=0.16)
    for v in res_r['verts']:
        v.co.z += 0.64
        for f in v.link_faces:
            f.material_index = 2

    obj = utils.create_mesh_object('Buoy_Broken', bm)
    obj.data.materials.append(mat_orange)
    obj.data.materials.append(mat_white)
    obj.data.materials.append(mat_iron)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/buoy_broken.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/buoy_broken.png')
    return utils.inspect_glb(out)


# =====================================================================
# 9. jelly_amber.glb — Bonus bioluminescent golden sea-nettle jellyfish
# =====================================================================
def _build_jelly_amber(export_dir, preview_dir):
    rng = random.Random(6201)
    utils.clean_scene()
    mat_bell = utils.make_material('Mat_Jelly_Amber_Bell', '#FFB044', roughness=0.18, alpha=0.76, emissive_hex='#FF9A22', emissive_scale=0.65, backface_culling=False)
    mat_core = utils.make_material('Mat_Jelly_Amber_Core', '#FF5522', roughness=0.25, alpha=0.92, emissive_hex='#FF6A22', emissive_scale=1.0)
    mat_tent = utils.make_material('Mat_Jelly_Amber_Tent', '#FFE4B0', roughness=0.28, alpha=0.68, emissive_hex='#FFC466', emissive_scale=0.45, backface_culling=False)

    # Bell centered at (0,0,0)
    bm = bmesh.new()
    segs, rings = 26, 9
    top_v = bm.verts.new((0, 0, 0.50))
    rv_all = []
    for r in range(1, rings + 1):
        u = r / rings
        th = u * math.pi * 0.56
        rad = math.sin(th) * 0.72
        z = math.cos(th) * 0.50 - 0.03
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            sc = 0.04 * (u ** 3) * math.cos(a * 12.0)
            rv.append(bm.verts.new((math.cos(a) * (rad + sc * 0.3), math.sin(a) * (rad + sc * 0.3), z + sc)))
        rv_all.append(rv)
    for s in range(segs):
        bm.faces.new((top_v, rv_all[0][s], rv_all[0][(s + 1) % segs]))
    for r in range(rings - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rv_all[r][s], rv_all[r + 1][s], rv_all[r + 1][sn], rv_all[r][sn]))
    bell = utils.create_mesh_object('Bell', bm, material=mat_bell)
    utils.shade_polygons(bell, smooth=True)

    # Inner glowing starburst ring
    gbm = bmesh.new()
    for k in range(6):
        ang = k * math.tau / 6.0
        res = bmesh.ops.create_icosphere(gbm, subdivisions=1, radius=0.09)
        for v in res['verts']:
            v.co.z *= 0.4
            v.co += Vector((math.cos(ang) * 0.22, math.sin(ang) * 0.22, 0.16))
    gonads = utils.create_mesh_object('Gonads', gbm, material=mat_core)
    utils.shade_polygons(gonads, smooth=True)
    gonads.parent = bell

    # 10 trailing tentacles + 4 frilly oral arms
    tbm = bmesh.new()
    for i in range(10):
        ang = i / 10.0 * math.tau
        ph = rng.uniform(0, math.tau)
        pts = [Vector((math.cos(ang) * (0.58 * (1 - 0.2 * t)) + math.sin(t * 5 + ph) * 0.06 * t,
                       math.sin(ang) * (0.58 * (1 - 0.2 * t)) + math.cos(t * 4 + ph) * 0.06 * t,
                       -0.04 - t * 1.38)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
        _add_tube(tbm, pts, [0.022, 0.018, 0.014, 0.010, 0.006], segs=4, cap_start=False)
    for i in range(4):
        ang = i * math.tau / 4.0 + 0.4
        pts = [Vector((math.cos(ang) * 0.14 + math.sin(t * 6 + i) * 0.06,
                       math.sin(ang) * 0.14 + math.cos(t * 5 + i) * 0.06,
                       0.02 - t * 1.10)) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
        _add_tube(tbm, pts, [0.055, 0.065, 0.05, 0.032, 0.012], segs=4, cap_start=False)
    tent = utils.create_mesh_object('Tentacles', tbm, material=mat_tent)
    utils.shade_polygons(tent, smooth=True)
    tent.parent = bell

    out = f'{export_dir}/jelly_amber.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/jelly_amber.png')
    return utils.inspect_glb(out)


# =====================================================================
# 10. seagrass_clump.glb — 3D swaying ribbon-blade seagrass collectible
# =====================================================================
def _build_seagrass_clump(export_dir, preview_dir):
    rng = random.Random(6202)
    utils.clean_scene()
    mat_blade = utils.make_material('Mat_Seagrass_Blade', '#55C858', roughness=0.45, emissive_hex='#2A6E2C', emissive_scale=0.5, backface_culling=False)
    mat_root = utils.make_material('Mat_Seagrass_Root', '#58442C', roughness=0.85)

    bm = bmesh.new()
    res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.22)
    for v in res['verts']:
        v.co.z = v.co.z * 0.45 - 0.52
        for f in v.link_faces:
            f.material_index = 1

    for i in range(9):
        ang = i / 9.0 * math.tau + rng.uniform(-0.2, 0.2)
        dist = rng.uniform(0.03, 0.14)
        bx, by = math.cos(ang) * dist, math.sin(ang) * dist
        h = rng.uniform(0.95, 1.35)
        steps = 6
        prev = None
        for s in range(steps + 1):
            t = s / steps
            w = 0.065 * (1.0 - 0.75 * t)
            sway = math.sin(t * 3.5 + i) * 0.12 * t
            cx = bx + math.cos(ang) * 0.18 * t + sway
            cy = by + math.sin(ang) * 0.18 * t
            cz = -0.50 + h * t
            nx, ny = -math.sin(ang), math.cos(ang)
            v0 = bm.verts.new((cx - nx * w, cy - ny * w, cz))
            v1 = bm.verts.new((cx + nx * w, cy + ny * w, cz))
            if prev is not None:
                bm.faces.new((prev[0], v0, v1, prev[1])).material_index = 0
            prev = (v0, v1)

    obj = utils.create_mesh_object('Seagrass_Clump', bm)
    obj.data.materials.append(mat_blade)
    obj.data.materials.append(mat_root)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/seagrass_clump.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/seagrass_clump.png')
    return utils.inspect_glb(out)


# =====================================================================
# 11. shark_ally.glb — Realistic countershaded shark ally (+Y front)
# =====================================================================
def _build_shark_ally(export_dir, preview_dir):
    utils.clean_scene()
    mat_top = utils.make_material('Mat_Shark_Top', '#4B6A8C', roughness=0.32, metallic=0.10)
    mat_belly = utils.make_material('Mat_Shark_Belly', '#E4ECF4', roughness=0.45)
    mat_eye = utils.make_material('Mat_Shark_Eye', '#10141A', roughness=0.10)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=26, v_segments=18, radius=0.45)
    for v in bm.verts:
        nx = v.co.x / 0.45
        ny = v.co.y / 0.45  # +1 nose, -1 tail
        nz = v.co.z / 0.45
        # Sleek fusiform torpedo profile
        prof = math.sin(max(0.0, min(1.0, (ny + 1.0) * 0.5)) * math.pi * 0.85 + 0.15)
        taper = 0.25 + 0.85 * prof
        if ny > 0.35:
            taper *= 1.0 - 0.55 * ((ny - 0.35) / 0.65) ** 1.4
        v.co.x = nx * 0.38 * taper
        v.co.y = ny * 1.15
        v.co.z = nz * 0.40 * taper

    for f in bm.faces:
        f.material_index = 1 if f.calc_center_median().z < -0.04 else 0

    # Dorsal fin
    def add_fin(p_root_f, p_root_b, p_tip, thick=0.035, mi=0):
        vl = bm.verts.new(p_root_f + Vector((-thick, 0, 0)))
        vr = bm.verts.new(p_root_f + Vector((thick, 0, 0)))
        vbl = bm.verts.new(p_root_b + Vector((-thick * 0.6, 0, 0)))
        vbr = bm.verts.new(p_root_b + Vector((thick * 0.6, 0, 0)))
        vt = bm.verts.new(p_tip)
        for quad in ((vl, vt, vbl), (vr, vbr, vt), (vl, vr, vt), (vbl, vt, vbr), (vl, vbl, vbr, vr)):
            bm.faces.new(quad).material_index = mi

    add_fin(Vector((0, 0.22, 0.30)), Vector((0, -0.22, 0.26)), Vector((0, -0.28, 0.82)))
    # Pectoral fins
    for s in (-1.0, 1.0):
        vf = bm.verts.new((s * 0.22, 0.36, -0.14))
        vb = bm.verts.new((s * 0.20, 0.04, -0.16))
        vt = bm.verts.new((s * 0.85, -0.18, -0.34))
        vtop = bm.verts.new((s * 0.24, 0.20, -0.08))
        for tri in ((vf, vt, vtop), (vtop, vt, vb), (vf, vb, vt), (vf, vtop, vb)):
            bm.faces.new(tri).material_index = 0 if s > 0 else 0

    # Crescent caudal tail fin
    add_fin(Vector((0, -1.05, 0.02)), Vector((0, -1.20, 0.02)), Vector((0, -1.62, 0.56)), thick=0.028)
    add_fin(Vector((0, -1.05, -0.02)), Vector((0, -1.20, -0.02)), Vector((0, -1.52, -0.44)), thick=0.025)

    # Eyes
    for s in (-1.0, 1.0):
        res_e = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.042)
        for v in res_e['verts']:
            v.co += Vector((s * 0.22, 0.72, 0.06))
            for f in v.link_faces:
                f.material_index = 2

    obj = utils.create_mesh_object('Shark_Body', bm)
    obj.data.materials.append(mat_top)
    obj.data.materials.append(mat_belly)
    obj.data.materials.append(mat_eye)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/shark_ally.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/shark_ally.png')
    return utils.inspect_glb(out)


# =====================================================================
# 12. anchor_rust.glb — Sunken rusted iron ship anchor (wreck/abyss prop)
# =====================================================================
def _build_anchor_rust(export_dir, preview_dir):
    utils.clean_scene()
    mat_rust = utils.make_material('Mat_Anchor_Rust', '#4A362B', roughness=0.76, metallic=0.52)
    mat_barn = utils.make_material('Mat_Anchor_Barnacle', '#8CE8D0', roughness=0.45, emissive_hex='#5AC8B0', emissive_scale=0.45)

    bm = bmesh.new()
    # Vertical shank
    _add_tube(bm, [Vector((0, 0, -0.65)), Vector((0, 0, 0.85))], [0.09, 0.075], segs=8)
    # Top crossbar stock
    _add_tube(bm, [Vector((-0.52, 0, 0.62)), Vector((0.52, 0, 0.62))], [0.055, 0.055], segs=6)
    # Curved lower arms + flukes
    _add_tube(bm, [
        Vector((-0.64, 0, -0.18)), Vector((-0.42, 0, -0.58)),
        Vector((0.0, 0, -0.72)),
        Vector((0.42, 0, -0.58)), Vector((0.64, 0, -0.18)),
    ], [0.04, 0.08, 0.10, 0.08, 0.04], segs=6)
    # Arrowhead fluke spades
    for s in (-1.0, 1.0):
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=4, radius1=0.16, radius2=0.02, depth=0.28)
        for v in res['verts']:
            v.co.y *= 0.35
            v.co += Vector((s * 0.65, 0, -0.12))

    # Glowing barnacle patches
    for bx, bz in ((0.08, 0.15), (-0.35, -0.52), (0.62, -0.20)):
        res_b = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.06)
        for v in res_b['verts']:
            v.co += Vector((bx, 0.05, bz))
            for f in v.link_faces:
                f.material_index = 1

    obj = utils.create_mesh_object('Anchor_Rust', bm)
    obj.data.materials.append(mat_rust)
    obj.data.materials.append(mat_barn)
    utils.shade_polygons(obj, smooth=False)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/anchor_rust.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/anchor_rust.png')
    return utils.inspect_glb(out)


# =====================================================================
# 13. brain_coral.glb — Sculpted dome brain coral with maze texture
# =====================================================================
def _build_brain_coral(export_dir, preview_dir):
    utils.clean_scene()
    sz = 128
    rgba = [0.0] * (sz * sz * 4)
    heights = [0.0] * (sz * sz)
    for y in range(sz):
        v = y / sz
        for x in range(sz):
            u = x / sz
            maze = math.sin(u * 38.0 + math.sin(v * 28.0) * 2.2) * math.cos(v * 38.0 + math.cos(u * 24.0) * 2.2)
            ridge = 0.5 + 0.5 * maze
            idx = (y * sz + x) * 4
            rgba[idx] = 0.52 + 0.42 * ridge
            rgba[idx + 1] = 0.22 + 0.24 * ridge
            rgba[idx + 2] = 0.34 + 0.26 * ridge
            rgba[idx + 3] = 1.0
            heights[y * sz + x] = ridge
    col = utils.make_image_rgba('BrainCoral_Col', sz, sz, rgba)
    norm = utils.make_normal_from_height('BrainCoral_Norm', sz, sz, heights, strength=2.6)

    mat_coral = utils.make_material('Mat_Brain_Coral', '#E86A88', roughness=0.58, color_image=col, normal_image=norm, normal_strength=0.95)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.68)
    for v in bm.verts:
        v.co.z = max(-0.08, v.co.z * 0.78)
        v.co.x *= 1.15
    obj = utils.create_mesh_object('Brain_Coral', bm, material=mat_coral)
    utils.ensure_uvs(obj, mode='PLANAR_Z', scale=0.8)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/brain_coral.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/brain_coral.png')
    return utils.inspect_glb(out)


# =====================================================================
# 14. tube_sponge.glb — Cluster of hollow marine tube sponges
# =====================================================================
def _build_tube_sponge(export_dir, preview_dir):
    utils.clean_scene()
    mat_outer = utils.make_material('Mat_Sponge_Outer', '#E88838', roughness=0.68)
    mat_inner = utils.make_material('Mat_Sponge_Inner', '#4A1E28', roughness=0.85)

    bm = bmesh.new()
    tubes = [
        (0.0, 0.0, 0.16, 1.30, 0.0, 0.0),
        (-0.26, 0.12, 0.13, 0.95, 0.20, 0.12),
        (0.24, -0.10, 0.14, 1.08, -0.18, -0.10),
        (0.10, 0.24, 0.11, 0.78, -0.10, 0.24),
    ]
    segs = 10
    for tx, ty, rad, h, rx, ry in tubes:
        rot = Matrix.Rotation(rx, 4, 'Y') @ Matrix.Rotation(ry, 4, 'X')
        off = Vector((tx, ty, 0.0))
        r_bot = [bm.verts.new((rot @ Vector((math.cos(s / segs * math.tau) * rad, math.sin(s / segs * math.tau) * rad, 0.0))) + off) for s in range(segs)]
        r_mid = [bm.verts.new((rot @ Vector((math.cos(s / segs * math.tau) * rad * 1.12, math.sin(s / segs * math.tau) * rad * 1.12, h * 0.6))) + off) for s in range(segs)]
        r_top = [bm.verts.new((rot @ Vector((math.cos(s / segs * math.tau) * rad * 1.18, math.sin(s / segs * math.tau) * rad * 1.18, h))) + off) for s in range(segs)]
        r_in = [bm.verts.new((rot @ Vector((math.cos(s / segs * math.tau) * rad * 0.62, math.sin(s / segs * math.tau) * rad * 0.62, h * 0.75))) + off) for s in range(segs)]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r_bot[s], r_bot[sn], r_mid[sn], r_mid[s])).material_index = 0
            bm.faces.new((r_mid[s], r_mid[sn], r_top[sn], r_top[s])).material_index = 0
            bm.faces.new((r_top[s], r_top[sn], r_in[sn], r_in[s])).material_index = 1
        bm.faces.new(list(reversed(r_bot))).material_index = 0
        bm.faces.new(r_in).material_index = 1

    obj = utils.create_mesh_object('Tube_Sponge', bm)
    obj.data.materials.append(mat_outer)
    obj.data.materials.append(mat_inner)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/tube_sponge.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/tube_sponge.png')
    return utils.inspect_glb(out)


# =====================================================================
# 15. hydrothermal_smoker.glb — Multi-chimney glowing black-smoker vent
# =====================================================================
def _build_hydrothermal_smoker(export_dir, preview_dir):
    rng = random.Random(6208)
    utils.clean_scene()
    mat_rock = utils.make_material('Mat_Smoker_Rock', '#24181C', roughness=0.88)
    mat_glow = utils.make_material('Mat_Smoker_Glow', '#FF5A18', roughness=0.25, emissive_hex='#FF5A18', emissive_scale=1.0)

    bm = bmesh.new()
    chimneys = [(0.0, 0.0, 0.55, 1.85), (-0.42, 0.22, 0.36, 1.32), (0.38, -0.18, 0.34, 1.18)]
    segs = 8
    for cx, cy, rb, h in chimneys:
        r0 = [bm.verts.new((cx + math.cos(s / segs * math.tau) * rb, cy + math.sin(s / segs * math.tau) * rb, 0.0)) for s in range(segs)]
        r1 = [bm.verts.new((cx + math.cos(s / segs * math.tau) * (rb * 0.65 + rng.uniform(-0.04, 0.04)), cy + math.sin(s / segs * math.tau) * (rb * 0.65 + rng.uniform(-0.04, 0.04)), h * 0.6)) for s in range(segs)]
        r2 = [bm.verts.new((cx + math.cos(s / segs * math.tau) * rb * 0.44, cy + math.sin(s / segs * math.tau) * rb * 0.44, h)) for s in range(segs)]
        rin = [bm.verts.new((cx + math.cos(s / segs * math.tau) * rb * 0.24, cy + math.sin(s / segs * math.tau) * rb * 0.24, h * 0.88)) for s in range(segs)]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s])).material_index = 0
            bm.faces.new((r1[s], r1[sn], r2[sn], r2[s])).material_index = 0
            bm.faces.new((r2[s], r2[sn], rin[sn], rin[s])).material_index = 1
        bm.faces.new(list(reversed(r0))).material_index = 0
        bm.faces.new(rin).material_index = 1

    obj = utils.create_mesh_object('Hydrothermal_Smoker', bm)
    obj.data.materials.append(mat_rock)
    obj.data.materials.append(mat_glow)
    utils.shade_polygons(obj, smooth=False)
    utils.recenter_scene_at_origin(shift_z=True)

    out = f'{export_dir}/hydrothermal_smoker.glb'
    utils.export_glb(out)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/hydrothermal_smoker.png')
    return utils.inspect_glb(out)


def build(export_dir, preview_dir=None):
    """Build and export all 15 realistic extra assets."""
    return [
        _build_cup_plastic(export_dir, preview_dir),
        _build_tire(export_dir, preview_dir),
        _build_barrel(export_dir, preview_dir),
        _build_foam_box(export_dir, preview_dir),
        _build_mask_medical(export_dir, preview_dir),
        _build_straw_bundle(export_dir, preview_dir),
        _build_jug_detergent(export_dir, preview_dir),
        _build_buoy_broken(export_dir, preview_dir),
        _build_jelly_amber(export_dir, preview_dir),
        _build_seagrass_clump(export_dir, preview_dir),
        _build_shark_ally(export_dir, preview_dir),
        _build_anchor_rust(export_dir, preview_dir),
        _build_brain_coral(export_dir, preview_dir),
        _build_tube_sponge(export_dir, preview_dir),
        _build_hydrothermal_smoker(export_dir, preview_dir),
    ]
