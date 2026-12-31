"""Third-person combat is a camera choice, independent of fighting style."""
import re

from director_core import FIXED, SPAN, positive

PROFILES = {
    "portrait": ("人物展示肩后视角", "肩外留出对手与接点，兼顾主角手势与身段",
                 "跟随腰肩的实际动作轻移，身体可旋转，机位保持肩侧，不规定人物的步法",
                 "按人物选择应对，让手势和支撑脚清楚可见"),
    "advance": ("近战压进", "交锋落在外肩旁，主角占近侧，脚下留出一步",
                "跟入对手刚让出的脚印，近处地纹向下掠过，远标缓慢变大",
                "守方借格挡换线，压进者封路后再抢半步"),
    "retreat": ("远程退射", "肩外同时留出发射点、间距和追方脚下的路线",
                "跟腰胯同速倒行，近处地纹向远处流；视线锁敌，不追弹",
                "追方斜抢落点，主角面敌后撤中改线出手，保留要求的间距"),
    "flank": ("高速游击", "在将进入的一侧留出空位，目标保持在外肩之外",
              "随腰横移，近柱掠得快，远标慢移；换步时相机不绕人",
              "对手预封旧路线，主角踩实外脚改走空侧"),
    "heavy": ("重装强攻", "看清负重脚、承力面和目标重心，肩甲不遮握点",
              "跟沉髋落步，近地压过脚底，远处竖线稳定，阻力出现才制动",
              "先让支撑顶住，读清重心下沉再决定能否推开"),
    "boss": ("大型首领战", "略放宽，近侧保留玩家全身，远侧纳入敌人支脚与攻击源",
             "跟玩家避让，地影先越过近景参照，远处地标量出敌人身高",
             "从敌人预备动作读出威胁范围，移动离开危险区再寻找空当"),
}
ALIASES = dict(boss="大型首领|首领战|巨兽战|boss战", retreat="退射|退打|退战|边后?退边|倒退连射|面敌后撤|远程(?:压制|攻击|法师|射手|技能|作战)|倒退甩|后撤甩|倒步|甩墨|放风筝",
               flank="高速游击|侧闪游击|游击型|绕侧游击", heavy="重装强攻|重装推进|重装型", advance="近战压进|近战推进")
PLAYER = r"第三人称|玩家(?:操控|视角|跟随)|ACT(?:战斗|运镜|跟随|游戏)|(?:游戏|实机)(?:战斗)?(?:镜头|视角|跟拍)|张辽(?:式|那种|这套|一样的).{0,6}(?:游戏感|镜头|肩后|视角)"
OTHER = r"第一人称|旁观(?:者)?(?:机位|镜头|视角)|电影分镜|固定侧拍|自由运镜|上帝视角|俯视全局|侧面远景"
REJECT = r"(?:非|不再用|别用|不要|不用|取消|去掉|放弃|禁止|不采用|不使用)(?:再|用|采用)?(?:这套)?(?:第三人称|玩家视角|张辽式|ACT|游戏镜头|游戏视角)"
FINISH = r"终结|终击|绝杀|最后一击|决胜|必杀|大招|终招|击败|制胜"
RELEASE = r"命中|击中|撞实|打中|击穿|斩断|劈开|劈裂|压垮|轰穿|砸中|劈中|正中|落雷|斩落|撞破|砸裂|击败|轰碎|打碎|斩中|落掌"
LOAD = r"蓄力|蓄势|聚力|收束|绷紧|收紧|沉身|拧腰|屏息|引弓|压低重心|提笔|拉满|屈膝|沉髋|压成一线|抽空"
ANCHOR = r"战鼓|红鼓|石柱|门楼|宫门|城门|鼓台|铜莲|莲纹|桥墩|石灯|塔楼|城墙|钟楼|石碑|盾墙|立柱|石门|水面|地砖|砖缝|台阶|栏杆|旗杆|树干|地纹|岩柱|木桩|拱门|墙面|地面|积水"
TRACE = r"湿痕|裂|碎|破|尘|水花|水浪|水墙|涟漪|掀|震|晃|摇|颤|回响|痕|倒影|反光|飞溅|散落|余波|波纹|滑|垂|回落|停在|透出|完好|熄|伏地|倒下|跪"
NO_CUT = r"一镜到底|长镜头|不切镜|连续跟拍|镜头连续|连续镜头|同一肩侧"
SIDES = r"([左右])(?:斜?后(?:方|侧)?|肩后|肩外|后肩)"
MATERIAL = r"金属|铠甲|护甲|甲片|铜|铁|刃|木纹|石纹|石板|湿砖|雨水|积水|布料|披风|皮革|砂石|岩石|玻璃|水面|冰面|护盾|鳞片|皮毛|衣摆|甲面"
LIGHT = r"反光|反射|倒影|高光|光斑|轮廓光|背光|逆光|投影|明暗|冷光|暗面|掠光|泛光|映出|光带|阴影|光沿|折射|闪亮|一亮|映亮"


def wants(brief):
    """The current request beats an old example. A style name alone is not combat."""
    request = brief["request"]
    clean = positive(request)
    if re.search(REJECT, request, re.I) or re.search(OTHER + "|" + FIXED, clean):
        return False
    if re.search(PLAYER, clean, re.I):
        return True
    context = brief.get("context", "")
    return not re.search(REJECT, context, re.I) and bool(re.search(PLAYER, positive(context), re.I))


def configure(brief):
    options = brief.get("game_camera", {})
    if not isinstance(options, dict) or set(options) - {"profile", "side", "anchor"}:
        raise ValueError("game_camera 只接受 profile、side、anchor")
    request = brief["request"]
    text = request + "\n" + brief.get("context", "")
    clean = re.sub("无(?:大招|终结技|蓄力|冲击帧)", "", positive(text))
    profile = options.get("profile", "auto")
    if profile == "auto":
        profile = next((key for part in (positive(request), clean) for key, exp in ALIASES.items()
                        if re.search(exp, part, re.I)), "advance")
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ValueError("未知玩家镜头类型 " + str(profile))
    match = re.search(r"(?:机位|相机|镜头|从|在|锁定|保持).{0,12}?" + SIDES, clean)
    if not match:
        match = re.search(r"([左右])(?:斜?后方|肩后)(?:跟|运镜|视角|机位)", clean)
    side = options.get("side", match[1] if match else "右")
    if side not in ("左", "右"):
        raise ValueError("side 只能是左或右")
    anchor = options.get("anchor")
    if anchor is not None and (not isinstance(anchor, str) or not anchor.strip() or len(anchor) > 32):
        raise ValueError("anchor 需填写场内短地标名")
    named = re.search(r"(?:地标(?:为|是|用|选)|(?:用|拿|以)(?=[^。；，,\n]{1,12}(?:作为|当作|做|作)地标))"
                      r"([^，。；\n]{1,12}?)(?=(?:作为|当作|做|作)地标|[，。；\n]|$)", clean)
    if not anchor and named:
        anchor = named[1].strip(" “”「」")
    found = re.search("战鼓|红鼓|铜莲|城门|宫门|石柱|钟楼|石碑|塔楼|拱门", clean) or re.search(ANCHOR, clean)
    name = anchor or (found[0] if found else "场内固定参照")
    peak_wave = (re.search(r"击中|命中|正中|压垮|砸地|落雷|天雷|终结|大招|终击", clean)
                 and not re.search(r"(?:甩出|打出|射出|发出|发射).{0,8}冲击波", clean))
    return dict(profile=profile, type=PROFILES[profile][0], side=side, side_locked=bool(match or "side" in options),
                stationary=bool(re.search("站桩|定点施法|原地射击|原地不动|不许移动|不后退|不后撤", text)),
                anchor=name, anchor_locked=bool(anchor), continuous=not re.search("允许切镜|多机位|分切|允许换肩", clean),
                finish=bool(re.search(FINISH, clean)), charge=bool(re.search(LOAD, clean)),
                wave=bool(peak_wave and re.search(r"冲击波|冲击环|震波|气浪", clean) and
                          not re.search(r"(?:无|禁止|不要|取消|去掉)(?:任何)?(?:冲击波|冲击环|震波|气浪)", text)),
                water=bool(peak_wave and "水墙" in clean and "无水墙" not in text),
                render3d=bool(re.search("3D|次世代|写实游戏|张辽式", clean, re.I)
                              and not re.search("二维|2D|水彩|赛璐璐|扁平|不做3D", text, re.I)),
                protect=bool(re.search("不破坏|禁止破坏|不得破坏|不能破坏|地形完好|保持完好", text)),
                effects=not re.search("无特效|禁用特效|不要特效|不要冲击帧|无冲击帧", text),
                distance_lock=bool(re.search("固定距离|固定视场|同一.{0,8}距离|不推拉|禁止推拉", text)))


def motif(cue, family):
    """Name the change of force, not the object being hit."""
    for pattern, kind, graphic, reaction in (
        ("锁腰|扣紧|锁住|锁死|绷直|封锁|咬死", "封锁", "拉力线收向最后闭合处", "被锁支点先停，惯性仍向前"),
        ("掀开|挑飞|挑开|反挑|上挑|缴械", "挑开", "沿支点向上斜挑的一笔", "握点先松，兵器再离手或翻偏"),
        ("下砸|下压|砸低|反砸|沉压|砸歪", "压架", "折线沿承力杆向下压", "肘先塌，杆端再落"),
        ("破甲|肩撞|撞实|撞凹|盾裂|打碎|砸裂", "破防", "从受阻面向外放射的短纹", "受力面先凹，支撑脚后滑"),
        ("硬碰|交击|碰撞|格挡|撞上|硬接|架住|拨开", "交锋", "两条来向只在触点交成十字", "腕肘回缩，各自沿来路弹离"),
        ("天雷|雷击|落雷|雷霆", "贯落", "竖痕止于承力面，落地后横向扩散", "躯干下挫，支点触地才起波"),
        ("斩|劈|刀刃|横切", "斩切", "一笔沿刃路穿过受力轮廓", "受阻短挫，沿余势分开"),
    ):
        if re.search(pattern, cue):
            return kind, graphic, reaction
    return family, "沿实际来向勾出接触边", "保留握点，受力端先位移"


def surface(text, protect):
    """Use the brief's environment. No implicit sunset, drum or destructible prop."""
    for words, light, trail, cost in (
        ("雨|水面|积水|潮湿|湿砖", "反射把远灯拉入近景，踏水打散足下倒影", "先压出干斑，水缘再向外传播", "水滴落回，倒影在原地重新拼合"),
        ("木板|台板|木桥|鼓皮|战鼓", "擦光扫过纹理，接触影贴住支脚", "受压处短沉，震动传到边缘", "看清形变和回弹，只有剧本允许的破损才延续"),
        ("雪|沙|尘|泥", "背光分开飞粒和人物暗面，踏痕保留阴影", "支脚犁出轨迹，细粒慢半拍越过停点", "尘雪落回原轨迹，保留先前足印"),
        ("石|砖|城墙|地面", "斜光沿接缝递进，脚下阴影随重心压实", "以接缝量滑移，先读支点失守", "留住制动处的擦痕与位置"),
    ):
        if re.search(words, text):
            return dict(light=light, transfer=trail, rest="原物完好，次级运动回落" if protect else cost)
    return dict(light="以场内已有光源区分正背面", transfer="用原有参照量出位移", rest="停在原有参照旁")


# Carry only explicitly authored state; do not infer an injury from a clash.
STATE = {
    "guard": r"破甲|破防|肩甲崩|肩甲碎|盾裂|盾破|撞凹|甲片脱落",
    "grip": r"脱手|缴械|挑飞|打落|松手|握不住|打滑",
    "mobility": r"锁住|锁死|封腿|锁腰|截停|锁踝|绷直|退无可退|抵住墙|撞上",
}
RESET = {"guard": "换盾|重新披甲|修复", "grip": "拾回|捡起|接回|重新握|接住",
         "mobility": "挣脱|脱困|断链|松开|松落|解开|破锁|脱离"}


def remember(state, body):
    for phrase in re.split(r"[，,。；！\n]", body):
        for key, pattern in STATE.items():
            if re.search(RESET[key], phrase):
                state.pop(key, None)
            elif re.search(pattern, phrase):
                state[key] = phrase[-40:]


def apply(scene, brief, raw):
    cfg = scene["game_camera"]
    name, frame, motion, choice = PROFILES[cfg["profile"]]
    anchor = cfg["anchor"]
    if cfg["stationary"]:
        motion = "近侧保留站定的支脚，靠重心转移和对方位移读出空间"
        choice = "维持既定站位，靠对方路线和防守变化递进"
    shots = scene["shots"]
    active = [i for i, s in enumerate(shots) if not s.get("neutral")]
    if not active:
        return
    cfg["segments"] = active
    finish = next((i for i in reversed(active) if re.search(FINISH, positive(raw[i]))
                   and re.search(RELEASE, positive(raw[i]))), None)
    if finish is None and cfg["finish"]:
        start = next((i for i in active if re.search(FINISH, positive(raw[i]))), active[0])
        finish = next((i for i in reversed(active) if i >= start and re.search(RELEASE, positive(raw[i]))), None)
    if finish is None and (cfg["wave"] or cfg["water"]):
        # A charged strike can be the climax even without the word 终结.
        finish = next((i for i in reversed(active) if re.search(RELEASE, positive(raw[i])) and
                       (cfg["charge"] or re.search(r"水墙|冲击波|气浪", raw[i]))), None)
    cfg["finish_index"] = finish
    side = cfg["side"]
    cfg["setup"] = (f"从主角{side}后方跟腰胯，目标留在{side}肩外。{frame}。"
                    "未指定机位可从偏角25度、距约三米、略俯、身高占六成试排，按画幅和双方体量调整。")
    cfg["light"] = ("用现场光区分双方轮廓；硬面高光随转身移动，软料滞后，脚下接触影和扬起物滞后于落脚。"
                    if cfg["render3d"] else "沿用指定画风，用前后层遮挡、明暗差和落脚接触表现体积。")
    material = cfg["surface"] = surface(positive(brief["request"] + "\n" + brief.get("context","")), cfg["protect"])
    state = {}
    last = None
    for i in active:
        shot = shots[i]
        body = positive(raw[i])
        d = shot["direction"]
        cam = d["camera"]
        first = last is None
        after = finish is not None and i > finish
        peak = i == finish
        stage = "余势" if after else "决胜" if peak else "蓄势" if re.search(LOAD, body) else "推进"
        if peak:
            task = f"利用已出现的空隙，命中先改变承力部位，重心失守才波及{anchor}，在同一景别交代结果"
        elif after:
            task = f"留住{anchor}和双方末态，衣物或环境滞后回落，不能重置损伤"
        elif stage == "蓄势":
            task = f"把力量收在发力端，{anchor}保留在景深里，敌人最后可用的防守仍可见"
        elif d["phase"] in ("截停", "破防", "脱困", "破坏"):
            task = f"用{anchor}对照失位前后的距离，把改变的支撑交给下一拍"
        else:
            task = f"让{anchor}和近地参照发生不同幅度的相对位移，交代哪条路线还可走"
        if first:
            task = f"先交代{anchor}、双方和通路。" + task
        if cfg["protect"]:
            task += "；场地保持完好，只用光影、浮尘或水纹回应"
        if i == active[-1] and not peak and not after:
            task += "；停在指定结果，不补胜负"
        shift = motion if stage == "推进" and d["phase"] not in ("收束", "截停") else "跟支撑脚制动，留在原肩侧读清发力与结果"
        if shot.get("blocking", {}).get("mobile") and not cfg["stationary"]:
            shift = PROFILES["retreat"][2]
        if stage == "蓄势" and re.search("特写", body) and not cfg["distance_lock"]:
            shift += "；仅沿同一肩侧贴近再原路退回，保留目标位置"
        cam.update(frame=f"{side}肩外保留目标。{frame}", movement=shift)
        if cfg["distance_lock"]:
            cam["timing"] = "跟腰等距平移，保留视场，用受击者回弹读阻力"
        d["game"] = dict(profile=name, stage=stage, environment=task,
                         handoff=raw[last][-68:] if last is not None else "承接登场的朝向、持物侧和支脚",
                         look=cfg["light"] if first else "延续同一光向，用受力面的明暗变化标记位移")
        d["game"]["inherited"] = dict(state)
        if state:
            d["exchange"] += "；接续已写明的处境：" + "、".join(state.values())
        if after or (not peak and d["phase"] == "收束"):
            d["game"]["environment"] += "；" + material["rest"]
        elif peak or shot["contacts"]:
            d["game"]["environment"] += "；" + material["transfer"]
        if first:
            d["game"]["look"] += material["light"]
        remember(state, body)
        d["game"]["outgoing"] = dict(state)
        d["staging"] += "；" + d["game"]["environment"]
        if stage == "推进" and d["phase"] in ("逼近", "起势", "应变", "释放") and not scene["constraints"]["pressure"]:
            d["exchange"] += "；可选：" + choice
        if peak:
            d["feedback"] += f"；先读目标失守，再把同一股力传给{anchor}，收势留在玩家背后"
        for accent in d["impacts"]:
            f = accent["frame"]
            cue = accent["cue"]
            kind, shape, result = motif(cue, "承力")
            if peak and accent is d["impacts"][-1]:
                shape += f"；借{anchor}的现有轮廓作对照，禁止遮掉真实命中"
            f["game"] = dict(change=kind, shape=shape, consequence=result,
                             continuity="保留原肩侧、双方轮廓和接点；回彩接同一方向和握点")
        last = i


def inspect(scene, chunks, body):
    """Check the actual combat spans, not intro camera labels or editorial notes."""
    from combat_direction import shown, FAKE_CUT
    cfg = scene["game_camera"]
    ids = cfg.get("segments", [])
    if not ids:
        return []
    if scene["shots"][0]["span"] is None:
        chunks = [(None, body)]
    errors = []
    active = [(i, shown(chunks[i][1])) for i in ids]
    # An entrance is allowed to hand the camera to the player exactly once.
    if scene["shots"][0]["span"] is None:
        # The finished text may add timecodes absent from the original brief.
        active[0] = (ids[0], re.sub(r"(?:唯一一次|首次|登场后|定势后)切镜(?=.{0,22}(?:第三人称|玩家|肩后))",
                                    "进入", active[0][1], count=1))
    if ids[0] > 0:
        first = re.sub(r"^([^。；]{0,28}?)(?:切到|切至|切入|切换到|切成|切镜到|唯一一次切镜)(?=.{0,14}(?:第三人称|玩家|肩后|右后|左后))",
                       r"\1进入", active[0][1], count=1)
        active[0] = (ids[0], first)
    start = SPAN.search(body)
    opening = body[:start.start()] if start and scene["shots"][0]["span"] is not None else ""
    setup = shown(opening) + "\n" + active[0][1]
    action = "\n".join(x for _, x in active)
    text = shown(opening) + "\n" + action
    if not re.search("肩后|肩背|过肩|[左右]斜?后|背影|后肩|背对镜头", setup) or not re.search("跟|随|同步|同速|贴腰", setup):
        errors.append("玩家段入口要交代从哪侧跟谁移动")
    if cfg["render3d"] and not (re.search(MATERIAL, text) and re.search(LIGHT, text)):
        errors.append("3D质感缺少具体材质和现场光的响应")
    if cfg["protect"] and re.search(r"(?:地面|地板|台面|地砖|墙体|场地|"+re.escape(cfg["anchor"])+r").{0,6}(?:崩裂|碎裂|坍塌|炸碎|断裂|轰塌|裂开|炸开)", text):
        errors.append("场地要求完好，改用非破坏性反馈")
    if not cfg["effects"] and re.search(r"(?<!无)(?<!不加)冲击帧|负片闪|反色闪", action):
        errors.append("未允许闪帧")
    if cfg["continuous"] or scene["continuous"]:
        locked = cfg["side"] if cfg["side_locked"] else None
        for i, frag in [(-1, shown(opening))] + active:
            tag = "全局" if i < 0 else f"第{i+1}段"
            for m in re.finditer(r"(?:相机|镜头|机位|从|贴|沿|移至|换到|切至|转到|过)(?:在|从|沿|跟在|移到|贴着)?(?:主角|玩家|[\u4e00-\u9fff]{1,4}的)?"+SIDES, frag):
                if locked and locked != m[1]:
                    errors.append(tag+"玩家跟拍换肩或违反指定侧别")
                locked = m[1]
            frag = re.sub(r"(?:变线|侧身|斜向|抢步|交叉步|横移|变向|加速|冲刺|扭身)切(?:到|回|至)(?=街心|中路|侧翼|外侧|左侧|右侧|左路|右路)", "", frag)
            frag = re.sub(r"(?:不|无)(?:追弹|追刀|换肩|换机位|黑屏|硬切|跳切|切镜|冲击帧)", "", frag)
            if re.search(FAKE_CUT + r"|换肩|切至|切回|切镜|绕至正面|切侧拍|切侧面|敌方视角|"
                         r"(?:相机|机位|镜头)[^。，]{0,6}(?<!不)(?:追着?|跟着?|跟随|随)"
                         r"(?:刀尖|刀头|剑尖|兵器|箭头|弹道|子弹|墨锋|飞弹|箭矢|枪尖)"
                         r"(?:飞|甩|冲|转|走|摇|移动|推进|前进|$|[。，])", frag):
                errors.append(tag+"玩家连续段中途换肩、换机位或追兵器")
            if cfg["distance_lock"] and re.search("推近|推到|拉远|变焦|推镜|拉镜|贴近侧脸", frag):
                errors.append(tag+"跟距或视场被改变")
    mark = cfg["anchor"]
    if cfg["anchor_locked"]:
        initial = re.split(RELEASE + "|硬碰|交击|相撞|撞上|格挡|反砸", setup, 1)[0]
        if mark not in initial:
            errors.append("开场未建立指定地标 " + mark)
        if len(ids) > 1 and not any(mark in s for _, s in active[1:]):
            errors.append("地标只在开场出现，未参与后续空间变化")
    if scene["constraints"]["distance"] and re.search(
            r"贴身肉搏|贴身交锋|近身缠斗|(?:敌人|敌将|追方|追兵|对手)(?:已经|突然|趁机|成功|迅速)?(?:近身|贴身)|短兵相接|冲到.{0,5}面前|扑到.{0,5}身前|两人相撞", action):
        errors.append("远程退射必须保住敌我间距")
    for i, frag in active:
        if not cfg["stationary"] and re.search("原地踏步|人物不动|主角站定|锁死双脚", frag) and re.search("镜头.{0,5}(?:推近|前进|后退|拉远)|背景滚动", frag):
            errors.append(f"第{i+1}段只移动镜头无法证明角色位移")
        if re.search("场景重置|完好如初|破损消失|凭空复原|凭空回到手|突然换成另一把", frag):
            errors.append(f"第{i+1}段先前损伤或持物未经交代重置")
        if re.search(r"纯黑空屏|全黑空屏|黑屏|全屏纯黑|画面全黑|整屏黑场", frag):
            errors.append(f"第{i+1}段空屏丢失接点，须保留力向和原场轮廓")
        if re.search(r"冲击帧.{0,12}(?:换成另一|另切|切到|改变机位)|回彩.{0,8}(?:瞬移|换手|重置|换了把|回到起点)", frag):
            errors.append(f"第{i+1}段冲击前后未接续同一交点和姿势")
    if len(ids) > 1 and not re.search(ANCHOR + "|脚印|脚下|地表|地板|台板|远处|近景|近处|背景|退路|"+re.escape(mark), action):
        errors.append("连续跟拍缺少能比较距离的实景参照")
    final = cfg["finish_index"]
    if final is not None:
        segment = dict(active)[final]
        cue = re.search(FINISH, segment)
        hit = re.compile(RELEASE).search(segment, cue.start() if cue else 0)
        if not hit:
            errors.append("终结段未见实际接触或既定结果")
        else:
            before = "\n".join(s for i,s in active if i < final) + segment[:hit.start()]
            after = segment[hit.end():] + "\n".join(s for i,s in active if i > final)
            if re.search("冲击波先|尚未命中.{0,6}冲击波|未击中.{0,6}气浪|先炸开.{0,6}冲击波", before):
                errors.append("冲击波早于实际命中")
            if cfg["wave"] and not re.search("冲击波|冲击环|震波|气浪|环形.{0,5}浪|波前|扩散的光环", after):
                errors.append("命中后缺约定的冲击波传播")
            if cfg["water"] and not re.search("水墙|水幕|水浪|巨浪|浪墙", after):
                errors.append("命中后缺约定的水墙反馈")
            if cfg["charge"] and not re.search(LOAD, before):
                errors.append("要求的蓄力必须发生在终击之前")
            reaction = r"失衡|跪|砸地|塌|滑|后退|翻倒|倒退|折|伏|沉|退|坠|落败|倒地|屈|裂|破|断|飞出|凹|踉跄|弹开|停住|震退|崩|失守|压低|倒下|震开"
            if not re.search(reaction, after):
                errors.append("终结命中后缺受力、落脚或场地后果")
            if cfg["anchor_locked"] and (mark not in after or not re.search(TRACE+"|仍在|静止", after)):
                errors.append("终击后需交代原地标状态 " + mark)
    return errors
