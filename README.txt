Turtle Trash Dash - Self-Contained Bundle
========================================

How to Play (with 3D GLB Models):
1. Double-click play.bat (recommended), OR run any static HTTP server in this folder:
      python -m http.server 8765
2. Open:
      http://localhost:8765/index.html
   (Opening via file:// blocks GLB loading due to browser CORS restrictions.)

Press C in-game to toggle between 2D side-view and 3D Chase Cam.

Contents:
- index.html / turtle_trash_dash.html : Game client (uses local lib/ Three.js r128)
- preview_r128.html                   : Offline Three.js r128 viewer for all 52 GLBs
- play.bat                            : Windows one-click local server & browser launcher
- lib/                                : Local Three.js r128 + GLTFLoader.js (works offline)
- export/                             : 52 Three.js r128-compatible .glb assets
- previews/                           : 52 rendered Blender preview PNGs
- blender/                            : Modular bpy generator scripts (build_all.py)

Rebuild All 3D Assets in Blender:
  blender -b --python-exit-code 1 -P blender/build_all.py
