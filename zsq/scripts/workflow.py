"""Plan and verify private, local ZSQ work records. Python 3.9+, no network."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

from intake import analyze
from acceptance import examine, timing
from director_core import SPAN

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {"request", "stage", "context", "features", "extra", "files", "seconds", "timelines", "preserve", "approach", "studio", "game_camera", "intent", "submission"}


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
    effective, routes, guides, checks, intake = analyze(brief)
    require(brief.get("approach", "fusion") == "fusion",
            "仅支持融合版。请删除旧 approach 参数，使用原需求重新生成计划和工作稿。")
    if "studio" in brief:
        require("creative" in routes and "prompt" in routes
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
        require({"direction", "impact_only"}.intersection(routes), "只在创作或冲击帧编辑阶段指定 preserve")
    signature = digest(json.dumps(brief, sort_keys=True, allow_nan=False).encode())
    result = {"version": 2, "intake": intake, "brief_sha256": signature, "routes": routes, "guides": docs,
            "checks": {key: dict(rule=rule, status="pending", file="", quote="", result="")
                       for key, rule in checks.items()}}
    if {"direction", "impact_only"}.intersection(routes):
        from directing import compose
        from fight_library import select, personal_notes
        text = effective["request"] + "\n" + effective.get("context", "").replace("\n", " ")
        sources = select(text, routes)
        if "fight" in routes and sources["state"] == "indexed" and sources["items"]:
            notes = personal_notes(text)
            if notes:
                sources["personal_notes"] = notes
        result["director"] = compose(effective, routes, text, sources)
        # Bind every selected rule to its source and to evidence in the actual deliverable.
        for entry in sources["items"]:
            if entry.get("required"):
                key = entry["id"]
                require(key not in result["checks"], "内置铁律检查不可覆盖 " + key)
                rel = "subskills/zsq-fight/references/library/" + entry["file"]
                if "creative" in routes and rel not in docs:
                    docs[rel] = digest((ROOT/rel).read_bytes().replace(b"\r\n", b"\n"))
                result["checks"][key] = dict(rule=entry["title"]+"。对照终稿原句说明落实方式或与用户明确约束的取舍",
                                             status="pending", file="",quote="",result="")
        scene = result["director"].get("scene_plan")
        if scene and brief["stage"] in {"board", "prompt"} and scene["shots"][0]["span"]:
            require(timed, "已有剧本时间，请在 timelines 和 seconds 中登记正文与时长")
        if "creative" in routes:
            result["creative"] = sources
            if "studio" in brief:
                require(result["director"]["scene_plan"]["shots"][0]["span"] is not None,
                        "逐镜融合需先在 context 写好时间段")
        else:
            result["director"]["sources"] = sources
    if "submission" in brief:
        require(brief["submission"] in brief["files"], "submission 须为 files 中的终稿")
        require(not timed or brief["submission"] == timed[-1], "submission 应为最后一份时间线")
    from combat_release import prepare
    from film_rules import constraints
    from fight_library import DIRECTOR_SHA256, director_data
    cast = constraints(effective["request"]+"\n"+effective.get("context",""), routes, brief["stage"])
    if cast and ("creative" in routes or brief["stage"]=="generate"):
        result["casting"] = cast
        result["film_source"] = DIRECTOR_SHA256
        if brief["stage"]=="generate":
            selected = {"rule-"+str(n) for n in cast["rules"]}
            result["cast_rules"] = [r for r in director_data()["rows"] if r["id"] in selected]
            for entry in result["cast_rules"]:
                result["checks"][entry["id"]] = dict(rule=entry["title"], status="pending",file="",quote="",result="")
    combat = prepare(brief, result)
    if combat:
        result["combat"] = combat
        if brief["stage"] == "generate":
            for key, rule in (
                ("film", "逐段复核起势、实触或落空、武器效果及后果"),
                ("camera", "复核机位和空间承接，排除镜头跳轴"),
                ("exchange", "按已选节奏检查威胁、应招与反抢"),
                ("accents", "逐处检查冲击主形、画风配色、范围、顿震与回彩，遵守禁用项")):
                result["checks"].setdefault(key, dict(rule=rule, status="pending", file="", quote="", result=""))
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


def release_text(brief, folder):
    name = brief.get("submission") or (brief.get("timelines") or brief["files"])[
        -1 if brief.get("timelines") else 0]
    require(name in brief["files"], "实际投词须列入 files")
    return name, read_text(local(folder, name))


def release_check(brief, expected, folder, payload=None):
    """Re-read the outbound prompt, even when the generation request only says 'again'."""
    from combat_release import prepare, inspect
    name, text = release_text(brief, folder)
    if payload is not None:
        require(isinstance(payload, dict) and payload.get("prompt") == text,
                "请求体 prompt 与审定终稿不一致")
    spec = expected.get("combat") or prepare(brief, expected, text)
    from film_rules import constraints, inspect_cast
    from fight_library import director_data
    cast = expected.get("casting", {})
    if brief["stage"] == "generate" and not (spec or {}).get("only"):
        # A retry may not name the scene. Inspect the actual outgoing prompt too.
        from film_rules import positive_body
        actual = constraints(brief["request"]+"\n"+brief.get("context","")+"\n"+positive_body(text), expected["routes"], "generate")
        if actual and (not cast or (cast["mode"]=="single" and actual["mode"]!="single")):
            cast = actual
    if not spec and not cast:
        return None
    if cast:
        if brief["stage"] == "generate":
            director_data()
        errors = inspect_cast(cast, text)
        require(not errors, " / ".join(errors))
    if brief["stage"] == "generate" and len(brief["files"]) > 1:
        require(brief.get("submission") or Path(name).name in ("send.txt", "prompt.txt"),
                "多文件生成请用 submission 指定实际投词")
    if name in brief.get("timelines", []):
        timeline(text, brief["seconds"])
    problems = inspect(spec, text)
    require(not problems, " / ".join(problems))
    return dict(file=name, prompt_sha256=digest(text.encode()), brief_sha256=expected["brief_sha256"],
                rules_sha256=digest(json.dumps([spec, cast, expected.get("film_source")], sort_keys=True).encode()))


def preflight(brief, folder, payload):
    require(brief["stage"] == "generate", "只用于实际生成阶段")
    expected = plan(brief)
    require(not expected["intake"]["questions"], "还有未解决的需求")
    receipt = release_check(brief, expected, folder, payload)
    require(receipt, "未识别战斗，核对需求及实际投词")
    receipt["payload_sha256"] = digest(json.dumps(payload, sort_keys=True, allow_nan=False).encode())
    return receipt


def submit_checked(brief, folder, payload, receipt, send):
    """The host supplies the authorized transport. No retries, logging or network here."""
    from copy import deepcopy
    outgoing = deepcopy(payload)
    require(preflight(brief, folder, outgoing) == receipt, "终稿或需求已变，请重新审定")
    return send(outgoing)


def snapshot(brief, record, folder, protected=()):
    """Start a fresh, pending review for one immutable set of deliverables."""
    fresh = plan(brief)
    for key in ("brief_sha256", "intake", "guides", "version", "routes", "creative", "director", "combat", "casting", "film_source", "cast_rules"):
        require(record.get(key) == fresh.get(key), "计划已变化，须重新规划")
    require(not fresh["intake"]["questions"], "先完成 grilling 未决项并重做 plan")
    if "tempo" in fresh["checks"]:
        target = timing(brief)
        fresh["tempo"] = dict(start=target["start"], end=target["end"], events=[])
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
    for key in ("version", "intake", "brief_sha256", "routes", "guides", "creative", "director", "combat", "casting", "film_source", "cast_rules"):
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
            if spec["rule"].startswith("铁律") and key.startswith("rule-"):
                final_name = brief.get("submission") or (brief.get("timelines") or brief["files"])[-1 if brief.get("timelines") else 0]
                require(path == local(folder, final_name), "铁律证据必须来自实际终稿")
                if key in ("rule-37","rule-40"):
                    from film_rules import positive_body
                    require(quote.strip() in positive_body(read_text(path)), "铁律须引用正向动作正文")
            if path not in texts:
                texts[path] = read_text(path)
            require(quote.strip() in texts[path], "证据原文不存在或已变化")
            citations.add((path, quote.strip()))
            results.add(result.strip())
        except (ValueError, OSError) as exc:
            problems.append(f"{key}: {exc}")
    if len(actual) > 2 and len(citations) == 1 and len(results) == len(actual):
        problems.append("所有检查共用同一处引文，请按项引用实际依据")
    active = expected.get("creative") or expected.get("director",{}).get("sources",{})
    if active.get("state") == "local-guides":
        problems.append(active.get("note","内置资料不可用，无法核对版本"))
    if "director" in expected:
        from fight_review import inspect
        problems.extend(inspect(brief, expected, record, folder))
    if "studio" in brief:
        from scene_studio import validate_delivery
        problems.extend(validate_delivery(brief, expected, folder))
    if "combat" in expected or "casting" in expected or brief["stage"] == "generate":
        try:
            name = brief.get("submission") or brief["files"][0]
            if "combat" in expected or "casting" in expected or Path(name).suffix.lower() in {".txt", ".md"}:
                receipt = release_check(brief, expected, folder)
                if brief["stage"] == "generate" and receipt:
                    submitted = record.get("submitted")
                    if not isinstance(submitted, dict) or any(submitted.get(k) != v for k, v in receipt.items()):
                        problems.append("未绑定实际发送的战斗投词摘要或与审定终稿不一致")
                    elif not string(submitted.get("payload_sha256")) or len(submitted["payload_sha256"]) != 64:
                        problems.append("缺提交请求摘要")
        except (ValueError, OSError) as exc:
            problems.append("最终投词 " + str(exc))
    problems.extend(examine(brief, expected, record, folder))
    return problems


def restore(brief, record):
    """Restore plan fields without certifying any work or reusing a stale plan."""
    fresh = plan(brief)
    for key in ("brief_sha256", "intake", "guides", "version", "creative", "director", "combat", "casting", "film_source", "cast_rules"):
        require(record.get(key) == fresh.get(key), "需求或指南变动，请另建记录")
    if "sha256" in record:
        fresh["sha256"] = record["sha256"]
    if "submitted" in record:
        fresh["submitted"] = record["submitted"]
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
    parser.add_argument("mode", choices=("intake", "plan", "snapshot", "check", "restore"))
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
        if args.mode == "intake":
            _, routes, guides, checks, intake = analyze(brief)
            result = dict(intake, routes=routes, guides=guides, checks=checks)
            with args.record.open("x", encoding="utf-8") as out:
                json.dump(result, out, ensure_ascii=False, indent=2)
            print(intake["state"], json.dumps(intake["questions"], ensure_ascii=False))
            return 0
        if args.mode != "check":
            if args.mode == "snapshot":
                record = snapshot(brief, load(args.record), folder, protected)
            elif args.mode == "restore":
                record = restore(brief, load(args.record))
            else:
                record = plan(brief)
            with (args.out or args.record).open("x", encoding="utf-8") as out:
                json.dump(record, out, ensure_ascii=False, indent=2)
            if record["intake"]["questions"]:
                print("ASK", json.dumps(record["intake"]["questions"], ensure_ascii=False))
                return 3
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
