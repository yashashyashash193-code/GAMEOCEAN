"""Hero asset builder: stylized sea turtle (turtle.glb)."""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
import utils


def _shell_height(nx, ny):
    """Parametric dome height z >= 0 for normalized shell coords (nx, ny) inside unit circle."""
    r2 = nx * nx + ny * ny
    if r2 >= 1.0:
        return 0.0
    # Slightly steeper front dome, gentler taper toward rear, subtle central keel
    dome = math.sqrt(max(0.0, 1.0 - r2)) ** 0.72
    front_bias = 1.0 + 0.16 * ny - 0.12 * ny * ny
    keel = 0.05 * math.exp(-nx * nx * 10.0) * (1.0 - ny * ny)
    return 0.42 * dome * front_bias + keel


def _shell_xy(nx, ny):
    """Map unit-disk (nx, ny) to sculpted sea turtle carapace (x, y) in Blender coords (+Y front)."""
    # Broad shoulders around ny=+0.2, narrower rear around ny=-0.8
    taper = 1.0 + 0.14 * ny - 0.24 * ny * ny - 0.08 * (ny ** 3)
    x = nx * 0.56 * taper
    y = ny * 0.76 - 0.04
    return x, y


def _build_carapace_hull(mat_base, mat_belly):
    """Build manifold carapace dome + plastron belly mesh."""
    bm = bmesh.new()
    rings = 16
    segs = 44

    # Top dome vertices (from center outward to rim)
    center_top = bm.verts.new((0.0, -0.04, _shell_height(0.0, 0.0)))
    top_rings = []
    for r_idx in range(1, rings + 1):
        u = r_idx / rings
        ring = []
        for s in range(segs):
            a = (s / segs) * math.tau
            nx = math.cos(a) * u
            ny = math.sin(a) * u
            x, y = _shell_xy(nx, ny)
            z = _shell_height(nx, ny) - 0.04 * (u ** 3)
            ring.append(bm.verts.new((x, y, z)))
        top_rings.append(ring)

    # Bottom plastron vertices (from rim inward to belly center)
    bot_rings = []
    for r_idx in range(rings - 1, 0, -1):
        u = r_idx / rings
        ring = []
        for s in range(segs):
            a = (s / segs) * math.tau
            nx = math.cos(a) * u
            ny = math.sin(a) * u
            x, y = _shell_xy(nx, ny)
            z = -0.17 * (math.sqrt(max(0.0, 1.0 - u * u)) ** 0.65) - 0.04
            ring.append(bm.verts.new((x, y, z)))
        bot_rings.append(ring)
    center_bot = bm.verts.new((0.0, -0.04, -0.21))

    # Top center fan
    for s in range(segs):
        s_next = (s + 1) % segs
        f = bm.faces.new((center_top, top_rings[0][s], top_rings[0][s_next]))
        f.material_index = 0

    # Top rings
    for r_idx in range(len(top_rings) - 1):
        r0 = top_rings[r_idx]
        r1 = top_rings[r_idx + 1]
        for s in range(segs):
            s_next = (s + 1) % segs
            f = bm.faces.new((r0[s], r1[s], r1[s_next], r0[s_next]))
            f.material_index = 0

    # Rim -> bottom rings (belly = material_index 1)
    prev_ring = top_rings[-1]
    for r_idx, b_ring in enumerate(bot_rings):
        for s in range(segs):
            s_next = (s + 1) % segs
            f = bm.faces.new((prev_ring[s], b_ring[s], b_ring[s_next], prev_ring[s_next]))
            f.material_index = 1
        prev_ring = b_ring

    # Bottom center fan
    last_ring = bot_rings[-1]
    for s in range(segs):
        s_next = (s + 1) % segs
        f = bm.faces.new((center_bot, last_ring[s_next], last_ring[s]))
        f.material_index = 1

    obj = utils.create_mesh_object('Shell', bm)
    obj.data.materials.append(mat_base)
    obj.data.materials.append(mat_belly)
    utils.shade_polygons(obj, smooth=True)
    return obj


def _add_scute_plate(bm, center_nx, center_ny, rx, ry, angles, height, bevel_h, mat_idx, rot_angle=0.0):
    """Add a raised, bevelled scute plate conformed to the carapace dome."""
    ca = math.cos(rot_angle)
    sa = math.sin(rot_angle)

    def map_pt(lx, ly, dz):
        rx_pt = lx * ca - ly * sa
        ry_pt = lx * sa + ly * ca
        nx = center_nx + rx_pt
        ny = center_ny + ry_pt
        # Clamp slightly inside unit disk for height evaluation
        r = math.hypot(nx, ny)
        enx, eny = (nx / r * 0.99, ny / r * 0.99) if r > 0.99 else (nx, ny)
        x, y = _shell_xy(nx, ny)
        z = _shell_height(enx, eny) - 0.04 * (min(1.0, r) ** 3) + dz
        return Vector((x, y, z))

    n = len(angles)
    # 3 concentric rings: skirt buried inside shell (-0.015), bevel base (+height*0.55), top bevel (+height)
    ring_skirt = []
    ring_mid = []
    ring_top = []
    for a in angles:
        ux = math.cos(a) * rx
        uy = math.sin(a) * ry
        ring_skirt.append(bm.verts.new(map_pt(ux * 1.06, uy * 1.06, -0.018)))
        ring_mid.append(bm.verts.new(map_pt(ux * 1.0, uy * 1.0, height * 0.52)))
        ring_top.append(bm.verts.new(map_pt(ux * 0.80, uy * 0.80, height)))

    # Center vertex slightly domed for crisp facet highlights
    c_vert = bm.verts.new(map_pt(0.0, 0.0, height + bevel_h))

    for i in range(n):
        j = (i + 1) % n
        f1 = bm.faces.new((ring_skirt[i], ring_skirt[j], ring_mid[j], ring_mid[i]))
        f2 = bm.faces.new((ring_mid[i], ring_mid[j], ring_top[j], ring_top[i]))
        f3 = bm.faces.new((ring_top[i], ring_top[j], c_vert))
        f1.material_index = mat_idx
        f2.material_index = mat_idx
        f3.material_index = mat_idx


def _add_scutes_to_shell(shell_obj, mat_scute, mat_rim):
    """Add 5 central + 8 lateral raised scutes and 18 marginal rim scutes to Shell."""
    bm = bmesh.new()
    bm.from_mesh(shell_obj.data)

    scute_idx = len(shell_obj.data.materials)
    shell_obj.data.materials.append(mat_scute)
    rim_idx = len(shell_obj.data.materials)
    shell_obj.data.materials.append(mat_rim)

    hex_angles = [i * math.tau / 6.0 + math.pi / 6.0 for i in range(6)]
    pent_angles = [i * math.tau / 5.0 + math.pi / 2.0 for i in range(5)]

    # 5 central vertebral scutes along midline (from front +ny to rear -ny)
    central_ny = [0.64, 0.32, 0.00, -0.32, -0.63]
    central_rx = [0.22, 0.25, 0.26, 0.24, 0.20]
    central_ry = [0.13, 0.145, 0.15, 0.145, 0.13]
    for ny, rx, ry in zip(central_ny, central_rx, central_ry):
        _add_scute_plate(bm, 0.0, ny, rx, ry, hex_angles, height=0.036, bevel_h=0.012, mat_idx=scute_idx)

    # 8 lateral costal scutes (4 per side)
    lateral_specs = [
        (0.42, 0.46, 0.22, 0.15, -0.22),
        (0.46, 0.14, 0.24, 0.16, -0.06),
        (0.45, -0.19, 0.23, 0.155, 0.10),
        (0.36, -0.50, 0.19, 0.14, 0.28),
    ]
    for nx, ny, rx, ry, rot in lateral_specs:
        for side in (-1.0, 1.0):
            _add_scute_plate(
                bm,
                side * nx,
                ny,
                rx,
                ry,
                pent_angles,
                height=0.030,
                bevel_h=0.010,
                mat_idx=scute_idx,
                rot_angle=side * rot,
            )

    # 18 marginal scutes forming a raised pale rim around the shell edge (tangentially oriented!)
    num_marginal = 18
    rect_angles = [math.radians(a) for a in (35, 145, 215, 325)]
    for i in range(num_marginal):
        ang = (i + 0.5) / num_marginal * math.tau
        # Leave tiny notch at front neck & rear tail
        if abs(math.sin(ang) - 1.0) < 0.03 or abs(math.sin(ang) + 1.0) < 0.03:
            continue
        nx = math.cos(ang) * 0.95
        ny = math.sin(ang) * 0.95
        _add_scute_plate(
            bm,
            nx,
            ny,
            0.045,
            0.135,
            rect_angles,
            height=0.018,
            bevel_h=0.005,
            mat_idx=rim_idx,
            rot_angle=ang,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(shell_obj.data)
    bm.free()
    shell_obj.data.update()
    # Keep scutes and shell clean; smooth carapace + flat-bevel look via subdiv/smooth
    utils.shade_polygons(shell_obj, smooth=True)


def _build_head_and_eyes(mat_skin, mat_scute, mat_eye, mat_belly):
    """Build Head (neck + head + top scales) and child Eye_L, Eye_R."""
    bm = bmesh.new()
    # Create high-res UV sphere and sculpt into neck + sea turtle head along +Y
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=0.22)
    for v in bm.verts:
        # Original sphere: y in [-0.22, +0.22]
        ny = v.co.y / 0.22  # -1 rear neck, +1 snout tip
        nx = v.co.x / 0.22
        nz = v.co.z / 0.22

        if ny < -0.15:
            # Neck tapering slightly into shell
            t = (-ny - 0.15) / 0.85
            rad_x = 0.155 + 0.035 * t
            rad_z = 0.135 + 0.02 * t
            v.co.x = nx * rad_x
            v.co.z = nz * rad_z - 0.02 * t
            v.co.y = -0.05 - t * 0.34
        else:
            # Head dome + tapered beak
            t = (ny + 0.15) / 1.15  # 0 at neck-head junction, 1 at beak tip
            beak = 1.0 - 0.48 * (t ** 1.7)
            brow = 0.025 * math.exp(-((t - 0.55) ** 2) * 18.0) * max(0.0, nz)
            cheek = 0.022 * math.exp(-((t - 0.42) ** 2) * 14.0) * abs(nx)
            v.co.x = nx * (0.175 * beak + cheek)
            v.co.z = nz * (0.155 * (1.0 - 0.36 * (t ** 1.8))) + brow - 0.015 * (t ** 2)
            v.co.y = -0.05 + t * 0.40

    # Add subtle dorsal head scale plates on top/back of head (seen by chase cam)
    for sy, sx, r in ((0.06, 0.0, 0.055), (0.16, -0.048, 0.042), (0.16, 0.048, 0.042), (0.23, 0.0, 0.038)):
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
        for v in res['verts']:
            v.co.z *= 0.35
            v.co.y *= 1.35
            v.co += Vector((sx, sy, 0.132 - sy * 0.12))
            for f in v.link_faces:
                f.material_index = 1

    head_obj = utils.create_mesh_object('Head', bm, location=(0.0, 0.74, 0.05))
    head_obj.data.materials.append(mat_skin)
    head_obj.data.materials.append(mat_scute)
    utils.shade_polygons(head_obj, smooth=True)

    # Eyes (glossy near-black spheres parented to Head)
    eyes = []
    for side, ename in ((-1.0, 'Eye_L'), (1.0, 'Eye_R')):
        ebm = bmesh.new()
        bmesh.ops.create_uvsphere(ebm, u_segments=14, v_segments=10, radius=0.044)
        for v in ebm.verts:
            v.co.x *= 0.72
            v.co.y *= 1.05
        eobj = utils.create_mesh_object(ename, ebm, material=mat_eye)
        eobj.parent = head_obj
        eobj.location = Vector((side * 0.118, 0.195, 0.038))
        utils.shade_polygons(eobj, smooth=True)
        eyes.append(eobj)

    return head_obj, eyes


def _build_front_flipper(side, name, mat_skin, mat_scute):
    """Build large wing-like front flipper with pivot at shoulder joint."""
    bm = bmesh.new()
    # Grid along span (u: 0 at shoulder -> 1 at tip) and chord (v: -1 trailing -> +1 leading)
    nu = 16
    nv = 10
    top_grid = []
    bot_grid = []

    for iu in range(nu + 1):
        u = iu / nu
        # Swept backward (-Y) and slightly arched upward (+Z)
        span_x = side * (u * 0.66)
        sweep_y = -0.34 * (u ** 1.35) + 0.06 * math.sin(u * math.pi)
        arch_z = 0.10 * math.sin(u * math.pi * 0.85) + 0.06 * u
        # Wing chord narrows at shoulder and tapers to pointed wingtip
        chord = 0.27 * math.sin(math.pow(u, 0.55) * math.pi * 0.88 + 0.22) * (1.0 - 0.55 * (u ** 3))
        thick = 0.052 * (1.0 - 0.78 * (u ** 0.9))

        t_row = []
        b_row = []
        for iv in range(nv + 1):
            w = (iv / nv) * 2.0 - 1.0  # -1 trailing edge, +1 leading edge
            # Airfoil thickness profile (thicker near leading edge w=+0.3)
            airfoil = math.sqrt(max(0.0, 1.0 - w * w)) * (0.85 + 0.22 * w)
            px = span_x
            py = sweep_y + w * chord * 0.5
            # Slight twist (leading edge pitched slightly up)
            pz_mid = arch_z + w * 0.018
            t_row.append(bm.verts.new((px, py, pz_mid + thick * airfoil)))
            b_row.append(bm.verts.new((px, py, pz_mid - thick * 0.75 * airfoil)))
        top_grid.append(t_row)
        bot_grid.append(b_row)

    # Connect top and bottom surfaces
    for iu in range(nu):
        for iv in range(nv):
            v00 = top_grid[iu][iv]
            v10 = top_grid[iu + 1][iv]
            v11 = top_grid[iu + 1][iv + 1]
            v01 = top_grid[iu][iv + 1]
            ft = bm.faces.new((v00, v10, v11, v01) if side > 0 else (v00, v01, v11, v10))
            ft.material_index = 1 if iv >= nv - 2 and iu >= 2 else 0

            b00 = bot_grid[iu][iv]
            b10 = bot_grid[iu + 1][iv]
            b11 = bot_grid[iu + 1][iv + 1]
            b01 = bot_grid[iu][iv + 1]
            fb = bm.faces.new((b00, b01, b11, b10) if side > 0 else (b00, b10, b11, b01))
            fb.material_index = 0

    # Stitch leading/trailing edge and root/tip caps
    for iu in range(nu):
        for iv_edge in (0, nv):
            t0, t1 = top_grid[iu][iv_edge], top_grid[iu + 1][iv_edge]
            b0, b1 = bot_grid[iu][iv_edge], bot_grid[iu + 1][iv_edge]
            flip = (iv_edge == 0) ^ (side < 0)
            bm.faces.new((t0, b0, b1, t1) if flip else (t0, t1, b1, b0))

    for iu_cap in (0, nu):
        for iv in range(nv):
            t0, t1 = top_grid[iu_cap][iv], top_grid[iu_cap][iv + 1]
            b0, b1 = bot_grid[iu_cap][iv], bot_grid[iu_cap][iv + 1]
            flip = (iu_cap == nu) ^ (side < 0)
            bm.faces.new((t0, t1, b1, b0) if flip else (t0, b0, b1, t1))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    obj = utils.create_mesh_object(name, bm, location=(side * 0.41, 0.25, -0.02))
    obj.data.materials.append(mat_skin)
    obj.data.materials.append(mat_scute)
    utils.shade_polygons(obj, smooth=True)
    return obj


def _build_rear_flipper(side, name, mat_skin, mat_scute):
    """Build smaller rounded rear paddle flipper with pivot at hip joint."""
    bm = bmesh.new()
    nu = 10
    nv = 8
    top_grid = []
    bot_grid = []

    for iu in range(nu + 1):
        u = iu / nu
        span_x = side * (0.04 + u * 0.20)
        sweep_y = -u * 0.30
        arch_z = -0.02 - 0.015 * math.sin(u * math.pi)
        chord = 0.22 * (0.55 + 0.75 * math.sin(u * math.pi * 0.85)) * (1.0 - 0.25 * u * u)
        thick = 0.038 * (1.0 - 0.72 * u)

        t_row = []
        b_row = []
        for iv in range(nv + 1):
            w = (iv / nv) * 2.0 - 1.0
            prof = math.sqrt(max(0.0, 1.0 - w * w))
            px = span_x + w * chord * 0.45 * side
            py = sweep_y + w * chord * 0.30
            t_row.append(bm.verts.new((px, py, arch_z + thick * prof)))
            b_row.append(bm.verts.new((px, py, arch_z - thick * 0.7 * prof)))
        top_grid.append(t_row)
        bot_grid.append(b_row)

    for iu in range(nu):
        for iv in range(nv):
            v00, v10, v11, v01 = top_grid[iu][iv], top_grid[iu + 1][iv], top_grid[iu + 1][iv + 1], top_grid[iu][iv + 1]
            ft = bm.faces.new((v00, v10, v11, v01) if side > 0 else (v00, v01, v11, v10))
            ft.material_index = 1 if iv == nv - 1 and iu >= 2 else 0
            b00, b10, b11, b01 = bot_grid[iu][iv], bot_grid[iu + 1][iv], bot_grid[iu + 1][iv + 1], bot_grid[iu][iv + 1]
            bm.faces.new((b00, b01, b11, b10) if side > 0 else (b00, b10, b11, b01))

    for iu in range(nu):
        for iv_edge in (0, nv):
            t0, t1 = top_grid[iu][iv_edge], top_grid[iu + 1][iv_edge]
            b0, b1 = bot_grid[iu][iv_edge], bot_grid[iu + 1][iv_edge]
            flip = (iv_edge == 0) ^ (side < 0)
            bm.faces.new((t0, b0, b1, t1) if flip else (t0, t1, b1, b0))

    for iu_cap in (0, nu):
        for iv in range(nv):
            t0, t1 = top_grid[iu_cap][iv], top_grid[iu_cap][iv + 1]
            b0, b1 = bot_grid[iu_cap][iv], bot_grid[iu_cap][iv + 1]
            flip = (iu_cap == nu) ^ (side < 0)
            bm.faces.new((t0, t1, b1, b0) if flip else (t0, b0, b1, t1))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    obj = utils.create_mesh_object(name, bm, location=(side * 0.23, -0.56, -0.05))
    obj.data.materials.append(mat_skin)
    obj.data.materials.append(mat_scute)
    utils.shade_polygons(obj, smooth=True)
    return obj


def _build_tail(mat_skin):
    """Build short tapered tail with pivot at tail base."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=12,
        radius1=0.075,
        radius2=0.015,
        depth=0.26,
    )
    for v in bm.verts:
        # Cone is along Z; rotate to point toward -Y
        y_old = v.co.y
        z_old = v.co.z
        v.co.y = -z_old - 0.11
        v.co.z = y_old * 0.65 - 0.01 * ((z_old + 0.13) / 0.26)
    obj = utils.create_mesh_object('Tail', bm, material=mat_skin, location=(0.0, -0.68, -0.06))
    utils.shade_polygons(obj, smooth=True)
    return obj


def _make_turtle_textures():
    """Generate realistic organic carapace keratin and reptilian scale textures."""
    sz = 256
    shell_rgba = [0.0] * (sz * sz * 4)
    shell_h = [0.0] * (sz * sz)
    skin_rgba = [0.0] * (sz * sz * 4)
    skin_h = [0.0] * (sz * sz)

    base_r, base_g, base_b = 0.725, 0.671, 0.384  # #B9AB62 sRGB approx
    dark_r, dark_g, dark_b = 0.231, 0.220, 0.094  # #3B3818
    skin_r, skin_g, skin_b = 0.651, 0.608, 0.345  # #A69B58

    for y in range(sz):
        v = y / sz
        for x in range(sz):
            u = x / sz
            # Radiating sunburst keratin streaks + subtle mottling
            ang = math.atan2(v - 0.5, u - 0.5)
            rad = math.hypot(u - 0.5, v - 0.5)
            streak = 0.5 + 0.5 * math.sin(ang * 24.0 + math.sin(rad * 18.0) * 1.4)
            mottle = 0.5 + 0.5 * math.sin(u * 31.0 + v * 23.0) * math.cos(u * 17.0 - v * 29.0)
            mix_k = 0.25 * streak + 0.18 * mottle
            idx = (y * sz + x) * 4
            shell_rgba[idx] = base_r * (1.0 - mix_k) + dark_r * mix_k
            shell_rgba[idx + 1] = base_g * (1.0 - mix_k) + dark_g * mix_k
            shell_rgba[idx + 2] = base_b * (1.0 - mix_k) + dark_b * mix_k
            shell_rgba[idx + 3] = 1.0
            shell_h[y * sz + x] = 0.5 + 0.35 * streak + 0.15 * mottle

            # Reptilian pebble scales for skin
            sc_u = u * 18.0
            sc_v = v * 18.0 + (0.5 if int(sc_u) % 2 else 0.0)
            du = (sc_u % 1.0) - 0.5
            dv = (sc_v % 1.0) - 0.5
            cell = max(0.0, 1.0 - math.hypot(du, dv) * 1.85)
            shade = 0.84 + 0.22 * cell
            skin_rgba[idx] = min(1.0, skin_r * shade)
            skin_rgba[idx + 1] = min(1.0, skin_g * shade)
            skin_rgba[idx + 2] = min(1.0, skin_b * shade)
            skin_rgba[idx + 3] = 1.0
            skin_h[y * sz + x] = cell

    shell_col = utils.make_image_rgba('Turtle_Shell_Col', sz, sz, shell_rgba)
    shell_norm = utils.make_normal_from_height('Turtle_Shell_Norm', sz, sz, shell_h, strength=1.8)
    skin_col = utils.make_image_rgba('Turtle_Skin_Col', sz, sz, skin_rgba)
    skin_norm = utils.make_normal_from_height('Turtle_Skin_Norm', sz, sz, skin_h, strength=2.4)
    return shell_col, shell_norm, skin_col, skin_norm


def build(export_dir, preview_dir=None):
    """Build and export turtle.glb."""
    random.seed(1401)
    utils.clean_scene()

    shell_col, shell_norm, skin_col, skin_norm = _make_turtle_textures()

    mat_shell_base = utils.make_material(
        'Mat_Shell_Base', '#B9AB62', roughness=0.42, metallic=0.08,
        color_image=shell_col, normal_image=shell_norm, normal_strength=0.65,
    )
    mat_shell_scute = utils.make_material(
        'Mat_Shell_Scute', '#3B3818', roughness=0.48, metallic=0.08,
        normal_image=shell_norm, normal_strength=0.55,
    )
    mat_shell_rim = utils.make_material('Mat_Shell_Rim', '#D8CD8D', roughness=0.48, metallic=0.05)
    mat_skin = utils.make_material(
        'Mat_Turtle_Skin', '#A69B58', roughness=0.50, metallic=0.05,
        color_image=skin_col, normal_image=skin_norm, normal_strength=0.60,
    )
    mat_belly = utils.make_material('Mat_Turtle_Belly', '#D8CD8D', roughness=0.62, metallic=0.02)
    mat_eye = utils.make_material('Mat_Turtle_Eye', '#141210', roughness=0.12, metallic=0.15)

    shell = _build_carapace_hull(mat_shell_base, mat_belly)
    _add_scutes_to_shell(shell, mat_shell_scute, mat_shell_rim)

    head, _ = _build_head_and_eyes(mat_skin, mat_shell_scute, mat_eye, mat_belly)
    fl = _build_front_flipper(-1.0, 'Flipper_FL', mat_skin, mat_shell_scute)
    fr = _build_front_flipper(1.0, 'Flipper_FR', mat_skin, mat_shell_scute)
    bl = _build_rear_flipper(-1.0, 'Flipper_BL', mat_skin, mat_shell_scute)
    br = _build_rear_flipper(1.0, 'Flipper_BR', mat_skin, mat_shell_scute)
    tail = _build_tail(mat_skin)

    for obj in (shell, head, fl, fr, bl, br, tail):
        utils.ensure_uvs(obj, mode='PLANAR_Z' if obj is shell else 'BOX', scale=1.1)

    # Scale whole model gently to match target size ~ 2.0 (L) x 1.9 (W) x 0.9 (H)
    _, _, sz, _ = utils.scene_bbox()
    target_w, target_l, target_h = 1.90, 2.00, 0.90
    s_vec = Vector((target_w / max(sz.x, 0.01), target_l / max(sz.y, 0.01), target_h / max(sz.z, 0.01)))

    for obj in (shell, head, fl, fr, bl, br, tail):
        obj.location.x *= s_vec.x
        obj.location.y *= s_vec.y
        obj.location.z *= s_vec.z
        obj.scale = s_vec
        utils.apply_rotation_scale(obj)
    for eobj in head.children:
        eobj.location.x *= s_vec.x
        eobj.location.y *= s_vec.y
        eobj.location.z *= s_vec.z
        eobj.scale = s_vec
        utils.apply_rotation_scale(eobj)

    # Parent moving nodes to Shell (pivot-preserving)
    for child in (head, fl, fr, bl, br, tail):
        loc = child.location.copy()
        child.parent = shell
        child.location = loc

    utils.recenter_scene_at_origin(shift_z=True)

    out_path = f'{export_dir}/turtle.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/turtle.png')
    return utils.inspect_glb(out_path)
