"""Asset builder: deep-sea anglerfish guide (angler.glb)."""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
import utils


def _add_curved_fang(bm, base_pos, tip_offset, base_r, mat_idx):
    """Add a sharp curved stylized tooth to bm."""
    segs = 6
    rings = 3
    ring_verts = []
    # Build along t in [0..1]
    dir_v = tip_offset.normalized()
    up_ref = Vector((0, 1, 0)) if abs(dir_v.y) < 0.9 else Vector((1, 0, 0))
    side_u = dir_v.cross(up_ref).normalized()
    side_v = dir_v.cross(side_u).normalized()

    for r in range(rings):
        t = r / rings
        rad = base_r * (1.0 - 0.78 * t)
        # Slight inward hook toward mouth center
        hook = Vector((0.0, -0.025 * (t ** 2), 0.0))
        center = base_pos + tip_offset * t + hook
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            pt = center + (side_u * math.cos(a) + side_v * math.sin(a)) * rad
            rv.append(bm.verts.new(pt))
        ring_verts.append(rv)

    tip_v = bm.verts.new(base_pos + tip_offset + Vector((0.0, -0.032, 0.0)))

    # Base cap
    f_cap = bm.faces.new(list(reversed(ring_verts[0])))
    f_cap.material_index = mat_idx

    for r in range(rings - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((ring_verts[r][s], ring_verts[r][sn], ring_verts[r + 1][sn], ring_verts[r + 1][s]))
            f.material_index = mat_idx

    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((ring_verts[-1][s], ring_verts[-1][sn], tip_v))
        f.material_index = mat_idx


def _build_body(mat_body, mat_fin, mat_mouth, mat_teeth, mat_iris, mat_pupil, mat_photo):
    """Build main anglerfish Body with brow ridges, upper maw/fangs, pectoral/dorsal fins, eyes, photophores."""
    bm = bmesh.new()

    # Main bulbous body from subdivided UV sphere
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=26, radius=0.52)
    for v in bm.verts:
        nx = v.co.x / 0.52
        ny = v.co.y / 0.52  # +1 front mouth, -1 tail base
        nz = v.co.z / 0.52

        # Taper strongly toward tail (-Y), broaden at head (+Y)
        tail_taper = 0.38 + 0.62 * math.sqrt(max(0.0, (ny + 1.0) * 0.5))
        head_bulge = 1.0 + 0.18 * math.exp(-((ny - 0.35) ** 2) * 3.5)

        x = nx * 0.52 * tail_taper * head_bulge
        y = ny * 0.66 - 0.04
        z = nz * 0.54 * (0.45 + 0.55 * math.sqrt(max(0.0, (ny + 1.0) * 0.5)))

        # Carve cavernous upper mouth recess at front (+Y, lower Z)
        if ny > 0.35 and nz < 0.15:
            mouth_k = ((ny - 0.35) / 0.65) * max(0.0, (0.15 - nz) / 0.85)
            mouth_k = min(1.0, mouth_k) * max(0.0, 1.0 - (abs(nx) * 1.15) ** 2)
            y -= mouth_k * 0.24
            z += mouth_k * 0.10

        # Chunky brow ridge above eyes
        if 0.15 < ny < 0.68 and nz > 0.22:
            brow = 0.06 * math.exp(-((ny - 0.44) ** 2) * 28.0) * math.exp(-((abs(nx) - 0.52) ** 2) * 14.0)
            z += brow
            x += math.copysign(brow * 0.6, nx)

        v.co = Vector((x, y, z))

    # Inner dark mouth lining patch (mat_mouth = 2)
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y > 0.28 and c.z < 0.04 and abs(c.x) < 0.36:
            f.material_index = 2
        else:
            f.material_index = 0

    # Upper fangs along upper jaw rim
    for i in range(7):
        u = (i / 6.0) * 2.0 - 1.0
        ang = u * 0.95
        bx = math.sin(ang) * 0.34
        by = 0.40 + math.cos(ang) * 0.14
        bz = -0.02 + abs(u) * 0.02
        length = 0.11 - abs(u) * 0.025
        _add_curved_fang(bm, Vector((bx, by, bz)), Vector((-u * 0.02, 0.01, -length)), 0.024, 3)

    # Dorsal fin ridge (spiny fin web along top back, seen clearly from behind)
    fin_pts_base = []
    fin_pts_top = []
    n_rays = 6
    for i in range(n_rays):
        t = i / (n_rays - 1)
        y = 0.08 - t * 0.54
        z_base = 0.44 - t * 0.26
        z_top = z_base + 0.22 + 0.06 * math.sin(t * math.pi)
        fin_pts_base.append((y, z_base))
        fin_pts_top.append((y - 0.05, z_top))

    # Build thick fin membrane + dorsal spines
    for i in range(n_rays - 1):
        y0, zb0 = fin_pts_base[i]
        y1, zb1 = fin_pts_base[i + 1]
        yt0, zt0 = fin_pts_top[i]
        yt1, zt1 = fin_pts_top[i + 1]
        for side in (-1.0, 1.0):
            v0 = bm.verts.new((side * 0.022, y0, zb0))
            v1 = bm.verts.new((side * 0.022, y1, zb1))
            v2 = bm.verts.new((side * 0.008, yt1, zt1))
            v3 = bm.verts.new((side * 0.008, yt0, zt0))
            f = bm.faces.new((v0, v1, v2, v3) if side > 0 else (v0, v3, v2, v1))
            f.material_index = 1
        # Top cap
        vt0l = bm.verts.new((-0.008, yt0, zt0))
        vt0r = bm.verts.new((0.008, yt0, zt0))
        vt1r = bm.verts.new((0.008, yt1, zt1))
        vt1l = bm.verts.new((-0.008, yt1, zt1))
        ft = bm.faces.new((vt0l, vt0r, vt1r, vt1l))
        ft.material_index = 1

    # Pectoral side fins (left & right, fanned out so visible from behind)
    for side in (-1.0, 1.0):
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.04, radius2=0.18, depth=0.34)
        rot = Matrix.Rotation(side * math.radians(68), 4, 'Z') @ Matrix.Rotation(math.radians(82), 4, 'X')
        for v in res['verts']:
            v.co.x *= 0.28
            v.co = rot @ v.co + Vector((side * 0.56, -0.05, -0.06))
            for f in v.link_faces:
                f.material_index = 1

    # Eyes (pale yellow iris + dark pupil) on left & right sides
    for side in (-1.0, 1.0):
        eye_pos = Vector((side * 0.39, 0.31, 0.16))
        res_iris = bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=0.072)
        for v in res_iris['verts']:
            v.co.x *= 0.72
            v.co += eye_pos
            for f in v.link_faces:
                f.material_index = 4
        res_pup = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.042)
        for v in res_pup['verts']:
            v.co.x *= 0.65
            v.co += eye_pos + Vector((side * 0.032, 0.015, 0.0))
            for f in v.link_faces:
                f.material_index = 5

    # Row of 7 glowing cyan photophore dots along each flank (readable from behind & side!)
    for side in (-1.0, 1.0):
        for i in range(7):
            t = i / 6.0
            py = 0.26 - t * 0.68
            px = side * (0.48 * (1.0 - 0.42 * t) + 0.02)
            pz = -0.01 + math.sin(t * math.pi) * 0.07
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.032)
            for v in res['verts']:
                v.co += Vector((px, py, pz))
                for f in v.link_faces:
                    f.material_index = 6

    obj = utils.create_mesh_object('Body', bm)
    for m in (mat_body, mat_fin, mat_mouth, mat_teeth, mat_iris, mat_pupil, mat_photo):
        obj.data.materials.append(m)
    utils.shade_polygons(obj, smooth=True)
    return obj


def _build_jaw(mat_body, mat_mouth, mat_teeth):
    """Build lower toothy Jaw with pivot at jaw hinge."""
    bm = bmesh.new()
    # Sculpted horseshoe lower jaw extending forward (+Y) from pivot (0, 0.18, -0.18)
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=0.36)
    for v in bm.verts:
        nx = v.co.x / 0.36
        ny = v.co.y / 0.36
        nz = v.co.z / 0.36
        # Flatten top, curve up at chin (+Y)
        v.co.x = nx * 0.39
        v.co.y = (ny + 0.65) * 0.25
        chin_scoop = 0.11 * max(0.0, ny)
        v.co.z = nz * 0.14 + chin_scoop - 0.06
        if nz > 0.25 and abs(nx) < 0.72 and ny > -0.4:
            # Bowl inside jaw
            v.co.z -= 0.06 * (1.0 - abs(nx))

    for f in bm.faces:
        c = f.calc_center_median()
        f.material_index = 1 if c.z > 0.0 and abs(c.x) < 0.28 and c.y > 0.05 else 0

    # 9 prominent lower teeth curving up & slightly back (iconic anglerfish underbite!)
    for i in range(9):
        u = (i / 8.0) * 2.0 - 1.0
        ang = u * 1.15
        bx = math.sin(ang) * 0.34
        by = 0.18 + math.cos(ang) * 0.22
        bz = 0.06 + (1.0 - abs(u)) * 0.04
        length = 0.16 - abs(u) * 0.045
        _add_curved_fang(bm, Vector((bx, by, bz)), Vector((-u * 0.03, -0.03, length)), 0.025, 2)

    obj = utils.create_mesh_object('Jaw', bm, location=(0.0, 0.18, -0.18))
    obj.data.materials.append(mat_body)
    obj.data.materials.append(mat_mouth)
    obj.data.materials.append(mat_teeth)
    utils.shade_polygons(obj, smooth=True)
    return obj


def _build_tail(mat_fin):
    """Build ribbed splayed tail fin with pivot at tail base."""
    bm = bmesh.new()
    segs = 10
    # Fan tail extending toward -Y
    v_root_l = bm.verts.new((-0.035, 0.0, 0.08))
    v_root_r = bm.verts.new((0.035, 0.0, 0.08))
    v_root_bl = bm.verts.new((-0.035, 0.0, -0.08))
    v_root_br = bm.verts.new((0.035, 0.0, -0.08))

    # Build multi-ribbed caudal fan
    n_ribs = 7
    rings = []
    for r_idx in range(4):
        u = r_idx / 3.0  # 0 at root -> 1 at trailing edge
        y = -u * 0.48
        half_h = 0.09 + u * 0.32
        half_w = 0.035 * (1.0 - 0.78 * u)
        row_l = []
        row_r = []
        for k in range(n_ribs):
            v_frac = (k / (n_ribs - 1)) * 2.0 - 1.0
            z = v_frac * half_h
            # Slight forked notch + fin ray ridges
            notch = 0.07 * u * (1.0 - abs(v_frac))
            rib_w = half_w * (1.0 + 0.35 * abs(math.sin(k * math.pi)))
            row_l.append(bm.verts.new((-rib_w, y + notch, z)))
            row_r.append(bm.verts.new((rib_w, y + notch, z)))
        rings.append((row_l, row_r))

    for r_idx in range(3):
        l0, r0 = rings[r_idx]
        l1, r1 = rings[r_idx + 1]
        for k in range(n_ribs - 1):
            bm.faces.new((l0[k], l1[k], l1[k + 1], l0[k + 1]))
            bm.faces.new((r0[k], r0[k + 1], r1[k + 1], r1[k]))
        # Top & bottom edges
        bm.faces.new((l0[-1], l1[-1], r1[-1], r0[-1]))
        bm.faces.new((r0[0], r1[0], l1[0], l0[0]))

    # Cap root & trailing edge
    l0, r0 = rings[0]
    lt, rt = rings[-1]
    for k in range(n_ribs - 1):
        bm.faces.new((l0[k], l0[k + 1], r0[k + 1], r0[k]))
        bm.faces.new((lt[k], rt[k], rt[k + 1], lt[k + 1]))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    obj = utils.create_mesh_object('Tail', bm, material=mat_fin, location=(0.0, -0.60, -0.02))
    utils.shade_polygons(obj, smooth=True)
    return obj


def _build_rod_and_lure(mat_body, mat_lure):
    """Build curved illicium Rod arching up & forward (+Y) over mouth, ending in Lure."""
    # Pivot at forehead base (0, 0.22, 0.38)
    pivot = Vector((0.0, 0.22, 0.38))
    bm = bmesh.new()

    steps = 16
    segs = 8
    # Cubic Bezier path in local coords (starting at 0,0,0 -> arching up +Z and forward +Y)
    p0 = Vector((0.0, 0.0, 0.0))
    p1 = Vector((0.0, 0.05, 0.65))
    p2 = Vector((0.0, 0.58, 0.76))
    p3 = Vector((0.0, 0.72, 0.24))

    def bezier(t):
        u = 1.0 - t
        return (u**3) * p0 + 3 * (u**2) * t * p1 + 3 * u * (t**2) * p2 + (t**3) * p3

    rings = []
    for i in range(steps + 1):
        t = i / steps
        pt = bezier(t)
        pt_next = bezier(min(1.0, t + 0.02))
        pt_prev = bezier(max(0.0, t - 0.02))
        tang = (pt_next - pt_prev).normalized()
        side = Vector((1.0, 0.0, 0.0))
        norm = tang.cross(side).normalized()
        rad = 0.036 * (1.0 - 0.52 * t)
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            rv.append(bm.verts.new(pt + (side * math.cos(a) + norm * math.sin(a)) * rad))
        rings.append(rv)

    for i in range(steps):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    rod_obj = utils.create_mesh_object('Rod', bm, material=mat_body, location=pivot)
    utils.shade_polygons(rod_obj, smooth=True)

    # Lure (glowing esca orb + delicate glowing filaments) at p3
    lbm = bmesh.new()
    bmesh.ops.create_uvsphere(lbm, u_segments=16, v_segments=12, radius=0.115)
    for v in lbm.verts:
        v.co.z *= 1.15
    # Add 4 tiny esca glow tendrils
    for k in range(4):
        ang = k * math.tau / 4.0 + 0.4
        res = bmesh.ops.create_cone(lbm, cap_ends=True, cap_tris=False, segments=6, radius1=0.024, radius2=0.006, depth=0.10)
        rot = Matrix.Rotation(math.radians(150), 4, 'X')
        for v in res['verts']:
            v.co = rot @ v.co + Vector((math.cos(ang) * 0.055, math.sin(ang) * 0.055, -0.10))

    lure_obj = utils.create_mesh_object('Lure', lbm, material=mat_lure)
    lure_obj.parent = rod_obj
    lure_obj.location = p3
    utils.shade_polygons(lure_obj, smooth=True)

    return rod_obj, lure_obj


def _make_angler_textures():
    """Generate mottled deep-sea angler skin & bump normal texture."""
    sz = 128
    rgba = [0.0] * (sz * sz * 4)
    heights = [0.0] * (sz * sz)
    for y in range(sz):
        v = y / sz
        for x in range(sz):
            u = x / sz
            bump = 0.5 + 0.5 * math.sin(u * 42.0 + math.cos(v * 34.0)) * math.sin(v * 38.0)
            ridge = 0.5 + 0.5 * math.sin(u * 14.0 - v * 12.0)
            idx = (y * sz + x) * 4
            k = 0.78 + 0.28 * ridge + 0.14 * bump
            rgba[idx] = min(1.0, 0.110 * k)
            rgba[idx + 1] = min(1.0, 0.137 * k)
            rgba[idx + 2] = min(1.0, 0.220 * k)
            rgba[idx + 3] = 1.0
            heights[y * sz + x] = 0.6 * bump + 0.4 * ridge
    col_img = utils.make_image_rgba('Angler_Skin_Col', sz, sz, rgba)
    norm_img = utils.make_normal_from_height('Angler_Skin_Norm', sz, sz, heights, strength=2.2)
    return col_img, norm_img


def build(export_dir, preview_dir=None):
    """Build and export angler.glb."""
    random.seed(1402)
    utils.clean_scene()

    skin_col, skin_norm = _make_angler_textures()

    mat_body = utils.make_material(
        'Mat_Angler_Body', '#1C2338', roughness=0.52, metallic=0.14,
        color_image=skin_col, normal_image=skin_norm, normal_strength=0.75,
    )
    mat_fin = utils.make_material('Mat_Angler_Fin', '#2B3654', roughness=0.52, metallic=0.08)
    mat_mouth = utils.make_material('Mat_Angler_Mouth', '#121624', roughness=0.68, metallic=0.05)
    mat_teeth = utils.make_material('Mat_Angler_Teeth', '#E6EAEF', roughness=0.25, metallic=0.05)
    mat_iris = utils.make_material('Mat_Angler_Iris', '#D9D28A', roughness=0.25)
    mat_pupil = utils.make_material('Mat_Angler_Pupil', '#12141A', roughness=0.12)
    mat_photo = utils.make_material('Mat_Angler_Photophore', '#70EEFF', roughness=0.20, emissive_hex='#70EEFF', emissive_scale=1.0)
    mat_lure = utils.make_material('Mat_Angler_Lure', '#FFF8C8', roughness=0.20, emissive_hex='#FFF8C8', emissive_scale=1.0)

    body = _build_body(mat_body, mat_fin, mat_mouth, mat_teeth, mat_iris, mat_pupil, mat_photo)
    jaw = _build_jaw(mat_body, mat_mouth, mat_teeth)
    tail = _build_tail(mat_fin)
    rod, lure = _build_rod_and_lure(mat_body, mat_lure)
    for obj in (body, jaw, tail, rod):
        utils.ensure_uvs(obj, mode='BOX', scale=1.2)

    # Smooth-shaded base geometry fits 4k-6k tris budget cleanly without 4x subdiv explosion

    # Normalize overall scale to target approx 1.8 (L) x 1.5 (W) x 1.7 (H)
    _, _, sz, _ = utils.scene_bbox()
    target = Vector((1.50, 1.80, 1.70))
    sx = target.x / max(sz.x, 0.01)
    sy = target.y / max(sz.y, 0.01)
    sz_s = target.z / max(sz.z, 0.01)
    s_vec = Vector((sx, sy, sz_s))

    for obj in (body, jaw, tail, rod):
        obj.location.x *= s_vec.x
        obj.location.y *= s_vec.y
        obj.location.z *= s_vec.z
        obj.scale = s_vec
        utils.apply_rotation_scale(obj)
    lure.location.x *= s_vec.x
    lure.location.y *= s_vec.y
    lure.location.z *= s_vec.z
    lure.scale = Vector((s_vec.x, s_vec.y, s_vec.z))
    utils.apply_rotation_scale(lure)

    # Parent moving parts to Body
    for child in (jaw, tail, rod):
        loc = child.location.copy()
        child.parent = body
        child.location = loc

    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/angler.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/angler.png')
    return utils.inspect_glb(out_path)
