#!/bin/bash
# Re-render every sprite sheet with Blender's Python module (bpy), then pack them into assets/.
# Run from the repository root:  bash tools/blender/render_all.sh
set -e
OUT=build/render
mkdir -p "$OUT"
for f in ore accord union syndicate; do
  echo "Rendering $f..."
  python tools/blender/render_assets.py "$f" "$OUT/$f" 40
done
RENDER_DIR="$OUT" python tools/blender/pack.py assets
echo "Done. Atlases written to assets/."
