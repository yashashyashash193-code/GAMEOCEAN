"""Obstacle builder: themed underwater tunnel pillars (pillar_<theme>.glb)."""

import math
import random
import bpy
import bmesh
from mathutils import Vector
import utils


PILLAR_THEMES = [
    ('reef', '#2D6A88', '#FF7A66'),
    ('kelp', '#1D4D3E', '#88E878'),
    ('open', '#1B465E', '#77D8EE'),
    ('cave', '#1B2C4C', '#4EF0FF'),
    ('twilight', '#182644', '#55BBFF'),
    ('tunnel', '#26171B', '#FF6B22'),
    ('wreck', '#362B22', '#8CE8D0'),
    ('abyss', '#0E1424', '#48C8FF'),
]


def _make_pillar_textures(theme, wall_hex):
    """Generate rock strata / metal hull surface detail & normal map."""
    sz = 128
    h = wall_hex.lstrip('#')
    br, bg, bb = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    rgba = [0.0] * (sz * sz * 4)
    heights = [0.0] * (sz * sz)
    is_metal = theme == 'wreck'
    for y in range(sz):
        v = y / sz
        for x in range(sz):
            u = x / sz
            if is_metal:
                panel = 0.0 if (abs((u * 3.0) % 1.0 - 0.5) > 0.45 or abs((v * 4.0) % 1.0 - 0.5) > 0.45) else 1.0
                rust = 0.5 + 0.5 * math.sin(u * 29.0 + v * 19.0) * math.cos(v * 31.0 - u * 13.0)
                k = 0.72 + 0.35 * rust - 0.25 * (1.0 - panel)
                ht = panel * 0.7 + rust * 0.3
            else:
                strata = 0.5 + 0.5 * math.sin(v * 26.0 + math.sin(u * 12.0) * 1.5)
                grain = 0.5 + 0.5 * math.sin(u * 47.0 + v * 53.0) * math.cos(u * 37.0 - v * 29.0)
                k = 0.76 + 0.28 * strata + 0.16 * grain
                ht = 0.65 * strata + 0.35 * grain
            idx = (y * sz + x) * 4
            rgba[idx] = min(1.0, br * k)
            rgba[idx + 1] = min(1.0, bg * k)
            rgba[idx + 2] = min(1.0, bb * k)
            rgba[idx + 3] = 1.0
            heights[y * sz + x] = ht
    col_img = utils.make_image_rgba(f'Pillar_{theme}_Col', sz, sz, rgba)
    norm_img = utils.make_normal_from_height(f'Pillar_{theme}_Norm', sz, sz, heights, strength=2.4)
    return col_img, norm_img


def _build_pillar_theme(theme, wall_hex, accent_hex, idx, export_dir, preview_dir):
    rng = random.Random(4100 + idx * 37)
    utils.clean_scene()

    is_metal = theme == 'wreck'
    col_img, norm_img = _make_pillar_textures(theme, wall_hex)
    mat_wall = utils.make_material(
        f'Mat_Pillar_{theme}_Wall',
        wall_hex,
        roughness=0.68 if is_metal else 0.85,
        metallic=0.38 if is_metal else 0.06,
        color_image=col_img,
        normal_image=norm_img,
        normal_strength=0.85,
    )
    mat_accent = utils.make_material(
        f'Mat_Pillar_{theme}_Accent',
        accent_hex,
        roughness=0.25,
        metallic=0.10,
        emissive_hex=accent_hex,
        emissive_scale=1.0,
    )

    bm = bmesh.new()
    segs = 9 if not is_metal else 8
    levels = 12
    height = 13.4
    z_bot = -height * 0.5

    # Tapered column: ~1.76 wide at bottom -> ~1.44 wide at top
    rings = []
    for lv in range(levels + 1):
        t = lv / levels  # 0 bottom -> 1 top
        z = z_bot + t * height
        r_base = 0.88 * (1.0 - 0.18 * t)
        # Subtle recessed groove around middle (z ~ 0) for the glowing accent band
        if abs(z) < 0.42:
            r_base *= 0.94
        # Slight strata step for rock themes, cleaner beam flanges for wreck
        if is_metal:
            flange = 0.04 if lv in (2, 4, 8, 10) else 0.0
            r_base += flange
        rv = []
        for s in range(segs):
            a = s / segs * math.tau + (0.08 * (lv % 2) if not is_metal else 0.0)
            # Vary the surface subtly without breaking the clean silhouette
            surf_jit = rng.uniform(-0.045, 0.045) if not is_metal else rng.uniform(-0.015, 0.015)
            r = r_base + surf_jit
            rv.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        rings.append(rv)

    for lv in range(levels):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[lv][s], rings[lv][sn], rings[lv + 1][sn], rings[lv + 1][s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    col_obj = utils.create_mesh_object('Pillar_Column', bm, material=mat_wall)
    utils.ensure_uvs(col_obj, mode='CYLINDER', scale=0.3)
    utils.shade_polygons(col_obj, smooth=False)

    # Glowing accent ring around the middle + subtle surface veins/crystals/barnacles
    abm = bmesh.new()
    a_segs = 12
    r_in = 0.78
    r_out = 0.92
    h_ring = 0.16
    ring_bi, ring_ti, ring_bo, ring_to = [], [], [], []
    for s in range(a_segs):
        a = s / a_segs * math.tau
        ca, sa = math.cos(a), math.sin(a)
        ring_bi.append(abm.verts.new((ca * r_in, sa * r_in, -h_ring)))
        ring_ti.append(abm.verts.new((ca * r_in, sa * r_in, h_ring)))
        ring_bo.append(abm.verts.new((ca * r_out, sa * r_out, -h_ring * 0.72)))
        ring_to.append(abm.verts.new((ca * r_out, sa * r_out, h_ring * 0.72)))

    for s in range(a_segs):
        sn = (s + 1) % a_segs
        abm.faces.new((ring_bo[s], ring_bo[sn], ring_to[sn], ring_to[s]))
        abm.faces.new((ring_to[s], ring_to[sn], ring_ti[sn], ring_ti[s]))
        abm.faces.new((ring_bi[s], ring_bi[sn], ring_bo[sn], ring_bo[s]))

    # Theme-specific glowing surface veins / cracks / barnacles
    for k in range(6):
        ang = k * math.tau / 6.0 + rng.uniform(-0.2, 0.2)
        vz = rng.uniform(-3.8, 3.8)
        if abs(vz) < 0.6:
            vz += 1.2 if vz >= 0 else -1.2
        r_surf = 0.92 * (1.0 - 0.16 * ((vz - z_bot) / height))
        if theme in ('tunnel', 'abyss', 'cave'):
            # Glowing vertical fissure strip
            res = bmesh.ops.create_cube(abm, size=1.0)
            for v in res['verts']:
                v.co.x *= 0.08
                v.co.y *= 0.09
                v.co.z *= rng.uniform(0.7, 1.3)
                v.co += Vector((math.cos(ang) * r_surf, math.sin(ang) * r_surf, vz))
        else:
            # Glowing coral/barnacle/moss node
            res = bmesh.ops.create_icosphere(abm, subdivisions=1, radius=0.11)
            for v in res['verts']:
                v.co.z *= 1.4
                v.co += Vector((math.cos(ang) * r_surf, math.sin(ang) * r_surf, vz))

    acc_obj = utils.create_mesh_object('Pillar_Accent', abm, material=mat_accent)
    utils.shade_polygons(acc_obj, smooth=False)
    acc_obj.parent = col_obj

    # Keep origin centered at (0,0,0) (center of pillar's height)
    out_path = f'{export_dir}/pillar_{theme}.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/pillar_{theme}.png')
    return utils.inspect_glb(out_path)


def build(export_dir, preview_dir=None):
    """Build and export all 8 pillar_<theme>.glb obstacles."""
    results = []
    for idx, (theme, wall_hex, accent_hex) in enumerate(PILLAR_THEMES):
        results.append(_build_pillar_theme(theme, wall_hex, accent_hex, idx, export_dir, preview_dir))
    return results
