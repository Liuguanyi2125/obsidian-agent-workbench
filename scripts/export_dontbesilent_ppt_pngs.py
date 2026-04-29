#!/usr/bin/env python3
"""Export the dontbesilent Hangzhou PPT as local PNG screenshots only.

This script uses Microsoft PowerPoint's rendered PNG export and then renames
the raster images to slide-001.png ... slide-393.png. It does not export PDF,
SVG, EMF, HTML, or editable slide files.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "原始资料" / "dontbesilent杭州线下课PPT"
LOCAL_PPT = RAW_DIR / "dontbesilent 4月杭州线下课 PPT_方源.pptx"
SOURCE_PPT = Path(
    "/Users/fangyuan/Library/Containers/com.tencent.xinWeChat/Data/Documents/"
    "xwechat_files/wxid_z3bsmue9xcpa12_4b76/msg/file/2026-04/"
    "dontbesilent 4月杭州线下课 PPT_方源.pptx"
)
ATTACHMENT_DIR = ROOT / "附件" / "dontbesilent杭州线下课PPT"
EXPECTED_SLIDES = 393


def ensure_source() -> Path:
    if LOCAL_PPT.exists():
        return LOCAL_PPT
    if not SOURCE_PPT.exists():
        raise FileNotFoundError(f"Missing PPT: {LOCAL_PPT} and {SOURCE_PPT}")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE_PPT, LOCAL_PPT)
    return LOCAL_PPT


def export_with_powerpoint(ppt_path: Path, export_root: Path) -> None:
    script = r'''
on run argv
  set pptPath to item 1 of argv
  set outPath to item 2 of argv
  set expectedSlides to (item 3 of argv) as integer
  with timeout of 7200 seconds
    tell application "Microsoft PowerPoint"
      if (count slide show windows) > 0 then
        exit slide show (slideshow view of slide show window 1)
      end if
      activate
      open POSIX file pptPath
      set thePresentation to active presentation
      set theSettings to slide show settings of thePresentation
      set starting slide of theSettings to 1
      set ending slide of theSettings to expectedSlides
      set show with presenter of theSettings to false
      set showWindow to run slide show theSettings
      delay 2
      set showView to slideshow view of showWindow
      go to first slide showView
      repeat with slideIndex from 1 to expectedSlides
        delay 0.2
        set captureBounds to bounds of showWindow
        set leftPos to item 1 of captureBounds
        set topPos to item 2 of captureBounds
        set captureWidth to (item 3 of captureBounds) - leftPos
        set captureHeight to (item 4 of captureBounds) - topPos
        set paddedIndex to text -3 thru -1 of ("000" & slideIndex as text)
        set outFile to outPath & "/slide-" & paddedIndex & ".png"
        do shell script "/usr/sbin/screencapture -x -R" & leftPos & "," & topPos & "," & captureWidth & "," & captureHeight & " " & quoted form of outFile
        if slideIndex < expectedSlides then go to next slide showView
      end repeat
      exit slide show showView
      close thePresentation saving no
    end tell
  end timeout
end run
'''
    subprocess.run(
        ["osascript", "-e", script, str(ppt_path), str(export_root), str(EXPECTED_SLIDES)],
        check=True,
    )


def image_number(path: Path) -> int:
    numbers = re.findall(r"\d+", path.stem)
    if not numbers:
        return 10**9
    return int(numbers[-1])


def collect_exported_pngs(export_root: Path) -> list[Path]:
    pngs = [
        path
        for path in export_root.rglob("*")
        if path.is_file() and path.suffix.lower() == ".png"
    ]
    return sorted(pngs, key=image_number)


def main() -> None:
    ppt_path = ensure_source()
    ATTACHMENT_DIR.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="dontbesilent-ppt-png-", dir=ROOT / "outputs") as tmp:
        export_root = Path(tmp)
        export_with_powerpoint(ppt_path, export_root)
        pngs = collect_exported_pngs(export_root)
        if len(pngs) != EXPECTED_SLIDES:
            raise RuntimeError(f"Expected {EXPECTED_SLIDES} PNGs, got {len(pngs)} in {export_root}")

        for index, source in enumerate(pngs, start=1):
            target = ATTACHMENT_DIR / f"slide-{index:03d}.png"
            if target.exists():
                target.unlink()
            shutil.move(str(source), target)

    forbidden = {".pptx", ".ppt", ".pdf", ".svg", ".emf", ".html", ".htm"}
    bad_files = [
        path
        for path in ATTACHMENT_DIR.rglob("*")
        if path.is_file() and path.suffix.lower() in forbidden
    ]
    if bad_files:
        listing = "\n".join(str(path.relative_to(ROOT)) for path in bad_files[:20])
        raise RuntimeError(f"Forbidden editable/vector artifacts found:\n{listing}")

    print(f"Exported PNG screenshots: {EXPECTED_SLIDES}")
    print(f"Output dir: {ATTACHMENT_DIR.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
