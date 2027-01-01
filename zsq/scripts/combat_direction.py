"""Block the exchange first. Derive tracking, impact and recovery from that exchange."""
import re
from director_core import positive, split
from impact_score import arrange

ACT = r"第三人称|玩家(?:操控|跟随|视角)|过肩跟拍|肩后跟拍|ACT(?:战斗|跟随|运镜)|游戏(?:实机|操控|跟拍|视角)"
KITE = r"边(?:后)?退边(?:打|射|攻|施法)|边倒退边|倒退.{0,5}(?:打|射|攻|施法)|退射|退打|退中连射|面(?:朝|对)?敌.{0,5}(?:后撤|倒退|退步)"
STEP = r"退射|斜退|撤步|后撤|向后撤|后退|倒退|退步|退打|倒步|退中|边退|退[出过一二两三四五六七八九十\d半]+步?|向[左右]?后方[滑连疾急]*撤"
CHASE = r"冲刺|冲锋|抢进|斜突|追赶|追击|紧追|发起.{0,6}进攻|紧逼|突袭|追上来|逼近|强攻|斜冲|突进|追来|扑来|追上|压近|追着|强突|扑向|冲来|冲杀|追打|再冲|撞出|追过|跨过|硬顶|挤进"
FIRE = r"射|打|压制|施法|投|甩|笔|飞锋|金锋|飞刀|弓|箭|弩|法术|弹道|开火|连发|出招|反击"
DODGE = r"闪避|避开|架住|格挡|拨开|封挡|闪过|扑击|反击|反攻|改线|侧闪|撬|斜切"
CONTROL = r"锁腰|锁足|锁链|金链|收腰|禁锢|束缚|封锁|缠住"
REVERSE = r"挣脱|脱困|破锁|撬开|扯出|挣开|断链|拽出|撞开|破链|反钩"
FINISH = r"终击|终结|压垮|收势|落掌|决胜|收刀|收招"
STILL = r"(?:站桩|站定|原地不动|原地(?:连射|施法|循环|射击)|停步不动|驻足|停在原地|双脚不动)"
TURN = r"转身(?:背对|逃|向后跑|往后跑|就跑|奔逃)|背对(?:敌|追|对手|来人|对方)|掉头(?:跑|逃)|面朝(?:退路|后方)|转头逃跑"
FAKE_CUT = r"硬切|切到|反打镜头|跳切|切换机位|切成|切敌方|绕到(?:身前|正前|前方)|转到正面|改成侧拍|第一人称|跟着?(?:箭头|弹道|子弹)飞"
DENIED = r"(?:不许|不准|不得|不要|不能|从未|没有|未曾|并未|避免|严禁|禁止|绝不|不再|拒绝|不(?=跟刀|跟着箭|跟随弹道|切换|换肩|追弹|追刀|换机位|原地|切|站|转身|追|绕|掉头|停在|背对|跳切)|无(?=沟|断|黑|切|镜头|跳|硬切|台阶|深|裂|隔))[^，。；、,\n]*"


def shown(text):
    text = re.sub(r"无(?:沟壑|断崖|深沟|台阶|黑屏|隔断)(?:、(?:沟壑|断崖|深沟|台阶|黑屏|隔断))*", "", text)
    return re.sub(DENIED, "", text)


def intent(text, fixed, camera):
    clean = shown(text)
    return dict(act=camera and not fixed and bool(re.search(ACT, clean, re.I)),
                retreat=bool(re.search(KITE, clean)), chase=bool(re.search(CHASE, clean) or
                    re.search("不能一直站|不能只挨打|不许站着挨打", text)),
                flat=bool(re.search("同一平面|同一片平地|平地|平坦|无沟|不能有沟|没有沟|地面连续", text)),
                distance=bool(re.search(r"不能近身|不许近身|不得近身|不让.{0,6}近身|始终不能近身|戟长之外|不准近身", text)),
                pressure=bool(re.search(r"(?:不能|不许|不要|禁止)反击|一边倒|单方压制|只格挡", text)))


def exchange(body, rules):
    """Identify what changes hands: space, leverage, initiative, then support."""
    if re.search("打碎|击碎|砸裂|盾裂|击穿|破盾", body):
        return "破坏", "沿用上一击破损和原握点，用仍完好的部分作反差", "先有最后一次拦截，受力面失去支撑后碎片才离开，保留失守后的距离"
    if re.search(FINISH, body):
        return "收束", "交代双方最后一个支点，以地标显示位移终点", "让最后的抵抗短挫来势；支撑失效才接余波，按指定胜负收势"
    if re.search("显形|结印|抬笔|施法特写|蓄力", body):
        return "蓄发", "前景动作聚力时用远端目标或影子保持距离可读", "用尚未解除的威胁挤压蓄力时间；显形只交代来向，力度留到实触"
    if re.search("砸歪|撞歪|打歪|拨偏|击歪", body):
        return "偏转", "保留来向、接点与防具偏开后露出的空隙", "让阻力传到握手和肘，偏转的惯性成为下一次转向或改线的起点"
    if re.search("换重箭|换弹|装填|换箭|换弦|换手|搭箭", body):
        return "换招", "保持手部与逼近者同框，让移动的参照物交代上弦代价", "上一击逼出防守缺口，趁装填或换手抢回空间，下一击据此改线"
    if re.search("撞凹|破甲|破防|击退|震退", body):
        return "破防", "先让对手压近或顶住，失守后用同一地标量出反向滑移", "先限制防守的一侧，下一击利用刚露出的空隙，承力面先变、脚步后移"
    if re.search("扯出|反钩|撬开", body) and re.search("收腰|锁腰|锁踝", body):
        return "借力", "将锚点、来向与撑地位置同框，先锁住再改变力向", "腰被截住而肩仍前冲，借前冲撑地，带着链条张力接下一拍"
    if re.search(REVERSE, body) and re.search(CONTROL+"|脱困|断链|破锁", body):
        return "脱困", "保留原支点，断端与重新打开的路线同框", "以刚才承压的支点换力突围，施术者被迫换线，残损随身保留"
    if re.search(CONTROL, body):
        return "截停", "同框交代锚点、松段和被截住的路线", "先留一线可走的空隙，绷紧时腰脚先停，上身惯性变成下一步借力"
    if rules["retreat"] or re.search(CHASE, body):
        closing = "踏入对方刚让出的落脚点，缩距迫使对方移动中改线"
        if rules["pressure"]:
            closing = "守方只能抢救支点或偏转来势，不能凭空取得反击权"
        return "逼近", "用同一地标先后掠过双方，保留落脚与威胁间的空隙", closing
    if re.search(DODGE, body):
        answer = "偏转旧来势，趁握点未回正即抢到下一条线" if not rules["pressure"] else "格开后失去一侧余量，进攻方立即追击"
        return "应变", "交锋点与下一条可走路线同时可见", answer
    if re.search(FIRE, body):
        return "释放", "发射点、掠过物和受力面在同一轴线上", "释放后先读目标的应对，再由落点决定下一动作"
    return "起势", "确定支撑脚与原地标的位置关系，给下一拍留运动空间", "显露重心或视线变化，以对方能读到的信号发起"


def direct(brief, scene, fx, gallery, routes):
    text = brief["request"] + "\n" + brief.get("context", "")
    is_camera = brief["stage"] != "script"
    rules = scene["constraints"] = intent(text, scene["fixed"], is_camera)
    from game_camera import configure, apply, OTHER, REJECT
    if "game_camera" in routes:
        cfg = scene["game_camera"] = configure(brief)
        rules["act"] = True
        if cfg["stationary"]:
            rules["retreat"] = False
        elif cfg["profile"] == "retreat" and (brief.get("game_camera", {}).get("profile") == "retreat"
                                               or re.search("退射|退战|倒退连射|退打|边后?退边|倒退甩", text)):
            rules["retreat"] = True
    elif re.search(REJECT, brief["request"], re.I) or re.search(OTHER, positive(brief["request"])):
        rules["act"] = False
    shots = scene["shots"]
    raw = [s for _, s in split(text)] or [text]
    available = {x["id"]: x for x in gallery}
    arrange(fx, shots, gallery, scene["fixed"], player="game_camera" in scene)
    previous = ""
    for index, (shot, raw_body) in enumerate(zip(shots, raw)):
        body = positive(raw_body)
        if shot.get("neutral"):
            previous = body[-64:]
            continue
        phase, staging, reply = exchange(body, rules)
        mobile = rules["retreat"] and (not shot["span"] or bool(re.search(STEP, body)) or
                 (phase not in ("收束", "蓄发") and bool(re.search(FIRE+"|"+CHASE+"|"+CONTROL, body))))
        need_chase = rules["chase"] and bool(re.search(CHASE, body)) and not rules["pressure"]
        shot["blocking"] = dict(mobile=mobile, chase=need_chase, fire=mobile and bool(re.search(FIRE, body)),
                                escape=bool(re.search(REVERSE, body) and re.search(CONTROL+"|破锁|断链", body)))
        camera = shot["camera"]
        if rules["act"]:
            move = ("贴腰同速后撤，以脚下纹理和两侧地标反向移动证明倒退，保持脸朝目标"
                    if mobile else "跟随操控角色的重心与支撑脚，保持目标在肩外，接触前不追兵器")
            if phase == "蓄发":
                move += "；仅在已指定特写时沿同侧靠近再退回，地标不断"
            if phase == "收束":
                move += "；随支撑脚制动，留在肩后读清结果"
            camera.update(priority="ACT战斗跟随", frame="保留玩家肩背、脚步和对手，近景遮挡不可吞掉目标",
                          movement=move, timing="出招沿力向微推，实触只锁定相对构图，顺余势微回弹；连续位移不断")
            camera.pop("reference", None)
            camera.pop("tracking", None)
            shot["camera_ids"] = [key for key in ("film-act", "film-recoil") if key in available]
        if mobile:
            staging += "；后脚先撤，前脚跟上，凭近远物相对位移辨出两人距离"
        accents = [a for a in fx.get("accents", []) if a["shot"] == index]
        contact = next((a["cue"] for a in accents), None)
        if not contact and shot["contacts"]:
            contact = shot["contacts"][0]["cue"]
        feedback = ("从「"+contact+"」的受力面写到第一处形变，再写失位、环境余势与机位反应"
                    if contact else "未接触就用剩余距离与下一步回应，不补命中")
        refs = ["film-6066", "TD", *shot["camera_ids"]]
        if accents:
            refs += ["impact/frames-24", *(k for a in accents for k in a["references"])]
        shot["direction"] = dict(phase=phase, staging=staging, exchange=reply, feedback=feedback,
                                 inherit=previous, camera=camera if is_camera else {},
                                 impacts=accents, methods=list(dict.fromkeys(k for k in refs if k in available)))
        previous = body[-64:]
    if scene.get("game_camera"):
        apply(scene, brief, raw)
    return scene


def inspect_blocking(scene, chunks, body, camera):
    rules = scene.get("constraints")
    if not rules:
        return []
    errors = []
    if camera and scene.get("game_camera"):
        from game_camera import inspect
        errors.extend(inspect(scene, chunks, body))
    active = shown(body)
    if rules["flat"] and re.search("断崖|沟壑|峡谷隔|隔着深沟|隔岸|隔崖|两岸对峙|隔着裂谷|深渊横", active):
        errors.append("平地要求与隔断地形冲突")
    if rules["distance"] and re.search("贴身(?:近战|肉搏|交锋)|冲到身前|逼到身前|近身肉搏|追上贴身", active):
        errors.append("要求保持远距，正文却让追方近身")
    if rules["retreat"] and re.search(TURN, active):
        errors.append("面敌后撤与转身逃跑冲突")
    if rules["retreat"] and not re.search("正对|面朝|面对|面向|面敌|朝着|背朝镜头|背对镜头|盯着|锁敌", active):
        errors.append("缺少面敌方向")
    if camera and rules["act"] and (not re.search("肩后|肩背|过肩|右后|左后|身后|背影|第三人称", active)
                                    or not re.search("跟|随|贴腰|同退|同步|同速", active)):
        errors.append("第三人称缺少肩后位置或玩家跟随动作")
    for i, (spec, (_, text)) in enumerate(zip(scene["shots"], chunks or [(None, body)]), 1):
        flags = spec.get("blocking")
        if not flags:
            continue
        fragment = shown(text)
        tag = f"第{i}段"
        if flags["mobile"]:
            if re.search(STILL, fragment) or not re.search(STEP, re.sub(
                    r"(?:相机|镜头|摄影机|背景|旗杆|(?<!面对)(?<!面朝)(?<!正对)(?<!面向)(?<!朝着)(?<!盯着)(?:对手|追兵|敌人))[^，。；\n]{0,12}(?:后退|倒退|后撤)", "", fragment)):
                errors.append(tag+"缺少角色的实际退步，不能以站桩或退镜替代")
            if flags["fire"] and not re.search(FIRE, fragment):
                errors.append(tag+"后撤中缺少持续出手")
        if flags["chase"] and (not re.search(CHASE+"|变线|冲过|斜切|抢一|横切", fragment) or re.search("原地挨打|只格挡|站着挨打|只会挨打", fragment)):
            errors.append(tag+"追击方没有主动缩距")
        if flags["escape"] and not re.search(REVERSE+"|撬|崩断|拉脱|链尾断", fragment):
            errors.append(tag+"缺少破锁或脱困的动作")
        view = re.sub("变线切到(?:街心|中路|侧翼|外侧|左侧|右侧)", "", fragment)
        if camera and rules["act"] and not scene.get("game_camera") and scene["continuous"] and re.search(FAKE_CUT, view):
            errors.append(tag+"连续玩家视角被中途改机位或追弹打断")
    return errors
