#!/usr/bin/env python3
"""
video-to-pdf converter
Detects scene changes in a screen recording, transcribes audio per segment,
and builds a PDF with screenshot + transcript for each segment.
"""

import argparse
import os
import sys
import subprocess
import tempfile
import json
from pathlib import Path

# ── CLI ─────────────────────────────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser(description="Convert lecture video to PDF")
    p.add_argument("--input",        required=True,  help="Path to video file")
    p.add_argument("--output",       default="output.pdf", help="Output PDF path")
    p.add_argument("--model",        default="small", help="Whisper model size")
    p.add_argument("--threshold",    type=float, default=0.85, help="Scene change sensitivity (0-1)")
    p.add_argument("--min-duration", type=float, default=10.0, help="Minimum segment seconds")
    p.add_argument("--lang",         default=None, help="Force language (e.g. zh, en)")
    return p.parse_args()

# ── SCENE DETECTION ─────────────────────────────────────────────────────────

def detect_scene_changes(video_path: str, threshold: float, min_duration: float) -> list[float]:
    """
    Sample frames with OpenCV to find timestamps where the scene changes.
    Returns a sorted list of timestamps in seconds (including 0.0 as the first).
    """
    print(f"[1/4] Detecting scene changes (threshold={threshold})...")

    try:
        import cv2
    except ImportError:
        print("WARNING: opencv-python-headless not installed; using one segment.")
        duration = get_video_duration(video_path)
        return [0.0, duration or 60.0]

    duration = get_video_duration(video_path)
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print("WARNING: Could not open video with OpenCV; using one segment.")
        return [0.0, duration or 60.0]

    timestamps = [0.0]
    reference = None
    sample_interval = 1.0
    next_sample = 0.0
    diff_threshold = max(0.02, (1.0 - threshold) * 0.30)

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        ts = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        if ts + 0.001 < next_sample:
            continue
        next_sample = ts + sample_interval

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, (320, 180), interpolation=cv2.INTER_AREA)

        if reference is None:
            reference = gray
            continue

        diff = cv2.absdiff(gray, reference).mean() / 255.0
        if diff >= diff_threshold and ts - timestamps[-1] >= min_duration:
            timestamps.append(ts)
            reference = gray

    cap.release()

    if duration and (duration - timestamps[-1]) >= min_duration:
        timestamps.append(duration)
    elif duration:
        timestamps[-1] = duration  # ensure last timestamp is end of video

    print(f"    Found {len(timestamps)-1} segments")
    return timestamps


def get_video_duration(video_path: str):
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration",
           "-of", "json", video_path]
    result = subprocess.run(cmd, capture_output=True, text=True)
    try:
        data = json.loads(result.stdout)
        return float(data["format"]["duration"])
    except Exception:
        return None

# ── FRAME EXTRACTION ────────────────────────────────────────────────────────

def extract_frame(video_path: str, timestamp: float, out_path: str):
    """Extract a single frame at the given timestamp."""
    try:
        import cv2
    except ImportError:
        cv2 = None

    if cv2 is not None:
        cap = cv2.VideoCapture(video_path)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_POS_MSEC, max(timestamp, 0.0) * 1000.0)
            ok, frame = cap.read()
            cap.release()
            if ok:
                cv2.imwrite(out_path, frame)
                return

    cmd = [
        "ffmpeg", "-ss", str(timestamp), "-i", video_path,
        "-vframes", "1", "-q:v", "2", "-y", out_path
    ]
    subprocess.run(cmd, capture_output=True)


def extract_segment_frames(video_path: str, timestamps: list[float], tmpdir: str) -> list[str]:
    """
    For each segment [t_start, t_end), extract a representative frame
    at 30% into the segment (avoids transition artifacts).
    """
    print("[2/4] Extracting representative frames...")
    frame_paths = []
    for i in range(len(timestamps) - 1):
        t_start = timestamps[i]
        t_end   = timestamps[i + 1]
        # Pick frame at 30% into the segment
        t_repr  = t_start + (t_end - t_start) * 0.3
        out_path = os.path.join(tmpdir, f"frame_{i:04d}.jpg")
        extract_frame(video_path, t_repr, out_path)
        frame_paths.append(out_path)
        print(f"    Segment {i+1}: {t_start:.1f}s → {t_end:.1f}s  (frame at {t_repr:.1f}s)")
    return frame_paths

# ── AUDIO TRANSCRIPTION ─────────────────────────────────────────────────────

def transcribe_segments(video_path: str, timestamps: list[float], tmpdir: str,
                         model_name: str, lang) -> list[str]:
    """
    Extract audio for each segment and transcribe with Whisper.
    Returns list of transcription strings.
    """
    print(f"[3/4] Transcribing audio with Whisper ({model_name})...")
    try:
        import whisper
    except ImportError:
        print("ERROR: openai-whisper not installed. Run: pip install openai-whisper --break-system-packages")
        sys.exit(1)

    model = whisper.load_model(model_name)
    transcripts = []

    for i in range(len(timestamps) - 1):
        t_start = timestamps[i]
        t_end   = timestamps[i + 1]
        duration = t_end - t_start

        # Extract audio segment
        audio_path = os.path.join(tmpdir, f"audio_{i:04d}.wav")
        cmd = [
            "ffmpeg", "-ss", str(t_start), "-t", str(duration),
            "-i", video_path, "-ar", "16000", "-ac", "1",
            "-y", audio_path
        ]
        subprocess.run(cmd, capture_output=True)

        # Transcribe
        options = {"fp16": False}
        if lang:
            options["language"] = lang

        result = model.transcribe(audio_path, **options)
        text = result["text"].strip()
        detected_lang = result.get("language", "?")

        if not text:
            text = "[No speech detected]"

        transcripts.append(text)
        print(f"    Segment {i+1} [{detected_lang}]: {text[:60]}{'...' if len(text)>60 else ''}")

    return transcripts

# ── PDF GENERATION ──────────────────────────────────────────────────────────

def build_pdf(frame_paths: list[str], transcripts: list[str], output_path: str):
    """Build the PDF: each page = screenshot (top) + transcript text (bottom)."""
    print("[4/4] Building PDF...")
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import cm
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib import colors
        from reportlab.platypus import (SimpleDocTemplate, Image, Paragraph,
                                         Spacer, HRFlowable, PageBreak)
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from PIL import Image as PILImage
    except ImportError as e:
        print(f"ERROR: Missing package: {e}. Run: pip install reportlab Pillow --break-system-packages")
        sys.exit(1)

    # Try to register a CJK-compatible font for Chinese support
    cjk_font_registered = False
    cjk_font_paths = [
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
    ]
    for font_path in cjk_font_paths:
        if os.path.exists(font_path):
            try:
                pdfmetrics.registerFont(TTFont("CJK", font_path))
                cjk_font_registered = True
                print(f"    Using CJK font: {font_path}")
                break
            except Exception:
                continue

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=1.5*cm, rightMargin=1.5*cm,
        topMargin=1.5*cm, bottomMargin=1.5*cm,
    )

    page_w, page_h = A4
    usable_w = page_w - 3*cm

    styles = getSampleStyleSheet()
    body_font = "CJK" if cjk_font_registered else "Helvetica"
    text_style = ParagraphStyle(
        "transcript",
        parent=styles["Normal"],
        fontName=body_font,
        fontSize=10,
        leading=15,
        textColor=colors.HexColor("#2d2d2d"),
        spaceBefore=6,
        spaceAfter=6,
    )
    seg_label_style = ParagraphStyle(
        "label",
        parent=styles["Normal"],
        fontName=body_font,
        fontSize=8,
        textColor=colors.HexColor("#888888"),
    )

    story = []

    for i, (frame_path, transcript) in enumerate(zip(frame_paths, transcripts)):
        # Segment label
        story.append(Paragraph(f"Segment {i+1}", seg_label_style))
        story.append(Spacer(1, 0.2*cm))

        # Screenshot (scaled to usable width, max 60% of page height)
        if os.path.exists(frame_path):
            with PILImage.open(frame_path) as img:
                img_w, img_h = img.size
            scale = usable_w / img_w
            disp_w = usable_w
            disp_h = img_h * scale
            max_h = page_h * 0.55
            if disp_h > max_h:
                disp_h = max_h
                disp_w = img_w * (max_h / img_h)
            story.append(Image(frame_path, width=disp_w, height=disp_h))
        else:
            story.append(Paragraph("[Frame not available]", text_style))

        story.append(Spacer(1, 0.3*cm))

        # Transcript text
        safe_text = transcript.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        story.append(Paragraph(safe_text, text_style))

        # Divider + page break between segments
        if i < len(frame_paths) - 1:
            story.append(Spacer(1, 0.4*cm))
            story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cccccc")))
            story.append(PageBreak())

    doc.build(story)
    print(f"    PDF saved to: {output_path}")

# ── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    args = parse_args()

    if not os.path.exists(args.input):
        print(f"ERROR: Video file not found: {args.input}")
        sys.exit(1)

    # Ensure output directory exists
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        # 1. Detect scene changes
        timestamps = detect_scene_changes(args.input, args.threshold, args.min_duration)

        if len(timestamps) < 2:
            print("WARNING: No scene changes detected. Try lowering --threshold.")
            timestamps = [0.0, get_video_duration(args.input) or 60.0]

        n_segments = len(timestamps) - 1
        print(f"    Processing {n_segments} segment(s)...")

        # 2. Extract frames
        frame_paths = extract_segment_frames(args.input, timestamps, tmpdir)

        # 3. Transcribe
        transcripts = transcribe_segments(args.input, timestamps, tmpdir,
                                           args.model, args.lang)

        # 4. Build PDF
        build_pdf(frame_paths, transcripts, args.output)

    print(f"\n✓ Done! {n_segments} segments → {args.output}")


if __name__ == "__main__":
    main()
