"""Run in the OpenMontage root with its Python. Use only disposable local clips."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile


def main():
    sys.path.insert(0, str(Path.cwd()))
    from tools.video.video_compose import VideoCompose

    with tempfile.TemporaryDirectory(prefix="zsq-check-") as folder:
        cuts = []
        for color in ("red", "blue"):
            src = Path(folder)/(color + ".mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            f"color=c={color}:size=320x180:rate=30:duration=0.5",
                            "-pix_fmt", "yuv420p", "-c:v", "libx264", str(src)], check=True)
            cuts.append(dict(source=str(src), in_seconds=0, out_seconds=0.5))
        output = str(Path(folder)/"joined.mp4")
        edl = {"cuts": cuts, "metadata": {"compose_target": {"width": 320, "height": 180}}}
        result = VideoCompose().execute(dict(operation="compose", edit_decisions=edl, output_path=output))
        if not result.success:
            raise RuntimeError(result.error)
        data = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "stream=width,height,duration", "-of", "json", output]))
        v = data["streams"][0]
        if (v["width"], v["height"]) != (320, 180) or abs(float(v["duration"])-1) > 0.09:
            raise RuntimeError(data)
        pixels = subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", output,
                        "-vf", "scale=1:1", "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
        if not pixels or pixels[0] < 180 or pixels[-1] < 180 or pixels[2] > 90 or pixels[-3] > 90:
            raise RuntimeError("Unexpected first or last frame")
        print("OpenMontage VideoCompose OK:", v, "frames", len(pixels)//3)


if __name__ == "__main__":
    main()
