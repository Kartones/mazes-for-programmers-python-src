#!/bin/bash
# Compiles a Quake .map file into a playable .bsp, using ericw-tools.
# Usage: compile_map.sh <path to .map file> <folder with the texture .wad files>

set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "Usage: $0 <path to .map file> <folder with the texture .wad files>"
  exit 1
fi

MAP_FILE="$1"
WAD_PATH="$2"
BSP_FILE="${MAP_FILE%.map}.bsp"

if [ ! -f "$MAP_FILE" ]; then
  echo "Map file not found: $MAP_FILE"
  exit 1
fi

if ! ls "$WAD_PATH"/*.wad > /dev/null 2>&1; then
  echo "No .wad file found at $WAD_PATH. Run 'make quake-textures quake_path=<path to Quake>' first"
  exit 1
fi

# vis and light write their log files into the current folder
cd "$(dirname "$MAP_FILE")"

# qbsp only writes this file for some maps, so one from a previous compile can be stale
rm -f "${MAP_FILE%.map}.texinfo"

qbsp -leaktest -wadpath "$WAD_PATH" "$MAP_FILE" "$BSP_FILE"
vis "$BSP_FILE"
light "$BSP_FILE"

echo "Compiled map: $BSP_FILE"
