"""Private authoring tools. External materials are read as data, never executed."""
import argparse
import json
from pathlib import Path
import re

from scene_direction import inspect_shots

FIELDS = ("opening", "camera", "action", "accent", "result", "handoff")
LABEL = re.compile(r"(?:起幅构图|运镜|人物动作|技能特效|命中与环境反馈|镜头承接)\s*[|｜:：]")


def require(value, msg):
    if not value:
        raise ValueError(msg)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def note(text, label, size=3):
    require(isinstance(text, str) and len(text.strip()) >= size and
            not re.fullmatch(r"(?:同上|待定|待填|TODO|略|[。.\s])+?", text.strip()), label)
    return text.strip()


def template(plan):
    scene = plan["director"]["scene_plan"]
    data = dict(brief=plan["brief_sha256"], intro="", outro="", shots=[])
    if plan.get("combat"):
        data["combat"] = plan["combat"]
    if plan.get("casting"):
        data["cast_plan"] = plan["director"]["cast_plan"]
    if "game_camera" in scene:
        data["game_camera"] = scene["game_camera"]
    for shot in scene["shots"]:
        require(shot["span"], "先在 context 定下分段剧本，再运行 plan")
        data["shots"].append(dict(span=shot["span"], focus=shot["camera"]["priority"],
                                  required=shot["actions"], direction=shot.get("direction", {}),
                                  internal=dict.fromkeys(FIELDS, ""),
                                  reason="", prose=""))
    return data


def render(plan, data):
    """Compose only authored phrases. Don't publish private notes or source excerpts."""
    require(not plan.get("intake", {}).get("questions"), "先回答未决创作选择，再编排正文")
    require(data["brief"] == plan["brief_sha256"], "工作稿与剧本不匹配")
    scene = plan["director"]["scene_plan"]
    shots = scene["shots"]
    require(isinstance(data["shots"], list) and len(data["shots"]) == len(shots), "逐镜取舍缺失")
    require(not {"external_file", "external_sha256"}.intersection(data),
            "请按融合版重新生成工作稿")
    intro, outro = data.get("intro", ""), data.get("outro", "")
    require(isinstance(intro, str) and isinstance(outro, str), "全局设定与片尾约束须为文本")
    output, reasons = [intro.strip()], set()
    for i, (spec, row) in enumerate(zip(shots, data["shots"])):
        tag = "第%d段" % (i + 1)
        require(row["span"] == spec["span"], tag + "时间线不匹配")
        start, end = row["span"]
        internal = row["internal"]
        parts = [note(internal[k], tag + "缺内部 " + k, 2) for k in FIELDS]
        reason = note(row["reason"], tag + "说明为何选此拍法", 8)
        require(reason not in reasons, tag + "应针对本段取舍")
        reasons.add(reason)
        require(not {"take", "from_external", "from_zsq"}.intersection(row),
                tag + "请按融合版重新生成工作稿")
        body = row.get("prose") or "".join(x if x[-1] in "。，；！？" else x+"。" for x in parts)
        body = note(body, tag + "缺正文")
        require(not LABEL.search(body), tag + "最终投词中残留内部六栏标签")
        output.append(f"{start:g}–{end:g}秒　{body}")
    output.append(outro.strip())
    text = "\n\n".join(x for x in output if x) + "\n"
    issues = inspect_shots(scene, text)
    require(not issues, " / ".join(issues))
    if plan.get("casting"):
        from film_rules import inspect_cast
        issues = inspect_cast(plan["casting"], text)
        require(not issues, " / ".join(issues))
    if plan.get("combat"):
        from combat_release import inspect
        issues = inspect(plan["combat"], text)
        require(not issues, " / ".join(issues))
    return text


def validate_delivery(brief, plan, folder):
    try:
        data = load(Path(folder) / brief["studio"])
        expected = render(plan, data)
        delivered = (Path(folder)/brief["timelines"][-1]).read_text(encoding="utf-8-sig")
        return [] if delivered.strip() == expected.strip() else ["实际投词与逐镜选择不一致"]
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        return ["工作稿核对失败 " + str(exc)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation", choices=["template", "render"])
    p.add_argument("plan", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--draft", type=Path)
    a = p.parse_args()
    try:
        plan = load(a.plan)
        if a.operation == "template":
            out = json.dumps(template(plan), ensure_ascii=False, indent=2)
        else:
            require(a.draft, "需要 --draft")
            out = render(plan, load(a.draft))
        with a.out.open("x", encoding="utf8", newline="\n") as f:
            f.write(out)
    except (OSError, KeyError, TypeError, ValueError, IndexError, AttributeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
