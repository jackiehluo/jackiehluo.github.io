#!/usr/bin/env bash
set -euo pipefail

if [ $# -ne 2 ]; then
  echo "usage: scripts/add_photo.sh <original photo> <substack image id>" >&2
  exit 1
fi

original=$1
id=$2
out="$(cd "$(dirname "$0")/.." && pwd)/static/img/writing"
mkdir -p "$out"
rm -f "$out/$id"-*.jpg

for size in "848x" "1456x" "3200x3200"; do
  tmp=$(mktemp --suffix=.jpg)
  convert "$original[0]" -auto-orient -colorspace sRGB -resize "${size}>" \
    -strip -interlace Plane -sampling-factor 4:2:0 -quality 82 "$tmp"
  dims=$(identify -format '%wx%h' "$tmp")
  mv "$tmp" "$out/$id-$dims.jpg"
  chmod 644 "$out/$id-$dims.jpg"
done

ls -1 "$out/$id"-*.jpg
