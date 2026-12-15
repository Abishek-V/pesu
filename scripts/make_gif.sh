#!/bin/sh
# Turn a screen recording (.mov/.mp4) into a small README GIF.
# Usage: scripts/make_gif.sh INPUT.mov OUTPUT.gif [WIDTH] [FPS]
# Needs ffmpeg (brew install ffmpeg). Uses a per-clip palette so Tamil text stays sharp.
set -eu

if [ $# -lt 2 ]; then
    echo "usage: $0 INPUT.mov OUTPUT.gif [WIDTH=900] [FPS=12]" >&2
    exit 2
fi
in=$1
out=$2
width=${3:-900}
fps=${4:-12}
filters="fps=${fps},scale=${width}:-1:flags=lanczos"

mkdir -p "$(dirname "$out")"
ffmpeg -v error -y -i "$in" \
    -vf "${filters},split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5" \
    "$out"
echo "Wrote $out ($(du -h "$out" | cut -f1))"
