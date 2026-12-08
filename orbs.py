"""Collectible builder: power-up orb family (orb_*.glb)."""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix
import utils


ORB_SPECS = [
    ('shield', '#6EC8FF', '#EAF7FF', '#1F5588'),
    ('surge', '#FFD75A', '#FFF8D8', '#7A5408'),
    ('cleanup', '#78EB96', '#EAFFF0', '#166634'),
    ('magnet', '#FF78C8', '#FFEAF7', '#781D52'),
    ('whale', '#5A82FF', '#E8F0FF', '#192E7A'),
    ('eel', '#78F0FF', '#EAFCFF', '#0D5E70'),
    ('shark', '#96AFCD', '#F0F6FC', '#23354C'),
]


def _build_shared_core(mat_core, mat_band):
    """Build shared faceted gem orb core (1.2 diameter) with equatorial rim."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.58)
    for f in bm.faces:
        f.material_index = 0

    # Shared beveled equatorial gem collar (family signature)
    segs = 16
    r_out = 0.60
    r_in = 0.54
    h = 0.055
    ring_bot_o, ring_top_o, ring_bot_i, ring_top_i = [], [], [], []
    for i in range(segs):
        a = i / segs * math.tau
        ca, sa = math.cos(a), math.sin(a)
        ring_bot_o.append(bm.verts.new((ca * r_out, sa * r_out, -h)))
        ring_top_o.append(bm.verts.new((ca * r_out, sa * r_out, h)))
        ring_bot_i.append(bm.verts.new((ca * r_in, sa * r_in, -h * 1.4)))
        ring_top_i.append(bm.verts.new((ca * r_in, sa * r_in, h * 1.4)))

    for i in range(segs):
        j = (i + 1) % segs
        for quad in (
            (ring_bot_o[i], ring_bot_o[j], ring_top_o[j], ring_top_o[i]),
            (ring_top_o[i], ring_top_o[j], ring_top_i[j], ring_top_i[i]),
            (ring_bot_i[i], ring_bot_i[j], ring_bot_o[j], ring_bot_o[i]),
        ):
            f = bm.faces.new(quad)
            f.material_index = 1

    obj = utils.create_mesh_object('Core', bm)
    obj.data.materials.append(mat_core)
    obj.data.materials.append(mat_band)
    utils.shade_polygons(obj, smooth=False)  # faceted gem look!
    return obj


def _extrude_quad_strip(bm, inner_pts, outer_pts, y_back, y_front, mat_idx=0):
    """Extrude a clean non-bridging quad strip between inner_pts and outer_pts on +/-Y faces."""
    n = len(inner_pts)
    for sign in (-1.0, 1.0):
        yb = sign * y_back
        yf = sign * y_front
        ib = [bm.verts.new((px, yb, pz)) for px, pz in inner_pts]
        ob = [bm.verts.new((px, yb, pz)) for px, pz in outer_pts]
        if_ = [bm.verts.new((px, yf, pz)) for px, pz in inner_pts]
        of_ = [bm.verts.new((px, yf, pz)) for px, pz in outer_pts]

        for i in range(n - 1):
            if sign > 0:
                bm.faces.new((if_[i], of_[i], of_[i + 1], if_[i + 1])).material_index = mat_idx
                bm.faces.new((ib[i], ib[i + 1], ob[i + 1], ob[i])).material_index = mat_idx
                bm.faces.new((ob[i], ob[i + 1], of_[i + 1], of_[i])).material_index = mat_idx
                bm.faces.new((ib[i], if_[i], if_[i + 1], ib[i + 1])).material_index = mat_idx
            else:
                bm.faces.new((if_[i], if_[i + 1], of_[i + 1], of_[i])).material_index = mat_idx
                bm.faces.new((ib[i], ob[i], ob[i + 1], ib[i + 1])).material_index = mat_idx
                bm.faces.new((ob[i], of_[i], of_[i + 1], ob[i + 1])).material_index = mat_idx
                bm.faces.new((ib[i], ib[i + 1], if_[i + 1], if_[i])).material_index = mat_idx

        # End caps at i=0 and i=n-1
        if sign > 0:
            bm.faces.new((ib[0], ob[0], of_[0], if_[0])).material_index = mat_idx
            bm.faces.new((ib[-1], if_[-1], of_[-1], ob[-1])).material_index = mat_idx
        else:
            bm.faces.new((ib[0], if_[0], of_[0], ob[0])).material_index = mat_idx
            bm.faces.new((ib[-1], ob[-1], of_[-1], if_[-1])).material_index = mat_idx


def _extrude_2d_poly(bm, pts_xz, y_back, y_front, mat_idx=0):
    """Extrude a convex 2D polygon in (X, Z) from y_back to y_front onto both +/-Y faces."""
    for sign in (-1.0, 1.0):
        yb = sign * y_back
        yf = sign * y_front
        v_back = [bm.verts.new((px, yb, pz)) for px, pz in pts_xz]
        v_front = [bm.verts.new((px, yf, pz)) for px, pz in pts_xz]

        if sign > 0:
            f_front = bm.faces.new(v_front)
            f_back = bm.faces.new(list(reversed(v_back)))
        else:
            f_front = bm.faces.new(list(reversed(v_front)))
            f_back = bm.faces.new(v_back)
        f_front.material_index = mat_idx
        f_back.material_index = mat_idx

        n = len(pts_xz)
        for i in range(n):
            j = (i + 1) % n
            if sign > 0:
                fs = bm.faces.new((v_back[i], v_back[j], v_front[j], v_front[i]))
            else:
                fs = bm.faces.new((v_back[j], v_back[i], v_front[i], v_front[j]))
            fs.material_index = mat_idx


def _build_emblem(kind, mat_emblem, mat_contrast):
    """Build raised 3D emblem geometry on +/-Y faces from convex pieces/quad strips (no concave n-gons)."""
    bm = bmesh.new()
    yb, yf = 0.50, 0.63

    if kind == 'shield':
        outer = [
            (0.0, 0.25), (0.21, 0.18), (0.19, -0.04),
            (0.11, -0.18), (0.0, -0.26), (-0.11, -0.18),
            (-0.19, -0.04), (-0.21, 0.18),
        ]
        inner = [
            (0.0, 0.18), (0.14, 0.12), (0.12, -0.03),
            (0.0, -0.18), (-0.12, -0.03), (-0.14, 0.12),
        ]
        _extrude_2d_poly(bm, outer, yb, yf - 0.03, mat_idx=1)
        _extrude_2d_poly(bm, inner, yb, yf + 0.01, mat_idx=0)

    elif kind == 'surge':
        # Split lightning bolt into 2 convex triangles so zero concave bridging!
        tri_top = [(0.07, 0.27), (-0.16, 0.00), (0.05, 0.00)]
        tri_bot = [(-0.05, 0.02), (0.16, 0.02), (-0.08, -0.27)]
        _extrude_2d_poly(bm, tri_top, yb, yf, mat_idx=0)
        _extrude_2d_poly(bm, tri_bot, yb, yf, mat_idx=0)

    elif kind == 'cleanup':
        # 3 clean curved arc segments built with quad strips + triangle arrowheads
        for i in range(3):
            a0 = i * math.tau / 3.0 + 0.28
            a1 = a0 + 1.38
            steps = 4
            inner_pts, outer_pts = [], []
            for s in range(steps + 1):
                a = a0 + (a1 - a0) * (s / steps)
                inner_pts.append((math.cos(a) * 0.12, math.sin(a) * 0.12))
                outer_pts.append((math.cos(a) * 0.21, math.sin(a) * 0.21))
            _extrude_quad_strip(bm, inner_pts, outer_pts, yb, yf, mat_idx=0)
            # Arrowhead triangle at a1
            tip_a = a1 + 0.34
            head = [
                (math.cos(a1 - 0.05) * 0.08, math.sin(a1 - 0.05) * 0.08),
                (math.cos(a1 - 0.05) * 0.25, math.sin(a1 - 0.05) * 0.25),
                (math.cos(tip_a) * 0.165, math.sin(tip_a) * 0.165),
            ]
            _extrude_2d_poly(bm, head, yb, yf, mat_idx=0)
        _extrude_2d_poly(bm, [(0.0, 0.07), (0.07, 0.0), (0.0, -0.07), (-0.07, 0.0)], yb, yf + 0.015, mat_idx=1)

    elif kind == 'magnet':
        # Clean U-arch built as a continuous quad strip (never bridges across the U gap!)
        steps = 8
        inner_pts = [(-0.10, -0.13)]
        outer_pts = [(-0.20, -0.13)]
        for i in range(steps, -1, -1):
            a = math.pi * (i / steps)
            inner_pts.append((math.cos(a) * 0.10, math.sin(a) * 0.11 + 0.04))
            outer_pts.append((math.cos(a) * 0.20, math.sin(a) * 0.20 + 0.04))
        inner_pts.append((0.10, -0.13))
        outer_pts.append((0.20, -0.13))
        _extrude_quad_strip(bm, inner_pts, outer_pts, yb, yf, mat_idx=0)
        # Silver/contrast magnet pole tips
        for sx in (-1.0, 1.0):
            tip = [(sx * 0.20, -0.13), (sx * 0.10, -0.13), (sx * 0.10, -0.24), (sx * 0.20, -0.24)]
            if sx < 0:
                tip = list(reversed(tip))
            _extrude_2d_poly(bm, tip, yb, yf + 0.008, mat_idx=1)

    elif kind == 'whale':
        # Convex stem + left & right fluke blades (zero concave n-gon!)
        stem = [(-0.04, -0.24), (0.04, -0.24), (0.05, 0.04), (-0.05, 0.04)]
        fluke_r = [(0.0, -0.02), (0.24, 0.18), (0.14, 0.23), (-0.02, 0.06)]
        fluke_l = [(0.02, 0.06), (-0.14, 0.23), (-0.24, 0.18), (0.0, -0.02)]
        for piece in (stem, fluke_r, fluke_l):
            _extrude_2d_poly(bm, piece, yb, yf, mat_idx=0)

    elif kind == 'eel':
        # 3 connected zig-zag bars built via quad strip
        pts_l = [(-0.15, 0.25), (0.04, 0.10), (-0.12, -0.03), (0.05, -0.16), (-0.12, -0.27)]
        pts_r = [(-0.06, 0.28), (0.15, 0.12), (-0.01, -0.01), (0.17, -0.14), (-0.04, -0.29)]
        _extrude_quad_strip(bm, pts_l, pts_r, yb, yf, mat_idx=0)

    elif kind == 'shark':
        # Curved dorsal fin built as 2-segment quad + tip triangle + wave base
        fin_bot = [(-0.20, -0.16), (0.18, -0.16), (0.11, 0.04), (-0.04, 0.04)]
        fin_top = [(-0.04, 0.04), (0.11, 0.04), (0.08, 0.26)]
        _extrude_2d_poly(bm, fin_bot, yb, yf, mat_idx=0)
        _extrude_2d_poly(bm, fin_top, yb, yf, mat_idx=0)
        base = [(-0.23, -0.17), (0.23, -0.17), (0.23, -0.24), (-0.23, -0.24)]
        _extrude_2d_poly(bm, base, yb, yf - 0.02, mat_idx=1)

    obj = utils.create_mesh_object('Emblem', bm)
    obj.data.materials.append(mat_emblem)
    obj.data.materials.append(mat_contrast)
    utils.shade_polygons(obj, smooth=False)
    return obj


def build(export_dir, preview_dir=None):
    """Build and export all 7 orb_*.glb power-up pickups."""
    results = []
    for name, core_hex, emblem_hex, band_hex in ORB_SPECS:
        utils.clean_scene()

        mat_core = utils.make_material(
            f'Mat_Orb_{name}_Core',
            core_hex,
            roughness=0.18,
            metallic=0.25,
            emissive_hex=core_hex,
            emissive_scale=0.85,
        )
        mat_band = utils.make_material(
            f'Mat_Orb_{name}_Rim',
            band_hex,
            roughness=0.28,
            metallic=0.35,
            emissive_hex=core_hex,
            emissive_scale=0.25,
        )
        mat_emblem = utils.make_material(
            f'Mat_Orb_{name}_Emblem',
            emblem_hex,
            roughness=0.15,
            metallic=0.10,
            emissive_hex=emblem_hex,
            emissive_scale=1.0,
        )

        core = _build_shared_core(mat_core, mat_band)
        emblem = _build_emblem(name, mat_emblem, mat_band)
        emblem.parent = core

        out_path = f'{export_dir}/orb_{name}.glb'
        utils.export_glb(out_path)
        if preview_dir:
            utils.render_preview(f'{preview_dir}/orb_{name}.png')
        results.append(utils.inspect_glb(out_path))
    return results
