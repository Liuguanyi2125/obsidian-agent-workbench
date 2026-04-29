#!/usr/bin/env bash
set -euo pipefail
ROOT="/Users/fangyuan/Documents/New project"
cd "$ROOT"
source .venv-video-to-pdf/bin/activate
export PATH="$ROOT/tools:$PATH"
mkdir -p outputs/bili_ppt_charts/pdfs outputs/bili_ppt_charts/logs
while IFS= read -r video; do
  base="$(basename "$video" .mp4)"
  pdf="outputs/bili_ppt_charts/pdfs/${base}.pdf"
  log="outputs/bili_ppt_charts/logs/${base}.log"
  if [[ -s "$pdf" ]]; then
    echo "exists: $pdf"
    continue
  fi
  echo "=== converting: $video ==="
  python3 "/Users/fangyuan/Documents/New project/skills/video-to-pdf/scripts/convert.py" \
    --input "$video" \
    --output "$pdf" \
    --model small \
    --threshold 0.85 \
    --min-duration 10 \
    --lang zh </dev/null 2>&1 | tee "$log"
done < <(find outputs/bili_ppt_charts/videos -maxdepth 1 -type f -name '*.mp4' | sort)
