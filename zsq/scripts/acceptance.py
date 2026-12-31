"""Validate intended choices and proposed timing. This is not a frame measurement."""
import math
import re
from pathlib import Path

from director_core import split, positive


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def timing(brief):
    """Use explicit ranges and counts first. Never time a montage from the number of shots."""
    seconds = brief.get("seconds")
    text = brief["request"] + "\n" + brief.get("context", "")
    opening = re.search(r"(\d+(?:\.\d+)?)\s*(?:秒|s)\s*(?:登场|亮相|开场).*?(\d+(?:\.\d+)?)\s*(?:秒|s).{0,8}(?:打斗|对打|交锋|战斗)", text, re.I)
    start, end = None, None
    if opening:
        start = float(opening[1])
        end = start + float(opening[2])
    explicit = re.search(r"(\d+(?:\.\d+)?)\s*(?:秒|s)?\s*[-–—~至到]\s*(\d+(?:\.\d+)?)\s*(?:秒|s).{0,5}(?:连续快打|高速对攻|密集对打)", brief["request"])
    if explicit:
        start, end = map(float, explicit.groups())
    count = re.search(r"(\d+)\s*(?:次|组)(?:有效)?(?:交锋|攻防|对攻)", text)
    return dict(start=start, end=end, count=int(count[1]) if count else None,
                extreme=bool(re.search("极限快打", text)) or brief.get("intent", {}).get("answers", {}).get("pace") == "extreme")


def cadence(sheet, text, seconds=None):
    """A beat needs a new threat and response, in order, in the actual authored text."""
    if not isinstance(sheet, dict) or not isinstance(sheet.get("events"), list):
        raise ValueError("缺 tempo.events 中的连续交锋与回应")
    start, end = sheet.get("start"), sheet.get("end")
    if not number(start) or not number(end) or not 0 <= start < end or (seconds and end > seconds):
        raise ValueError("快打段起止时间超出正文")
    parts = split(text) or [([start, end], text)]
    times, cursor = [], 0
    for event in sheet["events"]:
        if not isinstance(event, dict):
            raise ValueError("交锋须包含 at、attack、reply")
        t, attack, reply = (event.get(k) for k in ("at", "attack", "reply"))
        if not number(t) or not start <= t <= end or times and t <= times[-1]:
            raise ValueError("交锋时间无效或重复")
        if not all(isinstance(x, str) and len(x.strip()) >= 2 for x in (attack, reply)):
            raise ValueError("逐次摘录新威胁与应对")
        a = text.find(attack, cursor)
        b = text.find(reply, a + len(attack))
        if a < 0 or b < 0 or b - a > 240 or attack == reply:
            raise ValueError("攻防须为不重复使用、按顺序出现的相邻正文")
        if not any(lo <= t <= hi and attack in section for (lo, hi), section in parts):
            raise ValueError("交锋时间与对应段落不符")
        if re.fullmatch(r"(?:火星|光效|镜头|音效|水花|烟尘|闪光|冲击帧|回彩|特写).{0,4}", attack):
            raise ValueError("不能把光效、声音或运镜另计为交锋")
        times.append(t)
        cursor = b + len(reply)
    if len(times) < 2:
        raise ValueError("快打缺少连续威胁")
    intervals = [round(b-a, 4) for a, b in zip(times, times[1:])]
    streak = longest = 1
    for gap in intervals:
        streak = streak + 1 if gap <= .5001 else 1
        longest = max(longest, streak)
    return dict(count=len(times), duration=end-start, rate=len(times)/(end-start),
                max_gap=max([times[0]-start, end-times[-1]] + intervals), longest=longest, first=times[0], last=times[-1])


def examine(brief, expected, record, folder):
    errors = []
    if expected["intake"]["questions"]:
        errors.append("还有待回答的创作选项，不能把推荐值当成用户答复")
    checks = expected["checks"]
    for name in checks:
        row = record["checks"].get(name)
        if not isinstance(row, dict):
            continue
        if brief["stage"] in {"script", "board", "prompt", "design"} and re.search(
            r"不合格|未通过|未达(?:到|标)|不达标|不满足|不符合|不足以|密度不足|不够密集|仍未完成",
            str(row.get("result", ""))):
            errors.append(name + "：检查结论与通过状态矛盾")
    if not ({"tempo", "natural", "visible_impact", "pressure", "view_choice", "pacing_choice",
             "impact_style", "continuous_view", "finish", "opponent"} & checks.keys()):
        return errors
    name = (brief.get("timelines") or brief["files"])[-1 if brief.get("timelines") else 0]
    try:
        text = (Path(folder) / name).read_text("utf-8-sig")
    except OSError:
        return errors + ["未能读取创作正文"]
    if "tempo" in checks:
        try:
            metrics = cadence(record.get("tempo"), text, brief.get("seconds"))
            # Apply only to selected high-frequency passages, never to a performance intro or coda.
            length = metrics["duration"]
            target = timing(brief)
            if target["start"] is not None and (record["tempo"]["start"], record["tempo"]["end"]) != (
                    target["start"], target["end"]):
                errors.append("交锋统计须覆盖约定的整段，不能只摘其中最快的几秒")
            rate = 35/15 if target["extreme"] else 1.6
            if target["count"] is not None:
                insufficient = metrics["count"] < target["count"]
            else:
                insufficient = (metrics["rate"] < rate or metrics["max_gap"] > 2 or
                                metrics["longest"] < min(6, math.ceil(length*2)))
            if insufficient:
                errors.append("快打密度不足，须核对连续威胁或调整已选节奏。"
                              f"共{metrics['count']}次，{metrics['rate']:.2f}次/秒，"
                              f"最长相邻间隔{metrics['max_gap']}秒，连续{metrics['longest']}次")
            if target["start"] is None and brief.get("seconds") and length < min(3, brief["seconds"]):
                errors.append("快打段过短，不能用局部两招代表整段")
        except ValueError as exc:
            errors.append("tempo: " + str(exc))
    clean = positive(text)
    selected = expected["intake"]["selected"]
    if "continuous_view" in checks and re.search("切到反打|换机位|切到特写|硬切|跳切", clean):
        errors.append("动态长镜头中出现换机剪切")
    if "impact_style" in checks:
        effect = "冲击波|扩散|外翻|气浪|震波|冲开|成环" if selected["impact"] == "wave" else "色块|网点|速度线|漫画"
        if not re.search(effect, clean):
            errors.append("没有落实选定的冲击表现")
    if "finish" in checks:
        finish = selected["finish"]
        patterns = {"charged": "蓄|蓄力|绷|沉身|抽空|收紧|聚拢|凝|压成|屏息",
                    "element": "冰|火|雷|水|风|土|焰|元素|霜|电|雪|岩",
                    "clash": "对轰|对撞|相撞|互撞|相抵|相压|碰撞|相持", "close": "贴身|近身|肩撞|撞肩|肘击|寸劲|寸拳|贴近|抵住"}
        if finish == "open" and re.search("终结技|大招|击败|斩杀", clean):
            errors.append("悬念收尾被改成终结")
        if finish in patterns and not re.search(patterns[finish], clean):
            errors.append("缺少已选终结方式的动作证据")
    if "pressure" in checks and re.search("平等对攻|势均力敌|双方轮流进攻|敌人反杀|敌人逆转", clean):
        errors.append("单方压制被改为平等对攻或逆转")
    if "view_choice" in checks and re.search("全程锁定肩后|全程固定过肩|玩家操控视角一镜到底", clean):
        errors.append("镜头与所选电影分镜冲突")
    if "pacing_choice" in checks:
        style = expected["intake"]["selected"]["pace"]
        if style == "heavy" and not re.search("蓄|压|砸|撞|震|沉|滞|退|崩|凹|停|坠", clean):
            errors.append("重击没有可见的重量或受力")
        if style == "duel" and re.search("极限快打|高频抢攻|全程高速对攻", clean):
            errors.append("选择留顿拆招，正文仍为全程抢攻")
    if "natural" in checks and re.search("冲击帧|闪帧|反相闪", positive(text)):
        errors.append("明确选择无闪帧，实际正文仍有闪帧")
    if "visible_impact" in checks:
        spec = expected.get("director", {}).get("impact", {})
        if not spec.get("required") or not spec.get("policy", {}).get("strong"):
            errors.append("强冲击选择未传入命中检查")
        if not re.search("明暗|反相|反色|负片|版画|剪影|色块|高反差|黑白|双色|抽色|撞色|轮廓线", positive(text)):
            errors.append("缺少可辨的冲击画面变化，火星或普通发光不能代替")
    return errors
