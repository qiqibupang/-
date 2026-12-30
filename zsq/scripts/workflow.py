"""Plan and verify private, local ZSQ work records. Python 3.9+, no network."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

from workflow_rules import expand
from scene_direction import SPAN

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {"request", "stage", "context", "features", "extra", "files", "seconds", "timelines", "preserve", "approach", "studio"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "重复字段 " + key)
        result[key] = value
    return result


def load(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    require(isinstance(data, dict), "需要 JSON 对象")
    return data


def string(value):
    return isinstance(value, str) and bool(value.strip())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def plan(brief):
    require(not brief.keys() - FIELDS, "未知需求字段 " + str(brief.keys() - FIELDS))
    require(string(brief.get("request")) and isinstance(brief.get("context", ""), str), "缺少需求或上下文类型错误")
    routes, guides, checks = expand(brief)
    external_only = re.search("只用(?:原始|原版)?外部|外部(?:技能|原件|原版|[Ss]kill)独立(?:创作|出稿)", brief["request"])
    writing = bool({"creative", "performance", "impact_only"}.intersection(routes))
    approach = brief.get("approach", "external" if external_only and writing else "fusion")
    require(approach in ("fusion", "external"), "approach 应为 fusion 或 external")
    if approach == "external":
        require(brief["stage"] in ("script", "board", "prompt") and writing,
                "外部独立入口仅用于创作，不用于生成、评审或换人")
        from scene_studio import independent
        guides = ["subskills/zsq-fight/references/independent.md", "references/workflow.md"]
        routes = ["base", brief["stage"], "external"]
        checks = {k: checks[k] for k in ("scope", "audit")}
        checks["original"] = "以四份原件独立组织正文，未输入融合版的分镜与取舍"
    if "studio" in brief:
        require(approach == "fusion" and "creative" in routes and "prompt" in routes
                and string(brief["studio"]) and brief["studio"] in brief.get("files", [])
                and brief["studio"] not in brief.get("timelines", []) and brief.get("timelines"),
                "studio 需要独立的私有文件和投词时间线")
    extra = brief.get("extra", {})
    require(isinstance(extra, dict), "extra 必须为对象")
    for name, item in extra.items():
        require(string(name) and name not in checks and string(item["rule"]), "补充项无效或覆盖已有检查")
        require(string(item["guide"]), "补充项缺少指南")
        guides.append(item["guide"])
        checks[name] = item["rule"]
    if brief["stage"] == "task":
        require(extra, "通用任务须补入实际命中的专项规则")
    docs = {}
    for rel in sorted(set(guides)):
        path = (ROOT / rel).resolve()
        require(path.is_relative_to(ROOT) and path.suffix == ".md" and path.is_file(), "缺少本地指南 " + rel)
        docs[rel] = digest(path.read_bytes().replace(b"\r\n", b"\n"))
    for field in ("files", "timelines"):
        items = brief.get(field, [])
        require(isinstance(items, list) and all(map(string, items)) and len(set(items)) == len(items),
                field + " 请列出不重复的路径")
    require(brief.get("files"), "files 需包含终稿或实际核验记录")
    timed = brief.get("timelines", [])
    if "board" in routes or timed or "seconds" in brief:
        seconds = brief.get("seconds")
        require(type(seconds) in (int, float) and math.isfinite(seconds) and seconds > 0, "需要正数 seconds")
        require(timed and set(timed) <= set(brief.get("files", [])), "须在 files 和 timelines 指定时间线文件")
    if "preserve" in brief:
        phrases = brief["preserve"]
        require(isinstance(phrases, list) and phrases and all(map(string, phrases)), "preserve 应按原文顺序列出受保护片段")
        require({"creative", "impact_only", "performance", "external"}.intersection(routes), "只在创作或冲击帧编辑阶段指定 preserve")
    signature = digest(json.dumps(brief, sort_keys=True, allow_nan=False).encode())
    result = {"version": 1, "brief_sha256": signature, "routes": routes, "guides": docs,
            "checks": {key: dict(rule=rule, status="pending", file="", quote="", result="")
                       for key, rule in checks.items()}}
    if approach == "external":
        result["creative"] = independent(brief)
        return result
    if {"creative", "performance", "impact_only"}.intersection(routes):
        from directing import compose
        from fight_library import select
        text = brief["request"] + "\n" + brief.get("context", "").replace("\n", " ")
        sources = select(text, routes)
        result["director"] = compose(brief, routes, text, sources)
        if "creative" in routes:
            result["creative"] = sources
            if brief["stage"] in {"board", "prompt"} and result["director"]["scene_plan"]["shots"][0]["span"]:
                require(timed, "已有剧本时间，请在 timelines 和 seconds 中登记正文与时长")
            if "studio" in brief:
                require(result["director"]["scene_plan"]["shots"][0]["span"] is not None,
                        "逐镜融合需先在 context 写好时间段")
        else:
            result["director"]["sources"] = sources
    return result


def local(folder, name):
    require(string(name), "缺文件名")
    path = (folder / name).resolve()
    require(path.is_file() and path.stat().st_size, "文件缺失或为空 " + name)
    return path


def read_text(path):
    require(path.stat().st_size <= 8 * 1024 * 1024, "请引用精简文本记录")
    return path.read_text(encoding="utf-8-sig")


def timeline(body, seconds):
    spans = [(float(a), float(b)) for a, b in SPAN.findall(body)]
    last = 0
    for start, end in spans:
        require(start == last and start < end <= seconds, f"时间线缺口、重叠或越界 {start}–{end}")
        last = end
    require(spans and last == seconds, f"时间线未覆盖全长 {seconds}")
    return spans


def file_hash(path):
    fingerprint = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            fingerprint.update(block)
    return fingerprint.hexdigest()


def snapshot(brief, record, folder, protected=()):
    """Start a fresh, pending review for one immutable set of deliverables."""
    fresh = plan(brief)
    for key in ("brief_sha256", "guides", "version", "routes", "creative", "director"):
        require(record.get(key) == fresh.get(key), "计划已变化，须重新规划")
    fresh["sha256"] = {}
    for name in brief["files"]:
        path = local(folder, name)
        require(path not in protected, "执行表不能充当交付物")
        fresh["sha256"][name] = file_hash(path)
    if "director" in fresh:
        from fight_review import empty_review
        fresh["direction"] = empty_review(brief, fresh)
    return fresh


def verify(brief, record, folder, protected=()):
    expected = plan(brief)
    problems, texts, results, citations = [], {}, set(), set()
    for key in ("version", "brief_sha256", "routes", "guides", "creative", "director"):
        if record.get(key) != expected.get(key):
            problems.append(key + " 与需求或本地指南不一致，请重新规划")
    actual = record.get("checks")
    require(isinstance(actual, dict), "缺 checks")
    for key in sorted(actual.keys() - expected["checks"].keys()):
        problems.append("未规划检查项 " + key)
    hashes = record.get("sha256")
    require(isinstance(hashes, dict), "缺少终稿摘要，先执行 snapshot")
    reference = None
    for name in brief.get("files", []):
        try:
            path = local(folder, name)
            require(path not in protected, "执行表不能充当交付物")
            if hashes.get(name) != file_hash(path):
                problems.append(name + " 终稿已变，须重新 snapshot 和复核")
            if name in brief.get("timelines", []):
                texts[path] = read_text(path)
                spans = timeline(texts[path], brief["seconds"])
                require(reference is None or reference == spans, "分镜和正文切点不一致")
                reference = spans
        except (ValueError, OSError) as exc:
            problems.append(f"{name}: {exc}")
    for key, spec in expected["checks"].items():
        try:
            item = actual.get(key)
            require(isinstance(item, dict) and item.get("rule") == spec["rule"], "缺项或规则被修改")
            require(item.get("status") == "pass", "未通过 " + spec["rule"])
            quote, result = item.get("quote"), item.get("result")
            require(string(quote) and len(quote.strip()) >= 4, "缺少可定位原文")
            require(string(result) and len(result.strip()) >= 6 and result.strip() != quote.strip()
                    and not re.fullmatch(r"(已读|已读取|已完成|通过|已核对|OK|同上|待定|未查|待验证|TODO|N/A|[.\s。])+",
                                         result.strip(), re.I), "缺具体结论")
            require(result.strip() not in results, "重复使用同一结论")
            path = local(folder, item.get("file"))
            require(path not in protected and not path.is_relative_to(ROOT), "需求、记录和技能本身不能作执行证据")
            if path not in texts:
                texts[path] = read_text(path)
            require(quote.strip() in texts[path], "证据原文不存在或已变化")
            citations.add((path, quote.strip()))
            results.add(result.strip())
        except (ValueError, OSError) as exc:
            problems.append(f"{key}: {exc}")
    if len(actual) > 2 and len(citations) == 1 and len(results) == len(actual):
        problems.append("所有检查共用同一处引文，请按项引用实际依据")
    if "director" in expected:
        from fight_review import inspect
        problems.extend(inspect(brief, expected, record, folder))
    if "external" in expected["routes"]:
        from scene_direction import split
        from fight_review import ordered
        target = split(brief["request"] + "\n" + brief.get("context", ""))
        for name in brief.get("timelines") or brief["files"][:1]:
            try:
                body = read_text(local(folder, name))
                if target and [s[0] for s in target] != [s[0] for s in split(body)]:
                    problems.append("独立稿未保留共用剧本时间")
                problems.extend(ordered(body, enumerate(brief.get("preserve", [])), "preserve"))
            except (ValueError, OSError, UnicodeError) as exc:
                problems.append(str(exc))
    if "studio" in brief:
        from scene_studio import validate_delivery
        problems.extend(validate_delivery(brief, expected, folder))
    return problems


def restore(brief, record):
    """Restore plan fields without certifying any work or reusing a stale plan."""
    fresh = plan(brief)
    for key in ("brief_sha256", "guides", "version", "creative", "director"):
        require(record.get(key) == fresh.get(key), "需求或指南变动，请另建记录")
    if "sha256" in record:
        fresh["sha256"] = record["sha256"]
    items = record.get("checks")
    require(isinstance(items, dict), "缺 checks")
    for key, spec in fresh["checks"].items():
        old = items.get(key)
        if key != "audit" and isinstance(old, dict) and old.get("rule") == spec["rule"]:
            for field in ("file", "quote", "result", "status"):
                if field in old:
                    spec[field] = old[field]
    if "director" in fresh:
        from fight_review import empty_review
        fresh["direction"] = empty_review(brief, fresh)
    return fresh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "snapshot", "check", "restore"))
    parser.add_argument("brief", type=Path)
    parser.add_argument("record", type=Path)
    parser.add_argument("--out", type=Path, help="new record for snapshot/restore")
    args = parser.parse_args()
    if (args.mode in {"restore", "snapshot"}) != bool(args.out):
        parser.error("restore/snapshot requires --out. Do not pass it for plan/check.")
    try:
        brief = load(args.brief)
        folder = args.brief.resolve().parent
        protected = {args.brief.resolve(), args.record.resolve()}
        if args.mode != "check":
            if args.mode == "snapshot":
                record = snapshot(brief, load(args.record), folder, protected)
            elif args.mode == "restore":
                record = restore(brief, load(args.record))
            else:
                record = plan(brief)
            with (args.out or args.record).open("x", encoding="utf-8") as out:
                json.dump(record, out, ensure_ascii=False, indent=2)
            print(args.mode.upper(), *record["routes"], len(record["checks"]), "checks")
        else:
            problems = verify(brief, load(args.record), folder, protected)
            if problems:
                print(*problems, sep="\n", file=sys.stderr)
                return 1
            print("PASS 结构与证据定位通过。内容判断仍由执行者负责。")
        return 0
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
        print("ERROR", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
