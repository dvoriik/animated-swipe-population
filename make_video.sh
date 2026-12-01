#!/usr/bin/env bash
# Vyrenderuje snímky a složí MP4 + GIF.
set -euo pipefail
rm -rf frames && mkdir -p out
python3 render.py frames
ffmpeg -v error -y -framerate 30 -i frames/f%04d.png \
  -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p -movflags +faststart out/czechia_50pct_line.mp4
ffmpeg -v error -y -framerate 30 -i frames/f%04d.png \
  -vf "fps=15,scale=720:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=256:stats_mode=diff[p];[b][p]paletteuse=dither=sierra2_4a" \
  out/czechia_50pct_line.gif
echo "hotovo: out/czechia_50pct_line.mp4, out/czechia_50pct_line.gif"
