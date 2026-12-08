"""Hazard builder: plastic trash props (bags, bottles, cans, net, six-pack ring)."""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
import utils


def _add_tube_path(bm, pts, radii, segs=4, cap_start=True, cap_end=True, mat_idx=0):
    """Sweep a polygonal tube along a 3D polyline pts with per-point radius."""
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
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            rv.append(bm.verts.new(p + (u_dir * math.cos(a) + v_dir * math.sin(a)) * r))
        rings.append(rv)

    for i in range(n - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.material_index = mat_idx
    if cap_start:
        f = bm.faces.new(list(reversed(rings[0])))
        f.material_index = mat_idx
    if cap_end:
        f = bm.faces.new(rings[-1])
        f.material_index = mat_idx


def _make_bag_texture(variant, hex_col):
    """Generate plastic grocery bag print & wrinkle micro-texture."""
    sz = 128
    h = hex_col.lstrip('#')
    br, bg, bb = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    rgba = [0.0] * (sz * sz * 4)
    heights = [0.0] * (sz * sz)
    for y in range(sz):
        v = y / sz
        for x in range(sz):
            u = x / sz
            wrinkle = 0.5 + 0.5 * math.sin(u * 26.0 + math.sin(v * 18.0) * 2.2) * math.cos(v * 32.0)
            idx = (y * sz + x) * 4
            r, g, b = br, bg, bb
            # Printed grocery stripes on white/blue bags
            if variant != 'black' and 0.42 < v < 0.52 and 0.25 < u < 0.75:
                r, g, b = (0.78, 0.22, 0.26) if variant == 'white' else (0.92, 0.96, 1.0)
            elif variant != 'black' and 0.55 < v < 0.60 and 0.30 < u < 0.70:
                r, g, b = (0.18, 0.38, 0.78) if variant == 'white' else (0.92, 0.96, 1.0)
            rgba[idx] = r
            rgba[idx + 1] = g
            rgba[idx + 2] = b
            rgba[idx + 3] = 1.0
            heights[y * sz + x] = wrinkle
    col = utils.make_image_rgba(f'Bag_{variant}_Col', sz, sz, rgba)
    norm = utils.make_normal_from_height(f'Bag_{variant}_Norm', sz, sz, heights, strength=2.0)
    return col, norm


def _make_can_texture(variant, can_hex):
    """Generate soda can printed label texture with accent stripe & droplets."""
    sz = 128
    h = can_hex.lstrip('#')
    br, bg, bb = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    rgba = [0.0] * (sz * sz * 4)
    heights = [0.0] * (sz * sz)
    for y in range(sz):
        v = y / sz
        for x in range(sz):
            u = x / sz
            idx = (y * sz + x) * 4
            r, g, b = br, bg, bb
            # Diagonal stylized wave stripe + barcode block
            wave = 0.5 + 0.14 * math.sin(u * math.tau * 2.0)
            if abs(v - wave) < 0.08:
                r, g, b = 0.92, 0.95, 0.97
            elif abs(v - wave) < 0.11:
                r, g, b = 0.12, 0.14, 0.18
            elif 0.15 < u < 0.28 and 0.25 < v < 0.45:
                bar = 1.0 if int(u * 90) % 2 == 0 else 0.1
                r, g, b = bar * 0.9, bar * 0.9, bar * 0.92
            drop = max(0.0, math.sin(u * 38.0) * math.sin(v * 38.0)) ** 4
            rgba[idx] = r
            rgba[idx + 1] = g
            rgba[idx + 2] = b
            rgba[idx + 3] = 1.0
            heights[y * sz + x] = drop
    col = utils.make_image_rgba(f'Can_{variant}_Col', sz, sz, rgba)
    norm = utils.make_normal_from_height(f'Can_{variant}_Norm', sz, sz, heights, strength=1.5)
    return col, norm


# =====================================================================
# 1. PLASTIC BAGS (bag_white, bag_black, bag_blue)
# =====================================================================
def _build_bag(variant, hex_col, alpha, export_dir, preview_dir):
    rng = random.Random(3100 + hash(variant) % 97)
    utils.clean_scene()

    bag_col, bag_norm = _make_bag_texture(variant, hex_col)
    mat_bag = utils.make_material(
        f'Mat_Bag_{variant}',
        hex_col,
        roughness=0.22 if alpha < 0.9 else 0.28,
        alpha=alpha,
        backface_culling=False,
        color_image=bag_col,
        normal_image=bag_norm,
        normal_strength=0.65,
    )

    # Bag body: crumpled dome/pouch with knot at bottom & jagged tears (~700 tris)
    bm = bmesh.new()
    segs = 20
    rings = 14
    grid = []
    # Tear holes (skipped quads in lower half)
    tear_cells = {(4, 9), (5, 9), (5, 10), (13, 10), (14, 10)}

    for r in range(rings + 1):
        v_t = r / rings  # 0 top apex -> 1 gathered knot tail
        z = 0.42 - v_t * 1.15
        # Jellyfish-like puffed upper bag, pinched tightly into knot around v_t = 0.72, flaring tail below
        if v_t < 0.72:
            k = v_t / 0.72
            rad_base = 0.64 * math.sin(k * math.pi * 0.88 + 0.18)
        else:
            k = (v_t - 0.72) / 0.28
            rad_base = 0.11 + 0.22 * (k ** 1.2)

        row = []
        for s in range(segs):
            a = s / segs * math.tau
            # Sharp angular plastic wrinkles (unnatural crinkle vs smooth jellyfish)
            crinkle = (
                0.14 * math.sin(a * 5.0 + v_t * 7.0 + 1.2)
                + 0.08 * math.cos(a * 9.0 - v_t * 11.0)
                + rng.uniform(-0.04, 0.04)
            )
            rx = (rad_base * (1.0 + crinkle)) * 1.08
            ry = (rad_base * (1.0 + crinkle * 0.85)) * 0.76
            # Slight wavy sway along tail
            sway_x = 0.08 * math.sin(v_t * 5.5) if v_t > 0.65 else 0.0
            row.append(bm.verts.new((math.cos(a) * rx + sway_x, math.sin(a) * ry, z + crinkle * 0.08)))
        grid.append(row)

    for r in range(rings):
        for s in range(segs):
            if (s, r) in tear_cells:
                continue
            sn = (s + 1) % segs
            bm.faces.new((grid[r][s], grid[r][sn], grid[r + 1][sn], grid[r + 1][s]))

    # Gathered knot bulge at v_t ~ 0.72
    res_knot = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.14)
    for v in res_knot['verts']:
        v.co.x *= 1.1
        v.co.y *= 0.85
        v.co.z = v.co.z * 0.75 - 0.42

    body_obj = utils.create_mesh_object('Bag_Body', bm, material=mat_bag)
    utils.ensure_uvs(body_obj, mode='BOX', scale=0.8)
    utils.shade_polygons(body_obj, smooth=False)  # faceted crinkles look unmistakably plastic!

    # Two distinct crumpled shopping-bag loop handles arching above (+Z)
    hbm = bmesh.new()
    for side in (-1.0, 1.0):
        pts = []
        rads = []
        steps = 12
        for i in range(steps + 1):
            t = i / steps
            ang = t * math.pi
            px = side * (0.28 + 0.16 * math.cos(ang)) + 0.05 * math.sin(t * 9.0)
            py = 0.08 * math.sin(t * math.pi) * side + 0.04 * math.cos(t * 7.0)
            pz = 0.30 + 0.48 * math.sin(ang) + 0.03 * math.sin(t * 11.0)
            pts.append(Vector((px, py, pz)))
            # Flat strap cross section simulated by slightly wider radius in middle
            rads.append(0.048 - 0.014 * abs(t - 0.5))
        _add_tube_path(hbm, pts, rads, segs=4, cap_start=True, cap_end=True)

    handles_obj = utils.create_mesh_object('Bag_Handles', hbm, material=mat_bag)
    utils.shade_polygons(handles_obj, smooth=False)
    handles_obj.parent = body_obj

    # Normalize to target ~ 1.5 (W) x 1.1 (D) x 1.7 (H)
    _, _, sz, _ = utils.scene_bbox()
    s_vec = Vector((1.50 / max(sz.x, 0.01), 1.10 / max(sz.y, 0.01), 1.70 / max(sz.z, 0.01)))
    for obj in (body_obj, handles_obj):
        obj.scale = s_vec
        utils.apply_rotation_scale(obj)
    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/bag_{variant}.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/bag_{variant}.png')
    return utils.inspect_glb(out_path)


# =====================================================================
# 2. PET BOTTLES (bottle_red, bottle_blue, bottle_yellow)
# =====================================================================
def _build_bottle(variant, label_hex, export_dir, preview_dir):
    utils.clean_scene()

    mat_pet = utils.make_material(
        f'Mat_Bottle_PET',
        '#AADDEE',
        roughness=0.14,
        alpha=0.72,
        backface_culling=False,
    )
    mat_label = utils.make_material(f'Mat_Bottle_Label_{variant}', label_hex, roughness=0.42)
    mat_cap = utils.make_material('Mat_Bottle_Cap', '#EAEFF4', roughness=0.35)

    # Length 2.0 along Z (-1.0 to +1.0), diameter 0.55 (radius 0.275)
    segs = 18
    profile = [
        (-1.00, 0.14),
        (-0.96, 0.24),
        (-0.82, 0.275),
        (-0.68, 0.270),
        (-0.42, 0.272),
        (-0.12, 0.255),
        (0.14, 0.260),
        (0.35, 0.272),
        (0.54, 0.220),
        (0.70, 0.125),
        (0.76, 0.145),  # neck collar ring
        (0.79, 0.115),
        (0.86, 0.112),
    ]

    bm = bmesh.new()
    rings = []
    for z, r_base in profile:
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            r = r_base
            # 5-petal ribbed base
            if -0.98 < z < -0.70:
                r *= 1.0 - 0.10 * max(0.0, math.cos(a * 5.0))
            # Slight crushed dent on one side around z = 0.08
            if -0.25 < z < 0.35:
                dent_z = math.exp(-((z - 0.05) ** 2) * 28.0)
                dent_a = max(0.0, math.cos(a - 0.6)) ** 3
                r *= 1.0 - 0.28 * dent_z * dent_a
            rv.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        rings.append(rv)

    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
    # Bottom & top caps
    c_bot = bm.verts.new((0.0, 0.0, -0.94))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((c_bot, rings[0][sn], rings[0][s]))
    bm.faces.new(rings[-1])

    body_obj = utils.create_mesh_object('Bottle_Body', bm, material=mat_pet)
    utils.shade_polygons(body_obj, smooth=True)

    # Colored label wrap (matching dent slightly outside body)
    lbm = bmesh.new()
    l_segs = 18
    l_zs = [-0.36, -0.14, 0.05, 0.24]
    l_rings = []
    for z in l_zs:
        rv = []
        for s in range(l_segs):
            a = s / l_segs * math.tau
            r = 0.278
            dent_z = math.exp(-((z - 0.05) ** 2) * 28.0)
            dent_a = max(0.0, math.cos(a - 0.6)) ** 3
            r *= 1.0 - 0.25 * dent_z * dent_a
            rv.append(lbm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        l_rings.append(rv)
    for i in range(len(l_rings) - 1):
        for s in range(l_segs):
            sn = (s + 1) % l_segs
            lbm.faces.new((l_rings[i][s], l_rings[i][sn], l_rings[i + 1][sn], l_rings[i + 1][s]))
    label_obj = utils.create_mesh_object('Bottle_Label', lbm, material=mat_label)
    utils.shade_polygons(label_obj, smooth=True)
    label_obj.parent = body_obj

    # White knurled screw cap
    cbm = bmesh.new()
    c_segs = 16
    c_ring_b = []
    c_ring_t = []
    for s in range(c_segs):
        a = s / c_segs * math.tau
        r = 0.132 + (0.010 if s % 2 == 0 else 0.0)
        c_ring_b.append(cbm.verts.new((math.cos(a) * r, math.sin(a) * r, 0.82)))
        c_ring_t.append(cbm.verts.new((math.cos(a) * r * 0.96, math.sin(a) * r * 0.96, 1.00)))
    for s in range(c_segs):
        sn = (s + 1) % c_segs
        cbm.faces.new((c_ring_b[s], c_ring_b[sn], c_ring_t[sn], c_ring_t[s]))
    cbm.faces.new(list(reversed(c_ring_b)))
    cbm.faces.new(c_ring_t)
    cap_obj = utils.create_mesh_object('Bottle_Cap', cbm, material=mat_cap)
    utils.shade_polygons(cap_obj, smooth=False)
    cap_obj.parent = body_obj

    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/bottle_{variant}.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/bottle_{variant}.png')
    return utils.inspect_glb(out_path)


# =====================================================================
# 3. ALUMINIUM CANS (can_red, can_green, can_blue, can_orange)
# =====================================================================
def _build_can(variant, can_hex, export_dir, preview_dir):
    utils.clean_scene()

    can_col, can_norm = _make_can_texture(variant, can_hex)
    mat_can = utils.make_material(
        f'Mat_Can_{variant}', can_hex, roughness=0.28, metallic=0.65,
        color_image=can_col, normal_image=can_norm, normal_strength=0.55,
    )
    mat_band = utils.make_material(f'Mat_Can_Band_{variant}', '#EAEFF4', roughness=0.25, metallic=0.55)
    mat_alu = utils.make_material('Mat_Can_Aluminium', '#CBD3DC', roughness=0.22, metallic=0.82)

    # 0.76 dia (radius 0.38) x 0.95 tall (z in [-0.475, +0.475])
    segs = 20
    # Body profile with tapered rim shoulders & crushed dent
    prof = [
        (-0.475, 0.30, 2),
        (-0.440, 0.35, 2),
        (-0.390, 0.38, 0),
        (-0.140, 0.38, 0),
        (-0.135, 0.383, 1),  # printed band bottom
        (0.110, 0.383, 1),   # printed band top
        (0.115, 0.38, 0),
        (0.390, 0.38, 0),
        (0.445, 0.33, 2),
    ]

    bm = bmesh.new()
    rings = []
    for z, r_base, _ in prof:
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            r = r_base
            if -0.35 < z < 0.35:
                dent_z = math.exp(-((z - 0.02) ** 2) * 26.0)
                dent_a = max(0.0, math.cos(a - 0.4)) ** 3
                r *= 1.0 - 0.24 * dent_z * dent_a
            rv.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        rings.append(rv)

    for i in range(len(rings) - 1):
        m_idx = prof[i][2]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.material_index = m_idx

    c_bot = bm.verts.new((0.0, 0.0, -0.44))
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((c_bot, rings[0][sn], rings[0][s]))
        f.material_index = 2
    f_top_close = bm.faces.new(rings[-1])
    f_top_close.material_index = 2

    body_obj = utils.create_mesh_object('Can_Body', bm)
    body_obj.data.materials.append(mat_can)
    body_obj.data.materials.append(mat_band)
    body_obj.data.materials.append(mat_alu)
    utils.ensure_uvs(body_obj, mode='CYLINDER', scale=1.0)
    utils.shade_polygons(body_obj, smooth=True)

    # Top rim & recessed lid (Can_Top)
    tbm = bmesh.new()
    rim_out = []
    rim_in = []
    lid_in = []
    for s in range(segs):
        a = s / segs * math.tau
        ca, sa = math.cos(a), math.sin(a)
        rim_out.append(tbm.verts.new((ca * 0.34, sa * 0.34, 0.475)))
        rim_in.append(tbm.verts.new((ca * 0.30, sa * 0.30, 0.475)))
        lid_in.append(tbm.verts.new((ca * 0.28, sa * 0.28, 0.435)))
    for s in range(segs):
        sn = (s + 1) % segs
        tbm.faces.new((rim_out[s], rim_out[sn], rim_in[sn], rim_in[s]))
        tbm.faces.new((rim_in[s], rim_in[sn], lid_in[sn], lid_in[s]))
    tbm.faces.new(lid_in)
    top_obj = utils.create_mesh_object('Can_Top', tbm, material=mat_alu)
    utils.shade_polygons(top_obj, smooth=True)
    top_obj.parent = body_obj

    # Pull-tab on top lid (Pull_Tab)
    pbm = bmesh.new()
    bmesh.ops.create_cube(pbm, size=1.0)
    for v in pbm.verts:
        v.co.x *= 0.11
        v.co.y *= 0.20
        v.co.z *= 0.025
        v.co += Vector((0.0, 0.05, 0.455))
    tab_obj = utils.create_mesh_object('Pull_Tab', pbm, material=mat_alu)
    utils.shade_polygons(tab_obj, smooth=False)
    tab_obj.parent = body_obj

    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/can_{variant}.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/can_{variant}.png')
    return utils.inspect_glb(out_path)


# =====================================================================
# 4. GHOST FISHING NET (net.glb)
# =====================================================================
def _build_net(export_dir, preview_dir):
    rng = random.Random(3401)
    utils.clean_scene()

    mat_rope = utils.make_material(
        'Mat_Net_Rope',
        '#B8CCAA',
        roughness=0.72,
        emissive_hex='#223322',
        emissive_scale=1.0,
    )
    mat_float_o = utils.make_material('Mat_Net_Float_Orange', '#EE8833', roughness=0.38)
    mat_float_w = utils.make_material('Mat_Net_Float_White', '#E2E8EE', roughness=0.38)

    bm = bmesh.new()
    cols = 6  # 6 cells across -> 7 vertical ropes
    rows = 5  # 5 cells down -> 6 horizontal ropes
    width = 2.6
    height = 2.2

    # Compute grid node positions with catenary sag in middle + slight organic drape
    nodes = {}
    for r in range(rows + 1):
        v = r / rows  # 0 top -> 1 bottom
        for c in range(cols + 1):
            u = c / cols  # 0 left -> 1 right
            x = (u - 0.5) * width
            z = (0.5 - v) * height
            # Sag downward in middle & slight billow forward/back
            sag = 0.22 * math.sin(u * math.pi) * (1.0 - 0.45 * v)
            billow = 0.16 * math.sin(u * math.pi) * math.sin(v * math.pi)
            jit_x = rng.uniform(-0.03, 0.03)
            jit_z = rng.uniform(-0.03, 0.03)
            nodes[(c, r)] = Vector((x + jit_x, billow, z - sag + jit_z))

    # Snagged torn hole around (c=4, r=3): skip a couple segments and add dangling snags
    skip_h = {(3, 3), (4, 3)}
    skip_v = {(4, 2), (4, 3)}

    # Horizontal ropes (real 3D 4-sided thickness, 2-segment sag to fit <=2500 tri budget)
    for r in range(rows + 1):
        for c in range(cols):
            if (c, r) in skip_h:
                continue
            p0 = nodes[(c, r)]
            p1 = nodes[(c + 1, r)]
            thick = 0.034 if r in (0, rows) else 0.024
            _add_tube_path(bm, [p0, p1], [thick, thick], segs=4)

    # Vertical ropes
    for c in range(cols + 1):
        for r in range(rows):
            if (c, r) in skip_v:
                continue
            p0 = nodes[(c, r)]
            p1 = nodes[(c, r + 1)]
            thick = 0.032 if c in (0, cols) else 0.022
            _add_tube_path(bm, [p0, p1], [thick, thick], segs=4)

    # Knots at crossings (octahedra)
    for r in range(rows + 1):
        for c in range(cols + 1):
            if c == 4 and r == 3:
                continue
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.040)
            pos = nodes[(c, r)]
            for v in res['verts']:
                v.co += pos

    # Dangling torn ends at the snag hole & frayed outer edges (tucked inside 2.6 x 2.2 footprint)
    snags = [
        (nodes[(3, 3)], Vector((0.16, 0.08, -0.18))),
        (nodes[(5, 3)], Vector((-0.14, -0.06, -0.18))),
        (nodes[(4, 2)], Vector((0.05, 0.09, -0.20))),
        (nodes[(0, 2)], Vector((-0.04, 0.06, -0.12))),
        (nodes[(cols, 1)], Vector((0.04, -0.05, -0.12))),
        (nodes[(2, rows)], Vector((0.06, 0.08, -0.06))),
    ]
    for start, delta in snags:
        mid = start + delta * 0.55 + Vector((0.0, 0.04, -0.03))
        end = start + delta
        _add_tube_path(bm, [start, mid, end], [0.024, 0.016, 0.008], segs=4)

    ropes_obj = utils.create_mesh_object('Net_Ropes', bm, material=mat_rope)
    utils.shade_polygons(ropes_obj, smooth=False)

    # Attached floats along top edge
    fbm = bmesh.new()
    float_specs = [
        (nodes[(1, 0)], 0.095, 0),
        (nodes[(3, 0)], 0.095, 1),
        (nodes[(5, 0)], 0.095, 0),
    ]
    for fpos, rad, m_idx in float_specs:
        res = bmesh.ops.create_uvsphere(fbm, u_segments=10, v_segments=7, radius=rad)
        for v in res['verts']:
            v.co.x *= 1.35
            v.co += fpos
            for f in v.link_faces:
                f.material_index = m_idx

    floats_obj = utils.create_mesh_object('Net_Floats', fbm)
    floats_obj.data.materials.append(mat_float_o)
    floats_obj.data.materials.append(mat_float_w)
    utils.shade_polygons(floats_obj, smooth=True)
    floats_obj.parent = ropes_obj

    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/net.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/net.png')
    return utils.inspect_glb(out_path)


# =====================================================================
# 5. PLASTIC SIX-PACK RING (ring.glb)
# =====================================================================
def _build_ring(export_dir, preview_dir):
    utils.clean_scene()

    mat_ring = utils.make_material(
        'Mat_SixPack_Ring',
        '#CCEEFF',
        roughness=0.20,
        alpha=0.80,
        backface_culling=False,
    )

    bm = bmesh.new()
    # 3 connected squarish loops in XZ plane (centers 0.58 apart along X, ring radius 0.34, tube 0.06)
    centers_x = [-0.58, 0.0, 0.58]
    ring_r = 0.34
    tube_r = 0.055
    loop_segs = 14
    sec_segs = 6

    for cx in centers_x:
        ring_verts = []
        for i in range(loop_segs):
            a = i / loop_segs * math.tau
            ca, sa = math.cos(a), math.sin(a)
            # Superellipse (exponent 2.8) for molded slightly-squarish plastic loop!
            denom = (abs(ca) ** 2.8 + abs(sa) ** 2.8) ** (1.0 / 2.8)
            r_sq = ring_r / max(denom, 1e-4)
            pt = Vector((cx + ca * r_sq, 0.0, sa * r_sq))
            rad_dir = Vector((ca, 0.0, sa)).normalized()
            y_dir = Vector((0.0, 1.0, 0.0))
            sec = []
            for j in range(sec_segs):
                b = j / sec_segs * math.tau
                # Slightly flattened molded ribbon cross-section
                off = rad_dir * (math.cos(b) * tube_r) + y_dir * (math.sin(b) * tube_r * 0.45)
                sec.append(bm.verts.new(pt + off))
            ring_verts.append(sec)

        for i in range(loop_segs):
            inext = (i + 1) % loop_segs
            for j in range(sec_segs):
                jn = (j + 1) % sec_segs
                bm.faces.new((ring_verts[i][j], ring_verts[inext][j], ring_verts[inext][jn], ring_verts[i][jn]))

    # Molded connecting bridges between adjacent loops
    for bx in (-0.29, 0.29):
        for bz in (-0.16, 0.16):
            res = bmesh.ops.create_cube(bm, size=1.0)
            for v in res['verts']:
                v.co.x *= 0.11
                v.co.y *= 0.026
                v.co.z *= 0.075
                v.co += Vector((bx, 0.0, bz))

    obj = utils.create_mesh_object('SixPack_Ring', bm, material=mat_ring)
    utils.shade_polygons(obj, smooth=True)
    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/ring.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/ring.png')
    return utils.inspect_glb(out_path)


def build(export_dir, preview_dir=None):
    """Build and export all 12 hazard trash GLBs."""
    results = []
    for variant, hex_col, alpha in (
        ('white', '#DDE8F2', 0.72),
        ('black', '#222630', 0.95),
        ('blue', '#88BBFF', 0.72),
    ):
        results.append(_build_bag(variant, hex_col, alpha, export_dir, preview_dir))

    for variant, label_hex in (('red', '#D93838'), ('blue', '#2A82E0'), ('yellow', '#F0BE28')):
        results.append(_build_bottle(variant, label_hex, export_dir, preview_dir))

    for variant, can_hex in (
        ('red', '#D22A32'),
        ('green', '#2A944A'),
        ('blue', '#2B62CC'),
        ('orange', '#EE9E22'),
    ):
        results.append(_build_can(variant, can_hex, export_dir, preview_dir))

    results.append(_build_net(export_dir, preview_dir))
    results.append(_build_ring(export_dir, preview_dir))
    return results
