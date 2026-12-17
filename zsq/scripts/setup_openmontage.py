"""Install OpenMontage once per user. No model calls or changes to global npm/Python."""
from pathlib import Path
import os
import platform
import shutil
import subprocess
import sys

URL = "https://github.com/OpenMontageInc/OpenMontage.git"
BASE = Path.home()/".local/share/zsq"
OM = Path(os.environ.get("OPENMONTAGE_HOME") or BASE/"OpenMontage").expanduser().resolve()
IS_WIN = os.name == "nt"


def run(*cmd, cwd=OM):
    subprocess.run([str(x) for x in cmd], cwd=cwd, check=True)


def check_node(node):
    if not node or not Path(node).is_file():
        return False
    version = subprocess.check_output([str(node), "-v"], text=True).strip().lstrip("v")
    major, minor, patch = map(int, version.split("."))
    minimum = {22: (23, 4), 24: (22, 1), 26: (12, 1)}
    return major in minimum and (minor, patch) >= minimum[major]


def runtime():
    npm = shutil.which("npm.cmd" if IS_WIN else "npm")
    if not npm:
        raise SystemExit("Install Node.js and npm per OpenMontage README.")
    node = shutil.which("node")
    if not check_node(node):
        cpu = {"x86_64": "x64", "amd64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(platform.machine().lower())
        system = {"Windows": "win", "Darwin": "darwin", "Linux": "linux"}.get(platform.system())
        if not cpu or not system:
            raise SystemExit("Use a supported Node.js from the upstream README.")
        package = f"node-{system}-{cpu}"
        folder = BASE/"runtime"
        node = folder/"node_modules"/package/"bin"/("node.exe" if IS_WIN else "node")
        if not check_node(node):
            folder.mkdir(parents=True, exist_ok=True)
            run(npm, "install", "--prefix", folder, "--no-save", "--no-fund", "--no-audit",
                package + "@24.24.0", cwd=folder)
        if not check_node(node):
            raise SystemExit("Node.js version check failed.")
        os.environ["PATH"] = str(node.parent) + os.pathsep + os.environ["PATH"]
    # npm.cmd otherwise prefers its adjacent node.exe on Windows.
    cli = Path(npm).resolve().parent/"node_modules/npm/bin/npm-cli.js"
    return [node, cli] if IS_WIN and cli.exists() else [npm]


def main():
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10+ required.")
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise SystemExit(f"Install {tool} and add to PATH before continuing.")
    if not OM.exists():
        OM.parent.mkdir(parents=True, exist_ok=True)
        run("git", "clone", "--depth", "1", URL, OM, cwd=OM.parent)
    for f in ("AGENT_GUIDE.md", "skills/INDEX.md", "requirements.txt", "tools/video/video_compose.py",
              "remotion-composer/package.json"):
        if not (OM/f).is_file():
            raise SystemExit(f"Check existing OpenMontage path {OM}, missing {f}.")
    npm = runtime()
    vpy = OM/".venv"/("Scripts/python.exe" if IS_WIN else "bin/python")
    if not vpy.is_file():
        run(sys.executable, "-m", "venv", ".venv")
    check = ("import yaml, fastapi, google.genai, openai, tools.video.video_compose; "
             "from importlib.metadata import version; version('piper-tts')")
    if subprocess.run([vpy, "-c", check], cwd=OM, stderr=subprocess.DEVNULL).returncode:
        run(vpy, "-m", "pip", "install", "pip>=26.2.2")
        run(vpy, "-m", "pip", "install", "-r", "requirements.txt", "piper-tts")
    run(vpy, "-m", "pip", "check")
    run(vpy, "-c", check)
    composer = OM/"remotion-composer"
    if not (composer/"node_modules/remotion/package.json").is_file():
        run(*npm, "install", "--no-fund", "--no-audit", cwd=composer)
    run(*npm, "ls", "--depth=0", cwd=composer)
    run("node", "-e", "require('remotion');require('esbuild').transformSync('let x=1');console.log(process.version)", cwd=composer)
    if not (OM/".env").exists() and (OM/".env.example").exists():
        shutil.copyfile(OM/".env.example", OM/".env")
    run(vpy, Path(__file__).with_name("verify_compose.py").resolve())
    print("OpenMontage:", OM, "node:", shutil.which("node"))


if __name__ == "__main__":
    main()
