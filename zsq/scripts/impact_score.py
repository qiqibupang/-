"""Match visible turning points to the palette and audit the finished prose."""
import re

from director_core import split, positive

# The 1080-wide baseline is an authoring guide, not a claim about a render.
LEVELS = (
    (2, (4, 6), "单侧三分之一"),
    (3, (6, 10), "三分之一至半屏"),
    (4, (8, 12), "半屏"),
    (6, (12, 16), "半屏偏满"),
    (8, (16, 20), "全构图"),
)
COUNT = r"([一二两三四五六七八九十\d]+)(?:处|次|个|组|拍)"
TAG = r"冲击帧|命中帧|闪帧"
ROLE = (
    ("bind", r"收腰|锁腰|锁住|锁足|锁踝|咬死|勒紧|封锁|锁死|缠紧|绷紧|扣住双踝", "契约锁链"),
    ("palm", r"(?:手掌|巨掌|掌心|落掌|掌击|拍下|一掌).{0,12}(?:压|砸|撞|拍|落|击)|掌击|落掌", "掌击压面"),
    ("deflect", r"砸歪|射歪|打歪|击歪", "箭簇爆开"),
    ("lift", r"挑开|挑飞|上挑|掀开|震开|挑起|下沿", "上挑抛击"),
    ("drive", r"打退|震退", "崩口外翻"),
    ("breach", r"破防|破甲|撞凹|砸凹|撞瘪|崩甲|甲面崩|盾裂|打碎|打裂|砸裂|击裂|击碎|压碎", "蛛网放射裂痕"),
)
# These are fallback shapes, never new moves. The contact-specific reference
# (a butt strike, parry, etc.) always takes priority.
FAMILY_IMAGE = {
    "爆碎": "崩口外翻", "切割穿刺": "楔入穿刺", "能量场": "脉冲扩环", "封锁生长": "锁环嵌套",
    "异变": "空间折叠空间维度", "显形": "灵体凝形", "元素": "冰封压印",
}


# Bind the visual choice to a real contact, not a weapon elsewhere in the scene.
def role(cue):
    return next((name for name, pattern, _ in ROLE if re.search(pattern, cue)), "")


def image(cue, family):
    if family == "元素" and not re.search("冰|凝霜|冻结|结冰", cue):
        return None
    if family == "封锁生长" and not re.search("链|绳|扣|锁腰|收腰|咬死|锁足|锁踝", cue):
        return FAMILY_IMAGE[family]
    return next((title for _, pattern, title in ROLE if re.search(pattern, cue)), FAMILY_IMAGE.get(family))


def frame_policy(text, required, unique):
    request, _, context = text.rpartition("\n")
    current = request or text
    count = re.search(COUNT + r"(?:高反差|强|重|清晰|不同的|明显的?|局部|连续)*?(?:" + TAG + ")"
                      + "|(?:" + TAG + r")(?:共|要|有|放|给|加|安排|只要|仅)?" + COUNT, current)
    n = None
    if count:
        word = next(x for x in count.groups() if x).replace("两", "二")
        n = int(word) if word.isdecimal() else "一二三四五六七八九十".find(word) + 1
    if count and not n:
        raise ValueError("冲击帧数量须为正整数，十以上用阿拉伯数字")
    if not n:
        carried = re.search(r"(?:^|[，。；、\s]|沿用|保留|仍需|必须|继续)" + COUNT +
                            r"(?:高反差|明显的?|强|清晰|局部)*(?:" + TAG + ")", context)
        if carried and re.search("之前|上次|旧稿|旧版|取消", context[:carried.start()][-12:]):
            carried = None
        if carried:
            word = carried[1].replace("两", "二")
            n = int(word) if word.isdecimal() else "一二三四五六七八九十".find(word) + 1
    local = bool(re.search(r"只(?:要|用|做|留|加)?局部|禁止全屏|不要全屏|局部冲击帧", text))
    strict = required and bool(re.search(r"高反差|强冲击|强化冲击|冲击帧.{0,6}(?:加强|强化)|强烈冲击|冲击帧要明显", current))
    contrast = strict and not re.search("原色|配色不变|不改色|指定配色|不要变色|色彩不变", text)
    return dict(no_hold=bool(re.search("不(?:用|要|许)?(?:停顿|顿帧|卡肉)|禁用卡肉|禁止卡肉|全程常速", text)),
                no_shake=bool(re.search("固定机位|镜头不动|固定镜头|不震|禁震|不要震|不许震", text)),
                count=n or (1 if unique else None), local=local, contrast=contrast, strong=strict,
                no_black=bool(re.search(r"(?:无|不|别|禁|避免|拒绝|防止|去掉)[^。；，\n]{0,10}黑屏", text)),
                render="同构图只在实触一帧分离明暗面，形体不消失；下一帧回彩，受力延续",
                palette="现场暗部、施力主色、白色受力边三层；保留指定色，按受力方向扩大形状")


def arrange(spec, shots, gallery, fixed=False, player=False):
    """Select reversals in order. Preserve adjacent exchanges, never invent contact."""
    if not spec:
        return
    policy = spec["policy"]
    pool, reveals = [], []
    for index, shot in enumerate(shots):
        for beat in shot["contacts"]:
            key = role(beat["cue"])
            title = image(beat["cue"], beat["family"])
            if title and not beat.get("references"):
                sources = [x for x in gallery if x["title"] == title]
                beat["references"] = [x["id"] for x in sources]
                if sources:
                    beat["study"] = "借“" + title + "”的空间关系，按施力方向和实际材质改写"
            if beat["family"] == "显形":
                reveals.append((index, beat, key))
                continue
            if not spec["required"] or re.search("撬开|撞开.*链|挣脱", beat["cue"]):
                continue
            if beat["level"] == 1 and not key:
                continue
            pool.append((index, beat, key))
    if not pool and spec["required"]:
        pool = reveals
    if not pool:
        return
    # An explicit number wins. With no count, accent only meaningful changes.
    candidates = [x for x in pool if x[2] or x[1]["level"] >= 4]
    limit = policy["count"] or min(len(candidates) or 1, 4)

    def priority(i):
        _, hit, key = pool[i]
        return hit["level"] == 5, bool(key), hit["level"], i

    selected = sorted(range(len(pool)), key=priority, reverse=True)[:limit]
    if player:
        # Spread attention across decisions before assigning secondary impacts.
        # A collision with scenery is often a consequence of the same strike.
        from game_camera import motif
        order = sorted(range(len(pool)), key=priority, reverse=True)
        selected, moments, kinds = [], set(), set()
        for distinct in (True, False):
            for i in order:
                idx, beat, _ = pool[i]
                kind, _, _ = motif(beat["cue"], beat["family"])
                if len(selected) >= limit or i in selected:
                    continue
                if distinct and (idx in moments or kind in kinds):
                    continue
                selected.append(i)
                moments.add(idx)
                kinds.add(kind)
    chosen = [pool[i] for i in sorted(selected)]
    accents = []
    for ordinal, (idx, hit, key) in enumerate(chosen):
        final = hit["level"] == 5 or (ordinal == len(chosen)-1 and
                bool(re.search("压垮|终结|终击|决胜|最后一击", hit["cue"])))
        scale = {1: (hit["level"],), 2: (2, 4), 3: (1, 3, 4), 4: (1, 2, 3, 4)}
        level = scale.get(len(chosen), ())[ordinal] if len(chosen) <= 4 else min(4, hit["level"])
        if final:
            level = 5
        elif key == "breach":
            level = max(level, 4)
        hold, shake, area = LEVELS[level-1]
        axis = {"lift": "随挑势上移", "bind": "沿锁链回拉", "palm": "沿掌压下沉",
                "breach": "逆冲势后挫"}.get(key, "顺实际受力轴")
        frame = dict(level=level, area="仅接触区" if policy["local"] else area,
                     hold=0 if policy["no_hold"] else hold,
                     shake1080=[0, 0] if fixed or policy["no_shake"] else list(shake),
                     axis="固定不震" if fixed or policy["no_shake"] else axis,
                     graphic=hit["geometry"], recover="下一帧回到原色，重心接着移动，衣摆与碎屑不停")
        accents.append(dict(shot=idx, span=shots[idx]["span"], cue=hit["cue"], key=key, frame=frame,
                            references=hit.get("references", [])))
    spec["accents"] = accents


TOUCH = r"触|击|打|压|架|穿|撞|砸|拍|掀|拦|挑|刺|切|斩|封|碰|扣|勒|锁|咬|合|绷|抵|抡|扎|劈|锤|扫|磕|钉|绞|入|顶|崩|紧|裂|挤|斜挡|相交|缠|破|擦|落|下沿|合拢|冻|凝|显形|封住"
FORM = r"十字|纹|弧|切线|亮边|轮廓|反相|反色|负形|闪|亮|剪影|色|白|黑|线|口|光|痕|影|楔|环|裂|碎|钉|角|链|收拢|翻转|硬边|明暗|星芒"
RESULT = r"退|滑|冲|崩|破|断|沉|压|动|停|响|飞|弯|撞|弹|震|砸|跪|偏|折|爆|裂|碎|扬|甩|翻|失|坠|摔|抬|倾|陷|摇|晃|掉|落|松|屈|滚|下|散|掀|侧|躲|歪|仰|僵|勒|张|起|颤|拉|拽|错|撑|扑|绷|脱|刺入|倒|正|斜|带开|撕开"
WEAK = r"^(?:(?:一帧|一点|几粒|局部|点点|一丝|一小|贴刃|一弯|一缕|一团|沿刃|仅|微|明|金|银|白|色|亮|冷|火|短|小|的|闪|迸|溅|出|芒|星|光|刺|裂|跳|喷|散|花|开)+)$"


def inspect_accents(spec, evidence, spans, body):
    policy = spec.get("policy", {})
    expected = spec.get("accents", [])
    issues = []
    chunks = split(body)
    # Ignore global labels, count authored numbered hits in the actual action.
    marks = re.findall(r"(?:冲击帧|命中帧|闪帧)\s*(?:[①-⑳]|第?[一二三四五六七八九十\d]+(?=[，：、. ]))|第[一二三四五六七八九十\d]+处(?:冲击帧|命中帧|闪帧)", body)
    if marks and re.search(r"终击(?:连续)?[两二2]帧", body) and not re.search(r"处冲击帧，终击|冲击帧[①-⑳]，终击", body):
        marks.append("终击")
    count = policy.get("count") or max(len(expected), len(marks))
    if count and (len(evidence) < count or (policy.get("count") and len(evidence) != count)):
        issues.append(f"冲击重音应核对{count}处，实际{len(evidence)}处")
    if marks and len(marks) != len(evidence):
        issues.append("正文标出的冲击帧与记录数量不一致")
    if policy.get("no_black") and re.search(r"黑屏|全黑|纯黑底|黑场|整屏黑", positive(re.sub(
            r"(?:无|不|别|拒绝|禁止|避免)(?:出现|使用|切成|要|再|给|做|许|准|加|进)*黑屏", "", body))):
        issues.append("实景轮廓被黑屏替代")
    # Where events were inferred, allow the writer to add real contacts, but
    # still require each planned reversal in its own time window.
    pending = list(expected)
    shapes = {}
    for i, ((start, end), item) in enumerate(zip(spans, evidence)):
        hit, look, after = [item[k].strip() for k in ("hit", "look", "after")]
        tag = f"冲击{i+1}"
        segment = body[start:end]
        if len(segment) > 320 or not all(re.search(pattern, val) for pattern, val in
                [(TOUCH, hit), (FORM, look), (RESULT, after)]):
            issues.append(tag+"须有相邻的接触、可辨主形和受力后果")
        target = pending[0] if pending else {}
        if target.get("span"):
            section = next((s for span, s in chunks if span == target["span"]), "")
            if segment not in section:
                target = {}
        if target:
            pending.pop(0)
        game = target.get("frame", {}).get("game")
        if game:
            kind = game["change"]
            # Compare the visual construction, ignoring a mere change of colour.
            signature = re.sub(r"一帧|[红橙黄绿青蓝紫金银灰粉黑白冷亮色的]", "", look)
            if signature and signature in shapes and shapes[signature] != kind:
                issues.append(tag+"不同受力只换色，未改变冲击形状")
            shapes[signature] = kind
            if ((kind == "挑开" and re.search("下压|向下|下坠", look)) or
                    (kind == "压架" and re.search("上挑|向上|上扬", look))):
                issues.append(tag+"冲击形状与实际力向相反")
        if target.get("key") and role(hit) and role(hit) != target["key"]:
            issues.append(tag+"与计划受力类型不一致")
        if target.get("frame", {}).get("level", 0) >= 4 and re.fullmatch(WEAK, look):
            issues.append(tag+"重击只有局部发亮，缺少能读出力向的结构")
        if not policy.get("strong"):
            continue
        if re.fullmatch(WEAK, look) or not re.search("十字|线|影|楔|环|纹|块|面|弧|缝|扣|链|反相|裂|翻转|剪影|形|断|痕|角|轮廓|明暗|星芒|扇", look):
            issues.append(tag+"缺少冲击主形，普通火花不足")
        frame = target.get("frame", {})
        if frame.get("level") == 5 and not policy.get("local") and not re.search("全幅|整幅|满屏|全屏|整个画面|全画面|全构图|整张", segment):
            issues.append(tag+"缺终结构图变化")
        if not re.search(r"一帧|单帧|瞬间|骤然|一闪|一刹|冲击帧|闪帧|硬切明暗", segment):
            issues.append(tag+"没有瞬时画面变化")
        if not policy.get("no_hold") and not re.search(r"卡肉|短挫|骤停|压停|受阻|顿帧|顿住|定住|凝滞|锁定", segment):
            issues.append(tag+"缺接触阻力")
        if re.search(r"卡肉\s*(?![2-8]\s*帧)\d+\s*帧", segment):
            issues.append(tag+"卡肉应与单帧变调分开，常规目标2至8帧")
        if not policy.get("no_shake") and frame.get("shake1080") != [0, 0] and not re.search("震|振|后坐|后冲|回弹|回稳", segment):
            issues.append(tag+"缺机位受力")
        if not re.search("回彩|复色|恢复原色|回到原色|恢复实景|回实景|回到实景|恢复常速|原色不变", segment):
            issues.append(tag+"缺回彩承接")
    if pending:
        issues.append("计划中的重音缺失或与对应时间段不一致")
    return issues
