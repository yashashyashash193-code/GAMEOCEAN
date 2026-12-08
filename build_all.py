"""Master build script for Turtle Trash Dash 3D assets (headless Blender)."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import turtle
import angler
import jelly
import orbs
import trash
import pillars


BUDGETS = {
    'turtle.glb': (6000, 9000),
    'angler.glb': (4000, 6000),
    'jelly_blue.glb': (1, 1500),
    'jelly_pink.glb': (1, 1500),
    'orb_shield.glb': (1, 800),
    'orb_surge.glb': (1, 800),
    'orb_cleanup.glb': (1, 800),
    'orb_magnet.glb': (1, 800),
    'orb_whale.glb': (1, 800),
    'orb_eel.glb': (1, 800),
    'orb_shark.glb': (1, 800),
    'bag_white.glb': (1, 1200),
    'bag_black.glb': (1, 1200),
    'bag_blue.glb': (1, 1200),
    'bottle_red.glb': (1, 900),
    'bottle_blue.glb': (1, 900),
    'bottle_yellow.glb': (1, 900),
    'can_red.glb': (1, 700),
    'can_green.glb': (1, 700),
    'can_blue.glb': (1, 700),
    'can_orange.glb': (1, 700),
    'net.glb': (1, 2500),
    'ring.glb': (1, 600),
}
for th in ('reef', 'kelp', 'open', 'cave', 'twilight', 'tunnel', 'wreck', 'abyss'):
    BUDGETS[f'pillar_{th}.glb'] = (1, 1200)


def main():
    ROOT = os.path.dirname(HERE)
    export_dir = os.path.join(ROOT, 'export')
    preview_dir = os.path.join(ROOT, 'previews')
    os.makedirs(export_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    render_previews = '--no-previews' not in sys.argv
    pdir = preview_dir if render_previews else None

    results = []
    results.append(turtle.build(export_dir, pdir))
    results.append(angler.build(export_dir, pdir))
    results.extend(jelly.build(export_dir, pdir))
    results.extend(orbs.build(export_dir, pdir))
    results.extend(trash.build(export_dir, pdir))
    results.extend(pillars.build(export_dir, pdir))

    # Phase 2 tunnel dressing kit & realistic extra assets
    if '--phase1-only' not in sys.argv:
        import dressing
        import realistic_extras
        for prop in ('crystal_cluster', 'lava_vent', 'coral_branch', 'kelp_strand', 'wreck_rib', 'rock_stalactite'):
            BUDGETS[f'{prop}.glb'] = (1, 800)
        for extra in (
            'cup_plastic', 'tire', 'barrel_toxic', 'foam_box', 'mask_medical',
            'straw_bundle', 'jug_detergent', 'buoy_broken', 'jelly_amber',
            'seagrass_clump', 'shark_ally', 'anchor_rust', 'brain_coral',
            'tube_sponge', 'hydrothermal_smoker',
        ):
            BUDGETS[f'{extra}.glb'] = (1, 2200)
        results.extend(dressing.build(export_dir, pdir))
        results.extend(realistic_extras.build(export_dir, pdir))

    print('\n' + '=' * 108)
    print(f"{'FILE':<22} {'TRIS':>7} {'BUDGET':>12} {'SIZE(KB)':>9} {'GLTF BBOX (X, Y, Z)':>26} {'STATUS':>12}")
    print('-' * 108)

    failures = []
    for r in results:
        fn = r['file']
        tris = r['tris']
        lo, hi = BUDGETS.get(fn, (1, 99999))
        size_kb = r['size_kb']
        bad_exts = r['bad_exts']
        ok_tris = lo <= tris <= hi
        ok_size = size_kb < 1500.0
        ok_ext = len(bad_exts) == 0
        status = 'PASS' if (ok_tris and ok_size and ok_ext) else 'FAIL'
        if status != 'PASS':
            failures.append((fn, tris, (lo, hi), size_kb, bad_exts))
        bstr = f"({r['gltf_size_xyz'][0]:.2f}, {r['gltf_size_xyz'][1]:.2f}, {r['gltf_size_xyz'][2]:.2f})"
        print(f"{fn:<22} {tris:>7} {f'{lo}-{hi}':>12} {size_kb:>9.1f} {bstr:>26} {status:>12}")

    print('=' * 108)
    print(f'Total exported GLBs: {len(results)} | Failures: {len(failures)}')
    if failures:
        for f in failures:
            print('FAILURE:', f)
        sys.exit(1)


if __name__ == '__main__':
    main()
