"""Offline impact design. Candidates describe an existing contact, never a new attack."""
import re

# The instrument supplies a contact point. The actual action may change the geometry.
TOOLS = (
    (r"锁链|铁链|金链|链[条节尾]|锁扣|绳索|锁腰|环咬死", "软兵", "封锁生长", "链节闭合的受力点"),
    (r"金锋|飞锋|重锋|锋雨|飞刃", "飞锋", "切割穿刺", "飞锋与承力面交界"),
    (r"领域|界域", "领域", "能量场", "边界经过的地标"),
    (r"阵法|法阵|符阵|剑阵|结界", "阵法", "封锁生长", "最后闭合的节点"),
    (r"咒术|诅咒|咒印|符咒", "咒术", "异变", "印记边缘"),
    (r"异能|空间折叠|时空|时间倒流|重力", "异能", "异变", "错开的参照物"),
    (r"步枪|枪械|手枪|机枪|霰弹|射击|弹头|子弹|开枪|狙击", "现代武器", "切割穿刺", "弹着面"),
    (r"暗器|飞镖|飞针|飞刀|针雨|手里剑", "暗器", "切割穿刺", "首枚落点"),
    (r"弓|箭|弩", "弓弩", "切割穿刺", "箭尖所抵的一层"),
    (r"重锤|锤|斧|钺|重型器械|攻城", "重械", "爆碎", "受压面下缘"),
    (r"枪|戟|矛|棍|长杆", "长兵", "切割穿刺", "杆身或锋端实际受阻处"),
    (r"刀|居合", "刀", "切割穿刺", "刃口入射处"),
    (r"剑", "剑", "切割穿刺", "剑锋与目标相交处"),
    (r"拳|掌|腿击|膝撞|踢|肘|徒手|肉搏|摔", "拳脚", "爆碎", "最先压扁的轮廓"),
    (r"法术|咒术|术式|法相|召唤|火球|落雷|冰封", "法术", "能量场", "术式触及的表面"),
)
SHAPES = (
    (r"召唤|显形|法相出现|法相凝|分身现", "显形", "沿新轮廓分开遮挡，借原景尺寸显出体量"),
    (r"禁锢|困住|锁住|锁腰|收腰|锁足|锁踝|锁死|咬死|绷紧|勒紧|合拢|封锁|缠紧|结阵", "封锁生长", "两侧先逼近，最后一道缝闭上才给重音"),
    (r"错位|倒转|折叠|扭曲", "异变", "交界两侧只偏开一条参照线，留原位可辨"),
    (r"融化|汽化|蒸发|凝霜|结冰|冻结|冰封|引燃|导电", "元素", "相变沿接触面爬开，保留未变化的对照边"),
    (r"震碎|撞碎|砸|压垮|压塌|压凹|撞凹|撞瘪|砸凹|打碎|击裂|砸裂|打裂|撞裂|撬开|撞开|崩断|破甲|震开|掀开|破防击退|落掌|粉碎|崩裂|重拳|肘击|击碎", "爆碎", "压痕先收窄，再沿力向弹开几块有厚度的断面"),
    (r"横扫|横斩|横切|劈|挑|斩|挥砍|互砍|对砍", "切割穿刺", "循弧线留一段前细后宽的断痕，出口偏向挥动侧"),
    (r"穿盾|射穿|射中|贯穿|穿透|(?<!冲)刺|扎入", "切割穿刺", "尖端压出小窝，沿入射线拉成窄口"),
    (r"坍缩|内收|吸入", "能量场", "外缘向内卷，越接近中心间隔越紧"),
    (r"对波|对轰|冲击波|扩散|震波", "能量场", "压扁接触面，薄弧沿切向推开"),
)
STYLES = (
    (r"水墨", "以留白划出重心，沿受力方向拖干笔"),
    (r"网点|漫画", "改变网点疏密，交点留成锐利负形"),
    (r"木刻|版画", "让刻痕向受力侧聚拢"),
    (r"剪纸", "让前后剪影沿接缝错开一层"),
    (r"铅笔|素描", "顺势压密排线，转折处断笔"),
    (r"像素|8bit", "用整块阶梯边标出受力面"),
    (r"浮世绘", "靠重叠轮廓和弯曲纹样传递推力"),
    (r"霓虹|赛博", "仅交点的轮廓提亮，保持暗面通透"),
    (r"矢量|扁平", "用色面相切表现挤压，边缘利落"),
    (r"厚涂", "用厚薄笔触带出材质折面"),
    (r"赛璐璐", "交点切出硬边亮面，阴影压成两块"),
    (r"日漫|动画|二次元", "压短运动侧轮廓，反侧用疏线放开"),
)
FRAME = r"冲击帧|命中帧|闪帧|黑白闪|反色闪|负片闪|impact[ -]?frames?"
DENY = r"(?:不要|不用|不加|不许|不做|不需要|禁止|禁用|去掉|取消|避免|无需|不使用|无(?=特效|冲击帧|命中帧|闪帧))(?:再|任何|加|用|做|额外|出现|出|加上|使用|的)*"
OFF = DENY + r"(?:任何|所有|视觉|额外|整屏|全屏)*(?:冲击帧|命中帧|闪帧|黑白闪|负片闪|反色闪|特效|特技|impact[ -]?frames?)"
BUTT = r"(?:枪尾|杆尾|矛尾|枪柄|棍端|刀柄|剑柄|棍尾|枪杆末端).{0,9}(?:反磕|磕|顶撞|顶入|杵|撞|捣|砸|击中)"
BRACE = r"横(?:枪|杆|刀|剑|矛).{0,5}(?:架|托|挡)|横架|架住|硬架|格挡|斜封"
WAVE = r"冲击环|冲击波|气浪|震波|余波"
CLASH = r"对轰|对波|对撞|正撞|相撞|碰撞|撞在一起|撞住|硬碰"
POWER = r"大招|必杀|冰龙|火龙|雷刃|雷龙|巨刃|法术|法相|巨像|光束|能量|剑气|雷霆|风暴"
FINAL = r"终结|终击|决胜|最后一击|终招|收官一击"
EVENT = BRACE + "|" + WAVE + "|" + CLASH + "|" + BUTT + r"|反磕|削断|封开|斜挡|召唤|法相|凝霜|结冰|汽化|折叠|开枪|射中|击穿|合拢|结阵|锁住|收腰|锁腰|锁足|锁踝|咬死|锁死|勒紧|禁锢|压垮|压塌|压凹|打退|震退|破甲|打碎|打裂|击裂|击歪|砸裂|撞裂|挑开|挑飞|震开|掀开|撬开|崩断|落掌|打击|命中|击中|撞|砸|(?<!冲)刺|挡|架开|擦过|碰|扫|斩|劈|互砍|对砍|破防|击飞|击退|重击|终击|终结|穿盾|显形|落雷|封锁|展开|对轰|冰封"
PHYSICAL = r"写实|真人|实拍|纪实"
LEVEL = ("", "擦开就走", "短促受阻", "压住再回弹", "支撑失守", "局势翻转")


def _tool(text):
    return next((entry[1:] for entry in TOOLS if re.search(entry[0], text)), None)


# Separate the implement doing work from the surface that resists it. Keep
# literal spans for inspection; do not infer an actor from the whole scene.
LOAD = r"锁腰|锁住|收腰|勒紧|锁足|锁踝|咬死|打退|震退|打碎|打裂|击裂|砸裂|砸歪|击歪|挑开|挑飞|穿盾|贯穿|射穿|掀开|震开|撬开|撞开|撞凹|压垮|砸住|砸中|砸向|架住|撞上|击中|射中|直刺|横扫|抵住|打中|压塌|压凹|砸|劈|撞"
SURFACE = r"护心甲|胸甲|甲面|盾面|盾缘|盾牌|木盾|腰甲|右戟|左戟|戟架|双戟|双踝|砖面|护腕|石板|石柱|枪杆|刀背|腰间|脚踝|甲|盾|戟|腰|腕|肩|臂|脚"
MISS = r"落空|刺空|扑空|挥空|击空|(?:(?:未能|没能|未|没有|并未|不曾|没|禁止|不要|不能)(?:真正|直接)?(?:命中|打中|击中|碰到|撞上|接触|近身|刺中|格挡|冲撞|攻击))"
TRAVEL = r"冲刺|突进|抢进|冲锋|疾跑|狂奔|追赶|俯冲|拔戟|起身|横移|后退|倒退"


def operands(clause):
    verb = re.search(LOAD, clause)
    if not verb:
        return "", "", ""
    left, right = clause[:verb.start()], clause[verb.end():]
    if verb[0] in ("锁腰", "收腰", "锁足", "锁踝", "咬死"):
        right = "腰" if "腰" in clause else "踝" if "踝" in clause else "脚" if "足" in clause else "锁扣"
    surface = re.search(SURFACE, right)
    if verb[0] == "穿盾":
        right = "盾"
    return left, verb[0], surface[0] if surface else right[:10]


def _beat(clause, tool, physical):
    name, family, anchor = tool or ("依动作", "看受力面", "实际接触点")
    geometry = next((pattern for _, kind, pattern in reversed(SHAPES) if family == kind),
                    "按原稿受力轴提亮受阻轮廓，先核对是挤压、划过还是穿透")
    for regex, kind, pattern in SHAPES:
        if re.search(regex, clause):
            family, geometry = kind, pattern
            break
    if re.search("挡下|挡住|被挡|弹开|未穿透", clause):
        geometry = "受力面向内压紧，接点随回弹缩回，不画贯穿或额外破坏"
    elif re.search("格挡|招架|架开|轻挡|擦过", clause):
        geometry = "沿接触面的切线一滑即断，露出偏转方向"
    elif family == "爆碎" and not re.search("石|砖|甲|岩|盾|木|碎|裂|墙", clause):
        geometry = "受力处先压平，褶皱或边线向两侧挤开"
    elif physical and family in ("异变", "能量场", "显形"):
        geometry = "用原有材质的反光变化勾出作用边界"
    level = next((n for n, words in (
        (5, "终结|终击|决胜|最后一击"), (4, "破防|击飞|击穿|大招|必杀"),
        (1, "轻挡|轻碰|擦过|架开"), (3, "重击|重斩|重拳|贯穿|击退|砸|碰撞|显形|封锁")
    ) if re.search(words, clause)), 2)
    # A weapon can strike with either end, block, or channel an unrelated effect.
    if re.search(WAVE, clause):
        family, anchor, level = "能量场", "传播前缘", 3
        geometry = "从已有接点外扩，近处先起屑，远处后响应，不另造一次碰撞"
    elif re.search(CLASH, clause) and re.search(POWER + "|对轰|对波", clause):
        family, anchor, level = "能量场", "两股力的交界", 4
        geometry = "先见两条来路，交界压扁成尖对尖的负形，亮点向外推开，回到施力双方"
    elif re.search(BUTT, clause):
        family, anchor, level = "钝击", "握柄末端与承力面", 3
        geometry = "圆端受阻，接触面向内短压，震动传到握手和承力者，随即分开"
    elif re.search(BRACE, clause):
        family, anchor = "架压", "两件兵器相交处"
        if re.search("斜封|拨开|斜挡", clause):
            level, geometry = 1, "掠过即偏转，用偏开的尖端带出反手方向"
        else:
            level, geometry = 3, "交线短停，握点下沉，肘、支脚、支撑面先后承压"
    elif re.search("横扫|横斩|削断|横切", clause):
        family, anchor = "横切", "扫过的切线与障碍边缘"
        geometry = "前景贴着刃线划过，扫空不画命中，只在真实接触处留下切口"
    if re.search(FINAL, clause):
        level = 5
    elif re.search("轻挡|轻碰|轻磕|擦过", clause):
        level = 1
    source, action, target = operands(clause)
    if re.search("压垮|压塌|破甲|打碎|砸裂|击裂|撞凹|破防", clause) and level < 4:
        level = 4
    if re.search("锁腰|锁踝|收腰|咬死|锁足|锁住", clause):
        family, anchor = "封锁生长", "最后一节闭合，支点先停、惯性后到"
    elif re.search("撬开|撞开|崩断", clause) and re.search("链|索|锁", clause):
        family, anchor, geometry = "爆碎", "绷紧的链节", "断端沿张力方向分开，保留回甩"
    elif re.search("压垮|撞凹|压凹|砸凹|落掌", clause):
        anchor = target or "承力面"
        geometry = "沿来势压出凹面，边缘向外折，承力支点后失守"
    elif re.search("打退|震退", clause):
        family, anchor, geometry = "爆碎", target or "承压面", "接触面先压紧，脚底反向滑移，沿受力轴撒出碎屑"
    elif re.search("砸歪|击歪|打歪|拨偏", clause):
        anchor, geometry = target or anchor, "一侧边缘受压，另一侧翘起，防具带动握点扭转"
    elif re.search("震开|掀开|上挑", clause):
        anchor, geometry = target or anchor, "从接触下缘沿挑起方向翻开，握点后退"
    # Keep explicit controller separate from summoned or released implement.
    actor = re.match(r"^([^，。]{1,8}?)(?:挥|以|用|持|抬|驱动|操纵|挥动|发射|射出|召出|投出|甩出|催动|借)", source)
    return dict(cue=clause[:90], actor=actor[1] if actor else "", source=source, action=action, target=target,
                tool=name, anchor=anchor, family=family,
                geometry=geometry, level=level, weight=LEVEL[level])


def events(text):
    """A separated modifier belongs to the next action, never a made-up extra strike."""
    pending = ""
    active = None
    for part in re.split(r"[，,。；;、！!\n→]+|然后|接着|再用|随即|(?<=斜封)后|(?<=命中)后|(?<=锁腰)后", text):
        part = part.strip()
        if not part:
            continue
        if re.fullmatch(r"(?:这是|这一记|只在)?(?:" + FINAL + r")[：:]?", part):
            pending = part
            continue
        clean = re.sub(FRAME, "", part, flags=re.I)
        # A sprint is locomotion, even with a spear. A subsequent stab in
        # the same clause still counts. Resolve mixed implements per contact.
        if re.search(MISS, clean):
            clean = re.split(r"却|随后|转而|再|反手", clean)[-1]
            if re.search(MISS, clean):
                continue
        source, verb, _ = operands(clean)
        owner = _tool(source) if verb else _tool(clean)
        if not owner and re.search("咬死|锁腰|锁足|锁踝|收腰", clean):
            owner = _tool("锁链")
        if owner:
            active = owner
        if not re.search(EVENT, clean):
            continue
        yield pending + (clean if re.search(MISS, part) else part), active
        pending = ""
    if pending:
        yield pending, active


def contacts(text, tool=None, physical=False):
    return [_beat(cue, local or tool, physical) for cue, local in events(text)]


def design(text, routes):
    """Distinguish a carried requirement from examples or past failed attempts."""
    request, _, context = text.rpartition("\n") if "\n" in text else (text, "", "")
    if re.search(OFF, request, re.I) or set(routes).intersection({"design", "review", "technical", "generate"}):
        return {}
    positive = re.sub(DENY + r"[^，。；、\s]*", "", request)
    required = "impact_only" in routes or bool(re.search(FRAME, positive, re.I))
    inherited = re.search(r"(?:保留|沿用|仍需|仍要|必须|要求|继续|加强|强化|限定)[^，。；\n]{0,20}(?:" + FRAME + ")", context)
    if not inherited:
        inherited = re.search(r"(?:^|[，。； ])(?:日景|高反差|全幅|局部|多重|单重|连续)+(?:冲击帧|闪帧)(?=[。；， ]|$)", context)
    if (inherited and "fight" in routes and not re.search(OFF, context)
            and not re.search("旧稿|上次|之前|旧版", context[max(0, inherited.start()-10):inherited.end()])):
        required = True
    if not required and ("fight" not in routes or re.search(OFF, context) or not re.search(EVENT, positive + context)):
        return {}
    if not required and re.search(r"只(?:换|改|调整)(?:人|角色|机位|镜头|字幕|运镜|服装|颜色|音效)", request):
        return {}
    context = re.sub(DENY + r"[^，。；、\s]*", "", context)
    physical = bool(re.search(PHYSICAL, positive) or
                    (not any(re.search(k, positive) for k, _ in STYLES) and re.search(PHYSICAL, context)))
    style = "保留现场材质与受击边缘，靠形变和惯性读出重量" if physical else next(
        (look for source in (positive, context) for key, look in STYLES if re.search(key, source, re.I)),
        "沿用原画风，只拉开触点前后的明暗")
    palette = next((color for source in (positive, context) for key, color in (
        ("黑白|单色", "按指定明暗，不另加色"), ("冰|霜", "深蓝底、冷青断面、白色细边"),
        ("火|熔", "暗褐底、橙红外沿、浅金触点"), ("雷|电弧", "蓝黑底、紫色分叉、白色尖端")
    ) if re.search(key, source)), "原场景暗部作底，沿用施力者主色，亮点限在触区")
    if physical or re.search("配色不变|原色|保留.*色|禁.*色|不要.*色|不要.*闪|禁止.*闪", text):
        palette = "取现场已有色，触点只调明暗"
    elif re.search(r"[红橙黄绿青蓝紫金银灰粉黑白]色|配色", positive):
        palette = "按指定配色，原色铺底，主色沿受力线分布，亮度集中在接触处"
    tool = _tool(positive) or _tool(context)
    beats = contacts(positive, tool, physical) or contacts(context, tool, physical)
    if not beats and positive.strip() and not re.search(TRAVEL + "|" + MISS, positive + context):
        beats = [_beat(positive.strip(), tool, physical)]
    recovery = ("保持常速，接续同一握点与受力后的位移"
                if re.search(DENY + "慢|全程常速|全程不慢|不升格|不慢放", text)
                else "若有升格，保留次级运动，恢复常速或原色时接回握点，再读受力去向")
    unique = bool(re.search(r"(?:冲击帧|闪帧|黑白闪)[^，。；\n]{0,6}(?<!第)(?:一次|一处)|(?:唯一|只要一|仅一|只加一).{0,6}(?:冲击帧|闪帧|黑白闪)", positive))
    from impact_score import frame_policy
    policy = frame_policy(text, required, unique)
    unique = policy["count"] == 1
    if policy["contrast"]:
        style, palette = policy["render"], policy["palette"]
    return dict(required=required, unique=unique, policy=policy,
                locked="impact_only" in routes or bool(re.search(r"(?:只|仅|单)(?:给.{0,15})?[改加补调]|不改动作|动作不变|保留原|原文不动", request)),
                style=style, palette=palette, beats=beats,
                rhythm="轻触不拖拍，沿受力轴延长重击，最强对比留给一个关键转折",
                recovery=recovery)


def verify(spec, direction, body):
    """Bind visual accents to ordered excerpts. Semantic fit still needs human review."""
    if not spec:
        return ["没有允许的冲击帧计划"] if direction.get("impacts") else []
    impacts = direction.get("impacts") if isinstance(direction, dict) else None
    if (impacts is None or impacts == []) and not spec.get("required"):
        return []
    if not isinstance(impacts, list) or not impacts:
        return ["direction.impacts 需要触发、视觉和余势的正文摘录"]
    if spec.get("unique") and len(impacts) != 1:
        return ["只允许一处冲击重音"]
    cursor, spans = 0, []
    for i, item in enumerate(impacts, 1):
        start = None
        for field in ("hit", "look", "after"):
            quote = item.get(field) if isinstance(item, dict) else None
            if not isinstance(quote, str) or len(quote.strip()) < 2:
                return [f"冲击记录 {i} 缺少 {field} 原句"]
            at = body.find(quote.strip(), cursor)
            if at < 0:
                return [f"冲击记录 {i} 的 {field} 不在正文或偏离命中次序"]
            if start is None:
                start = at
            cursor = at + len(quote.strip())
        spans.append((start, cursor))
    from impact_score import inspect_accents
    return inspect_accents(spec, impacts, spans, body)
