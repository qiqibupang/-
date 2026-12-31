"""Discover installed skill and reference capabilities locally. Do not execute indexed text."""
import argparse
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
# Stable names for binding existing executable routes. New skills work without editing this table.
ROUTES = dict(ad_analysis="ad", ae="ae", ai_production="media", ai_video="role",
              art_direction="art", bingchuan="bingchuan", design_review="visual",
              director="direction", fight="fight", jimeng="jimeng", motion_design="motion",
              openmontage="openmontage")


def tokens(text):
    for word in re.findall(r"[a-z0-9][a-z0-9._-]*|[\u3400-\u9fff]+", text.lower()):
        if word[0].isascii() or len(word) < 3:
            if len(word) > 1:
                yield word
        else:
            for i in range(len(word)-1):
                yield word[i:i+2]


@lru_cache(maxsize=512)
def _scan(filename, stamp, size):
    text = Path(filename).read_text("utf-8-sig")
    heads = []
    for line in text.splitlines():
        if re.match(r"^#{1,4}\s", line):
            title = line.lstrip("# ").strip()[:100]
            if title and title not in heads:
                heads.append(title)
    desc = re.search(r"^description:\s*(.*)", text, re.M)
    summary = desc[1][:480] if desc else ""
    return summary, heads, set(tokens(" ".join(heads) + " " + summary)), set(tokens(text))


def catalog(root=ROOT):
    root = root.resolve()
    for folder in ("references", "subskills"):
        for f in sorted((root/folder).rglob("*.md")):
            if f.is_symlink() or not f.resolve().is_relative_to(root):
                continue
            path = f.relative_to(root)
            owner = path.parts[1] if folder == "subskills" else "zsq"
            st = f.stat()
            desc, heads, tags, body = _scan(str(f), st.st_mtime_ns, st.st_size)
            yield dict(guide=path.as_posix(), skill=owner,
                       route=ROUTES.get(owner.removeprefix("zsq-").replace("-", "_")),
                       title=heads[0] if heads else f.stem, summary=desc, sections=heads[1:]), tags, body


def search(query="", root=ROOT, limit=8):
    docs = list(catalog(root))
    if not query:
        return [row for row, _, _ in docs]
    terms = set(tokens(query))
    frequency = Counter(t for _, tags, body in docs for t in terms & (tags | body))
    ranked = []
    for doc, tags, body in docs:
        overlap = terms & (tags | body)
        if not overlap:
            continue
        score = sum((4 if t in tags else 1) / frequency[t] for t in sorted(overlap))
        ranked.append((score, {**doc, "matches": sorted(overlap)[:12]}))
    return [doc for _, doc in sorted(ranked, key=lambda pair: -pair[0])[:limit]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?", default="")
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()
    print(json.dumps(search(args.query, limit=args.limit), ensure_ascii=False, indent=2))
