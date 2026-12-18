"""Install zsq and its per-user session entry. Requires Python 3.10+."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
START, END = "<!-- zsq:begin -->", "<!-- zsq:end -->"
ENGINE = {"references/" + key + ".md" for key in
          ("blender", "engine", "unreal", "ue-implementation", "cocos")}


def media_text(text):
    start = text.index("## 工程与预演")
    end = text.index("## 回复方式", start)
    text = text[:start] + text[end:]
    text = text.replace("OpenMontage、UE、Cocos 或 Blender", "OpenMontage")
    return text.replace("- Unreal 相关见上表 UE 规则。\n", "")


def session_entry(home, host):
    path = home / ("CLAUDE.md" if host == "claude" else "AGENTS.md")
    override = home / "AGENTS.override.md"
    if host == "codex" and override.exists() and override.read_text(encoding="utf-8-sig").strip():
        path = override
    prior = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    if prior.count(START) != prior.count(END) or prior.count(START) > 1 or prior.find(START) > prior.find(END):
        raise RuntimeError(f"Check existing markers in {path}")
    if START in prior:
        left, rest = prior.split(START)
        prior = left + rest.split(END, 1)[1]
    skill = (home / "skills/zsq/SKILL.md").resolve().as_posix()
    if host == "claude":
        entry = '@' + ('~/.claude/skills/zsq/SKILL.md' if home == Path.home()/'.claude' else skill.replace(' ', '\\ '))
    else:
        entry = f"每个新会话在首次处理任务前读取并应用用户级技能 `{skill}`。"
    block = f"{START}\n{entry}\n按本轮任务读取 zsq 中匹配的子技能，切换任务时重新选择。用户当前要求优先。\n{END}\n"
    # Keep independent instructions, including content added after previous installs.
    return path, block + prior.lstrip("\r\n")


def install(home, host, media):
    home = home.expanduser().resolve()
    dest = home / "skills/zsq"
    if dest.is_symlink() or (dest.resolve() == ROOT and media and (ROOT/"references/engine.md").exists()):
        raise RuntimeError("Use a separate checkout for a media-only install or linked destination.")
    path, text = session_entry(home, host)
    if media and any((dest / key).exists() for key in ENGINE):
        raise RuntimeError(f"{dest} already contains full project rules. Use a clean destination to avoid deleting them.")
    files = [f for f in ROOT.rglob("*") if f.is_file() and
             f.suffix in {".md", ".yaml", ".py"} and not f.is_symlink()
             and f.relative_to(ROOT).parts[0] in {"SKILL.md", "agents", "subskills", "references", "scripts"}]
    for src in files:
        key = src.relative_to(ROOT)
        if media and key.as_posix() in ENGINE:
            continue
        target = dest / key
        if not target.resolve().is_relative_to(dest.resolve()):
            raise RuntimeError(f"Unexpected link: {target}")
        data = src.read_bytes()
        if media and key.as_posix() == "SKILL.md" and "## 工程与预演" in data.decode():
            data = media_text(data.decode()).encode()
        if media and key.as_posix() == "agents/openai.yaml":
            data = data.decode().replace("媒体、后期或工程技能", "媒体制作与后期技能").encode()
        if target.exists() and target.read_bytes() == data:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    # 独立 fight 技能和 zsq 同目录时一起安装，单独装 zsq 时没有它也能运行。
    fight_src = ROOT.parent / "fight"
    if fight_src.is_dir():
        fight_dest = home / "skills/fight"
        for src in fight_src.rglob("*"):
            if src.is_file() and src.suffix in {".md", ".yaml"} and not src.is_symlink():
                target = fight_dest / src.relative_to(fight_src)
                data = src.read_bytes()
                if not target.exists() or target.read_bytes() != data:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
    if not path.exists() or path.read_text(encoding="utf-8-sig") != text:
        if path.is_symlink():
            raise RuntimeError(f"Check global instructions symlink: {path}")
        path.write_text(text, encoding="utf-8")
    print(f"{host}: {dest} -> {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=["auto", "codex", "claude", "both"], default="auto")
    parser.add_argument("--media-only", action="store_true", help="Install without engine and Blender references")
    parser.add_argument("--skip-openmontage", action="store_true")
    args = parser.parse_args()
    homes = {"codex": Path(os.environ.get("CODEX_HOME") or Path.home()/".codex"),
             "claude": Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home()/".claude")}
    chosen = [host for host, home in homes.items() if args.target in (host, "both") or
              (args.target == "auto" and (home.is_dir() or shutil.which(host)))]
    if not (ROOT/"references/engine.md").is_file():
        args.media_only = True
    if not chosen:
        parser.error("No client detected. Set --target codex, claude or both.")
    for host in chosen:
        install(homes[host], host, args.media_only)
    if not args.skip_openmontage:
        subprocess.run([sys.executable, str(ROOT/"scripts/setup_openmontage.py")], check=True)


if __name__ == "__main__":
    main()
