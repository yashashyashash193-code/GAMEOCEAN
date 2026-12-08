"""Collectible builder: translucent moon jellyfish (jelly_blue.glb, jelly_pink.glb)."""

import math
import random
import bpy
import bmesh
from mathutils import Vector
import utils


def _build_bell(mat_bell):
    """Build scalloped translucent moon-jelly bell centered at (0,0,0)."""
    bm = bmesh.new()
    segs = 28
    rings = 10
    radius = 0.70
    bell_h = 0.48

    top_v = bm.verts.new((0.0, 0.0, bell_h))
    ring_verts = []

    for r in range(1, rings + 1):
        u = r / rings  # 0..1 from apex to rim
        theta = u * (math.pi * 0.56)  # wraps slightly inward at rim
        rad = math.sin(theta) * radius
        z = math.cos(theta) * bell_h - 0.03
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            # Subtle 8-lobe moon-jelly scallop near the rim
            scallop = 0.038 * (u ** 3) * math.cos(a * 8.0)
            rv.append(bm.verts.new((math.cos(a) * (rad + scallop * 0.4), math.sin(a) * (rad + scallop * 0.4), z + scallop)))
        ring_verts.append(rv)

    # Outer dome faces
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((top_v, ring_verts[0][s], ring_verts[0][sn]))

    for r in range(rings - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ring_verts[r][s], ring_verts[r + 1][s], ring_verts[r + 1][sn], ring_verts[r][sn]))

    # Thin inner bell lip (3 inward rings for nice rim refraction/glow look without heavy tris)
    inner_rings = []
    for k in range(1, 3):
        f = k / 2.0
        rv = []
        for s in range(segs):
            a = s / segs * math.tau
            outer_p = ring_verts[-1][s].co
            rad_in = math.hypot(outer_p.x, outer_p.y) * (1.0 - 0.22 * f)
            z_in = outer_p.z + 0.09 * f
            rv.append(bm.verts.new((math.cos(a) * rad_in, math.sin(a) * rad_in, z_in)))
        inner_rings.append(rv)

    prev = ring_verts[-1]
    for ir in inner_rings:
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((prev[s], ir[s], ir[sn], prev[sn]))
        prev = ir

    obj = utils.create_mesh_object('Bell', bm, material=mat_bell)
    utils.shade_polygons(obj, smooth=True)
    return obj


def _build_gonads(mat_gonad):
    """Build iconic 4-leaf moon-jelly gonad ring visible inside the translucent bell."""
    bm = bmesh.new()
    # 4 horseshoe/clover lobes + connecting central ring
    for k in range(4):
        base_a = k * math.tau / 4.0 + math.pi / 4.0
        cx = math.cos(base_a) * 0.20
        cy = math.sin(base_a) * 0.20
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.115)
        for v in res['verts']:
            v.co.z *= 0.42
            v.co.x *= 1.15
            # Rotate lobe outward
            ca, sa = math.cos(base_a), math.sin(base_a)
            rx = v.co.x * ca - v.co.y * sa
            ry = v.co.x * sa + v.co.y * ca
            v.co = Vector((cx + rx, cy + ry, 0.16 + v.co.z))

    # Inner circular canal ring
    segs = 20
    r_maj = 0.22
    r_min = 0.022
    ring = []
    for i in range(segs):
        a = i / segs * math.tau
        c_pt = Vector((math.cos(a) * r_maj, math.sin(a) * r_maj, 0.14))
        rad_dir = Vector((math.cos(a), math.sin(a), 0.0))
        up_dir = Vector((0.0, 0.0, 1.0))
        sec = []
        for j in range(5):
            b = j / 5.0 * math.tau
            sec.append(bm.verts.new(c_pt + (rad_dir * math.cos(b) + up_dir * math.sin(b)) * r_min))
        ring.append(sec)

    for i in range(segs):
        inext = (i + 1) % segs
        for j in range(5):
            jn = (j + 1) % 5
            bm.faces.new((ring[i][j], ring[inext][j], ring[inext][jn], ring[i][jn]))

    obj = utils.create_mesh_object('Gonads', bm, material=mat_gonad)
    utils.shade_polygons(obj, smooth=True)
    return obj


def _build_tentacles(mat_tentacle, seed):
    """Build 7 trailing wavy tentacles + 4 frilly oral arms hanging toward -Z."""
    rng = random.Random(seed)
    bm = bmesh.new()

    # 7 thin outer marginal tentacles hanging down to z ~ -1.42
    n_tent = 7
    for i in range(n_tent):
        ang = i / n_tent * math.tau + rng.uniform(-0.15, 0.15)
        r_start = 0.56
        steps = 7
        length = rng.uniform(1.12, 1.38)
        phase = rng.uniform(0.0, math.tau)
        prev_ring = None
        for s in range(steps + 1):
            t = s / steps
            rad_t = 0.024 * (1.0 - 0.65 * t)
            wiggle_x = math.sin(t * 4.5 + phase) * 0.065 * t
            wiggle_y = math.cos(t * 4.0 + phase) * 0.065 * t
            cx = math.cos(ang) * (r_start * (1.0 - 0.25 * t)) + wiggle_x
            cy = math.sin(ang) * (r_start * (1.0 - 0.25 * t)) + wiggle_y
            cz = -0.04 - t * length
            rv = []
            for k in range(4):
                ka = k / 4.0 * math.tau
                rv.append(bm.verts.new((cx + math.cos(ka) * rad_t, cy + math.sin(ka) * rad_t, cz)))
            if prev_ring is not None:
                for k in range(4):
                    kn = (k + 1) % 4
                    bm.faces.new((prev_ring[k], prev_ring[kn], rv[kn], rv[k]))
            prev_ring = rv

    # 4 frilly central oral arms (ribbon-like ruffled strips)
    for i in range(4):
        ang = i * math.tau / 4.0 + 0.35
        steps = 8
        length = rng.uniform(0.92, 1.12)
        phase = rng.uniform(0.0, math.tau)
        prev_pair = None
        for s in range(steps + 1):
            t = s / steps
            w = 0.075 * math.sin(t * math.pi * 0.85 + 0.25) * (1.0 + 0.35 * math.sin(t * 14.0))
            cx = math.cos(ang) * (0.12 + 0.08 * t) + math.sin(t * 5.0 + phase) * 0.05
            cy = math.sin(ang) * (0.12 + 0.08 * t) + math.cos(t * 4.2 + phase) * 0.05
            cz = 0.02 - t * length
            nx = -math.sin(ang + t * 1.6)
            ny = math.cos(ang + t * 1.6)
            v0 = bm.verts.new((cx - nx * w, cy - ny * w, cz))
            v1 = bm.verts.new((cx + nx * w, cy + ny * w, cz))
            if prev_pair is not None:
                bm.faces.new((prev_pair[0], v0, v1, prev_pair[1]))
            prev_pair = (v0, v1)

    obj = utils.create_mesh_object('Tentacles', bm, material=mat_tentacle)
    utils.shade_polygons(obj, smooth=True)
    return obj


def _build_variant(name, bell_hex, gonad_hex, tent_emissive_hex, seed, export_dir, preview_dir):
    utils.clean_scene()

    mat_bell = utils.make_material(
        f'Mat_Jelly_{name}_Bell',
        bell_hex,
        roughness=0.18,
        alpha=0.75,
        emissive_hex=bell_hex,
        emissive_scale=0.65,
        backface_culling=False,
    )
    mat_gonad = utils.make_material(
        f'Mat_Jelly_{name}_Gonad',
        gonad_hex,
        roughness=0.25,
        alpha=0.92,
        emissive_hex=gonad_hex,
        emissive_scale=1.0,
        backface_culling=True,
    )
    mat_tent = utils.make_material(
        f'Mat_Jelly_{name}_Tentacle',
        '#EDF6FF',
        roughness=0.28,
        alpha=0.65,
        emissive_hex=tent_emissive_hex,
        emissive_scale=0.45,
        backface_culling=False,
    )

    bell = _build_bell(mat_bell)
    gonads = _build_gonads(mat_gonad)
    tentacles = _build_tentacles(mat_tent, seed)

    # Origin stays at bell center (0,0,0) so game Y-squash scales the bell naturally
    gonads.parent = bell
    tentacles.parent = bell

    out_path = f'{export_dir}/jelly_{name}.glb'
    utils.export_glb(out_path)
    if preview_dir:
        utils.render_preview(f'{preview_dir}/jelly_{name}.png')
    return utils.inspect_glb(out_path)


def build(export_dir, preview_dir=None):
    """Build and export jelly_blue.glb and jelly_pink.glb."""
    results = []
    results.append(_build_variant('blue', '#88CCFF', '#4499FF', '#B8E2FF', 2101, export_dir, preview_dir))
    results.append(_build_variant('pink', '#FF88DD', '#FF3FB4', '#FFC2EE', 2102, export_dir, preview_dir))
    return results
