"""Check observable decisions in the actual scene, separately from the optional library."""
import re
from pathlib import Path

from impact_design import verify as verify_impact


def empty_review(brief, plan):
    spec = plan["director"]
    sources = plan.get("creative", spec.get("sources", {}))
    review = {"file": brief.get("submission") or (brief.get("timelines") or brief["files"])[-1 if brief.get("timelines") else 0],
              "moments": {m["key"]: "" for m in spec["moments"]}}
    if "variation" in plan["routes"]:
        review["beats"] = []
    if spec.get("impact", {}).get("required"):
        review["impacts"] = []
    if sources.get("items"):
        review["uses"] = []
    elif "creative" in plan:
        review["fallback"] = ""
    return review


def valid(s, n):
    return isinstance(s, str) and len(s.strip()) >= n and not re.fullmatch(
        r"(同上|通过|已读|待定|[.\s。])+", s.strip())


def source_checks(selection, review, body, action):
    catalog = {r["id"]: r["group"] for r in selection.get("items", [])}
    citations = review.get("uses", [])
    if not isinstance(citations, list):
        return ["direction.uses 须为取舍列表"]
    issues, used, decisions = [], set(), set()
    for item in citations:
        key = item.get("id") if isinstance(item, dict) else None
        if not isinstance(key, str) or key not in catalog:
            issues.append("取舍引用不在计划内")
            continue
        decision, quote = item.get("reason"), item.get("quote")
        if not valid(decision, 8) or decision.strip() in decisions or not valid(quote, 4) or quote not in body:
            issues.append("取舍须有独立说明和正文原句 " + key)
            continue
        used.add(catalog[key])
        decisions.add(decision.strip())
    if not catalog:
        if action and not valid(review.get("fallback"), 8):
            issues.append("需说明无相关候选时的原创依据")
        return issues
    groups = ({"move", "extension", "formation", "sword_array", "manifestation"},
              {"case", "syntax", "camera", "ending"}, {"template"},
              {"rhythm", "method", "curve"}, {"impact", "element"})
    for group in groups:
        available = group.intersection(catalog.values())
        if available and not used.intersection(available):
            issues.append("未说明选用或放弃 " + ",".join(sorted(available)))
    return issues


def ordered(body, parts, label):
    cursor = 0
    for name, phrase in parts:
        if not valid(phrase, 1 if label == "preserve" else 3):
            return [f"{label}.{name} 缺少正文摘录"]
        at = body.find(phrase, cursor)
        if at < 0:
            return [f"{label}.{name} 文本缺失、重用或顺序错误"]
        cursor = at + len(phrase)
    return []


def inspect(brief, plan, record, folder):
    spec = plan["director"]
    review = record.get("direction")
    if not isinstance(review, dict):
        return ["direction 缺少本场取舍和动作对照"]
    name = review.get("file")
    if name != empty_review(brief, plan)["file"]:
        return ["direction.file 必须指向终稿正文"]
    try:
        path = (Path(folder)/name).resolve()
        if path.stat().st_size > 8*1024*1024:
            return ["请提供精简的创作正文"]
        body = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return ["创作正文无法读取"]
    moments = review.get("moments", {})
    if not isinstance(moments, dict):
        return ["direction.moments 应按计划列出关键动作原句"]
    parts = [(m["key"], moments.get(m["key"])) for m in spec["moments"]]
    issues = ordered(body, parts, "moments")
    issues.extend(ordered(body, enumerate(brief.get("preserve", [])), "preserve"))
    issues.extend(verify_impact(spec.get("impact"), review, body))
    selection = plan.get("creative", spec.get("sources", {}))
    issues.extend(source_checks(selection, review, body, "creative" in plan))
    if "scene_plan" in spec and (brief.get("timelines") or "creative" not in plan or "game_camera" in plan["routes"]):
        from scene_direction import inspect_shots
        scene = spec["scene_plan"]
        for filename in brief.get("timelines") or [name]:
            try:
                path = Path(folder)/filename
                if path.stat().st_size > 8*1024*1024:
                    return issues + ["请提供精简的创作正文"]
                other = path.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError):
                issues.append("无法核对逐镜正文")
                continue
            issues.extend(filename + " " + error for error in inspect_shots(
                scene, other, brief.get("stage") != "script"))
        # A generic template or a camera title alone cannot stand in for the
        # actual shoulder follow, the opponent's choice or the impact design.
        if brief["stage"] != "script" and scene.get("constraints", {}).get("act"):
            available = {k for s in scene["shots"] for k in s.get("direction", {}).get("methods", [])}
            required = available.intersection({"film-act", "film-6066", "TD", "impact/frames-24"})
            uses = review.get("uses")
            covered = {u.get("id") for u in uses if isinstance(u, dict) and isinstance(u.get("id"), str)} if isinstance(uses, list) else set()
            for key in sorted(required - covered):
                issues.append("缺少该场战斗的具体取舍及正文证据 " + key)
        if any(x["camera_ids"] for x in scene["shots"]):
            ids = {key for shot in scene["shots"] for key in shot["camera_ids"]}
            uses = review.get("uses", [])
            if ids and (not isinstance(uses, list) or not any(isinstance(u, dict) and
                    isinstance(u.get("id"), str) and u["id"] in ids for u in uses)):
                issues.append("需单独交代机位候选的取舍，不能用动作句法代替")
    if 'variation' not in plan['routes']:
        return issues
    beats = review.get('beats')
    if not isinstance(beats,list) or len(beats)<2:
        return issues+['至少比较两拍实际动作']
    seen = {}
    cursor = 0
    for i,b in enumerate(beats):
        if not isinstance(b,dict) or not all(valid(b.get(k),n) for k,n in
            [('actor',1),('move',1),('action',3),('effect',4),('state',1)]):
            issues.append('动作、主体、类别、后果或局面缺失')
            continue
        at = body.find(b['action'],cursor)
        end = body.find(b['effect'],at+len(b['action']))
        if at<0 or end<0 or end-at>600:
            issues.append('动作和后果须按顺序摘自邻近正文 '+str(i+1))
            continue
        cursor = end+len(b['effect'])
        kind = b['move']
        if kind not in ('刺','挑','扫','劈','压','架','拨','钩','撞','踢','摔','缠','闪','投','射','冲','震','擒','拳','掌','斩','法术','其他'):
            issues.append('按动作类别标记，不能用机位或特效代替')
        key = (b['actor'].strip(),kind)
        if key in seen:
            last = seen[key]
            if (last['effect'].strip()==b['effect'].strip() or last['state'].strip()==b['state'].strip()
                    or not valid(b.get('change'),8)):
                issues.append('同招重复，需有不同的局面、后果和递进解释 '+str(i+1))
        seen[key] = b
    return issues
