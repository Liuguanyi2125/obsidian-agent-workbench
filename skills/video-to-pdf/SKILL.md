---
name: video-to-pdf
description: >
  Converts a lecture or presentation screen-recording video into a structured PDF.
  The PDF interleaves slide screenshots with the transcribed speech for each segment.
  Use this skill whenever the user uploads or references a video file (.mp4, .mov, .mkv, .webm, .avi)
  and wants it converted to a PDF, notes, or transcript — especially for lecture recordings,
  tutorial videos, online courses, screencasts, or any video where someone talks through slides.
  Also trigger when the user says things like "把视频转成PDF", "video to notes", "extract slides",
  "transcribe my video", or "make a document from this video".
---

# Video → PDF Skill

Converts a screen-recording video into a PDF where each section contains:
1. A screenshot of the slide/screen at that point
2. The transcribed speech for that segment (auto language detection)

---

## Dependencies

Install before running (check first with `which ffmpeg`, `python3 -c "import whisper"`):

```bash
# ffmpeg (frame/audio extraction)
apt-get install -y ffmpeg 2>/dev/null || brew install ffmpeg

# Python packages
pip install openai-whisper reportlab Pillow opencv-python-headless --break-system-packages
```

> **Note**: First-time Whisper run downloads a model (~140MB for `small`, ~1.5GB for `large`).
> Use `small` for speed, `medium` or `large` for accuracy on noisy/accented audio.

---

## Workflow

### Step 1 — Locate the video file

Use the absolute path of the video file provided by the user. If the user has only
described the file, ask for or locate the exact path before proceeding.

### Step 2 — Run the conversion script

```bash
python3 "/Users/fangyuan/Documents/New project/skills/video-to-pdf/scripts/convert.py" \
  --input  "/absolute/path/to/VIDEO_FILENAME" \
  --output "/absolute/path/to/output.pdf" \
  --model  small \
  --threshold 0.85
```

Parameters:
| Flag | Default | Description |
|------|---------|-------------|
| `--input` | required | Path to video file |
| `--output` | `output.pdf` | Output PDF path |
| `--model` | `small` | Whisper model: `tiny`, `small`, `medium`, `large` |
| `--threshold` | `0.85` | Scene-change sensitivity (0–1). Higher = less sensitive. Try 0.80–0.92 for screen recordings |
| `--min-duration` | `10` | Minimum segment length in seconds (avoids tiny spurious segments) |
| `--lang` | auto | Force language (e.g. `zh`, `en`). Leave empty for auto-detection |

### Step 3 — Present the file

Once the script finishes, provide the absolute path to the generated PDF.
Always report: number of segments found, total duration processed, detected language.

---

## Tuning Tips

- **Too many segments** (every minor mouse movement triggers a new one): raise `--threshold` toward 0.92
- **Too few segments** (whole video = one segment): lower `--threshold` toward 0.75
- **Bad transcription**: switch to `--model medium` or `--model large`
- **Chinese + English mixed**: Whisper handles this well with auto-detection; no extra flags needed
- **Very long video (>1hr)**: Processing may take 10–20 min. Inform the user upfront.

---

## Edge Cases

- **Silent video**: Script will produce segments with "[No speech detected]" as the transcript
- **No visible slide changes**: All audio gets attributed to one screenshot — tell the user the video may not have distinguishable scene changes
- **Corrupted video**: ffmpeg will error; surface the error message to the user
- **Very short segments (<10s)**: Merged with adjacent segment by default (see `--min-duration`)
