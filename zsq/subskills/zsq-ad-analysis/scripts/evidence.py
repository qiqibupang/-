"""Extract proof frames without changing the source. Times relative to first video frame."""
import argparse
import csv
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from PIL import Image, ImageDraw


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("--out", required=True, type=Path, help="New directory")
    p.add_argument("--cut", type=float, help="Center of cut in seconds; otherwise sample first 3 s")
    p.add_argument("--window", type=float, default=0.2, help="Seconds on each side of a cut")
    p.add_argument("--ffmpeg", help="Path to local ffmpeg executable")
    a = p.parse_args()
    src = a.video.resolve()
    dest = a.out.resolve()
    if not src.is_file() or dest.exists():
        p.error("Input must be a local file and output must be a new directory")
    exe = a.ffmpeg or shutil.which("ffmpeg")
    if not exe:
        runtime = Path.home()/".local/share/zsq/runtime/ad-analysis/imageio_ffmpeg/binaries"
        local = sorted(runtime.glob("ffmpeg-win-x86_64-*.exe")) if sys.platform == "win32" else []
        if len(local) == 1:
            exe = str(local[0])
    if not exe:
        try:
            from imageio_ffmpeg import get_ffmpeg_exe
            exe = get_ffmpeg_exe()
        except (ImportError, RuntimeError):
            p.error("Supply an existing FFmpeg executable with --ffmpeg")
    if a.cut is None:
        span = "trim=end=3,select='if(isnan(prev_selected_t),1,gt(floor(t*6),floor(prev_selected_t*6)))'"
    else:
        if not (math.isfinite(a.cut) and a.cut >= 0 and 0 < a.window <= 3):
            p.error("Expected non-negative cut time and 0 < window <= 3")
        span = f"trim=start={max(0, a.cut-a.window):.9f}:end={a.cut+a.window:.9f}"
    vf = f"setpts=PTS-STARTPTS,{span},showinfo,scale='min(960,iw)':'min(960,ih)':force_original_aspect_ratio=decrease"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as work:
        tmp = Path(work)
        cmd = [exe, "-nostdin", "-hide_banner", "-loglevel", "info", "-nostats", "-n",
               "-protocol_whitelist", "file", "-i", str(src), "-map", "0:v:0",
               "-vf", vf, "-fps_mode", "passthrough", "-frames:v", "49", str(tmp/"f%03d.png")]
        proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                              encoding="utf-8", errors="replace")
        if proc.returncode:
            p.error(proc.stderr[-900:])
        frames = sorted(tmp.glob("f*.png"))
        if not frames:
            p.error("No frames in that interval. Check the cut time.")
        if len(frames) > 48:
            p.error("Too many frames. Use a smaller --window and split the interval.")
        times = re.findall(r"Parsed_showinfo[^\n]*?\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:\s*([0-9.eE+-]+)", proc.stderr)
        if len(times) != len(frames):
            p.error("Cannot verify frame timestamps. Inspect FFmpeg showinfo support.")
        cols = min(len(frames), 6)
        sheet = Image.new("RGB", (cols*192, math.ceil(len(frames)/cols)*232), "#16171A")
        draw = ImageDraw.Draw(sheet)
        with (tmp/"times.csv").open("w", encoding="utf-8", newline="") as f:
            rows = csv.writer(f)
            rows.writerow(["file", "relative_pts_seconds"])
            for i, (img, t) in enumerate(zip(frames, times)):
                rows.writerow([img.name, t])
                x, y = i % cols * 192, i // cols * 232
                with Image.open(img) as im:
                    im.thumbnail((188, 206))
                    sheet.paste(im, (x+(192-im.width)//2, y+(206-im.height)//2))
                draw.text((x+6, y+208), f"{img.stem}   {float(t):.6f} s", fill="white")
        sheet.save(tmp/"sheet.jpg", quality=94)
        dest.mkdir()
        for file in tmp.iterdir():
            file.rename(dest/file.name)
        print(f"{len(frames)} frames -> {dest}")


if __name__ == "__main__":
    main()
