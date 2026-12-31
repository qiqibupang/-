"""Choose shot evidence and camera behaviour before writing the delivery text."""
import re

from impact_design import BUTT, BRACE, CLASH, POWER, WAVE, contacts, _tool

from director_core import FIXED, positive, split, layout, neutral_camera
from workflow_rules import SIGNALS, NEGATED

DANGER = r"扫空|横扫|后仰|躲|擦过|险避|掠过|闪避"
STOP = r"滑退|止退|刹住|制动|收势|对望|对峙|相望|收招|站稳|收刀|落定"
HEIGHT = r"腾空|跃|升空|升起|飞起|凌空|拔高|登天|离地"
WINDUP = r"蓄|收枪|凝出|聚成|凝结|回收|弓弦拉满|收刀入鞘"
FOLLOW = r"追赶机位|机位被动|跟高速位移|追拍"
CAMERA = (FIXED + r"|[0-9]+\s*mm|近景|远景|中景|全景|特写|全身景|大景|近摄|远摄|全貌|俯视|仰视|侧拍|"
          r"低机位|高机位|侧面双人|追刺|跟拍|贴拍|摇镜|甩镜|追镜|推镜|拉远|移焦|转焦|推近|仰追|仰拍|俯拍|"
          r"跟升|后拉|急退|贴地追|定镜|锁镜|跟镜|推入|拉开看|短移|跟.{0,6}拔高|贴.{0,4}后撤|退稳|侧面平拍|平视|过肩|航拍|跟移|"
          r"(?:镜头|相机|机位|视点|摄影机).{0,14}(?:追|退|跟|仰|俯|拉|推|贴|移|停|收|留|稳|摇|压|绕|锁|转|升|降|后挫)")
# Trigger on the source action. Accept alternatives in the finished prose.
ACTIONS = (
    ("互砍", r"互砍|对砍|互斩|对斩|拼刀|拼剑", r"互砍|对砍|互斩|对斩|拼刀|拼剑|交锋|互攻|相击|交击|相撞|对劈|格挡|迎击|回斩|还击"),
    ("斩击", r"斩击|挥斩|劈斩|拔刀斩|拔剑斩|竖斩", r"斩|劈|砍|挥刀|挥剑|刀锋划|剑锋划"),
    ("突刺", r"突刺|直刺|前刺", r"刺|扎|送枪|枪.{0,6}递|挺枪"),
    ("斜封", r"斜封|斜挡", r"封|挡|拨|斜架|截|偏转"),
    ("横扫", r"(?<!击环)(?<!击波)横扫|横斩", r"扫|横斩|横抡|横切|横掠"),
    ("闪避", r"后仰|滑避|闪避", r"后仰|仰身|仰倒|滑避|躲|闪|避开|伏低"),
    ("断物", r"削断|斩断", r"断|折|裂开|截成"),
    ("尾击", BUTT, r"(?:尾|柄|棍端|末端|杆端).{0,20}(?:磕|撞|击|顶|砸|捣|杵|压进)"),
    ("下劈", r"下劈|劈下|劈落", r"劈|抡下|斩下|砸落|斩落"),
    ("架挡", r"架住|横架|硬架|横挡", r"架|挡|托住|上托|抵住"),
    ("跃起", HEIGHT, r"跳|跃|腾|拔高|升空|凌空|离地|飞起|上冲|升起|登天"),
    ("踏出", r"踏出|蹬出", r"踏|蹬|迈出|踩|跨出|拔脚"),
    ("蓄势", r"拧身|收枪|蓄力", r"收枪|蓄|拧|回抽|缩回|撤枪|弯弓|后拉|回拉|收至"),
    ("发射", r"射箭|射出|射一箭|放箭|松弦", r"射|放箭|弦|离弦|箭出|飞出"),
    ("落地", r"落回|落地|着地", r"落|着地|触地|踏回|踏上|踩回"),
    ("断裂", r"断开|崩塌|断裂|垮塌", r"断|折|豁开|崩|坠|裂|垮|破碎"),
    ("交点", CLASH, r"撞|碰|相击|相抵|对冲|对轰|交击|相接|对波|抵在|交汇|相交"),
    ("退势", r"滑退|后滑|倒滑", r"滑|退|向后犁|被震开|倒掠"),
    ("撑止", r"止退|撑桥|撑地|刹住", r"撑|刹|抵地|钉入|拄|止退|制动|稳住|扎进|抵桥"),
    ("对望", r"对望|相望|对视", r"对望|对视|相望|对峙|盯住|目光|相视|望向|凝视"),
)


def methods(items, pattern):
    return [r["id"] for r in items if re.search(pattern, r["title"])]


def choose_camera(body, fixed, tracking, recoil):
    """Return an observable priority, frame, path and cadence, not a camera keyword list."""
    if re.search(CLASH, body) and re.search(POWER + "|对轰|对波", body):
        kind, lens, motion, pace = ("交会", "侧面大全景，同框保留两端与受力地标",
            "在两条来路之间留空。交界先压窄，前缘抵达观察点才后挫" if recoil else
            "守住交点，沿扩散方向拉开露出场损", "短促相抵，保留细屑运动，回速给出后果")
    elif re.search(STOP, body) and not re.search(BUTT, body):
        kind, lens, motion, pace = ("收势", "平视双人中全景或能辨认支脚的全景",
            "顺退势跟到最后一个制动点停稳，用原地标量出失位", "主动作先停，衣摆、碎屑或环境稍后停")
    elif re.search(BUTT, body):
        kind, lens, motion, pace = ("短端撞击", "肋高近景保留握点、短端和承力面",
            "追短端到实触，沿受力方向短挫，再拉开让出回击空间" if recoil else
            "贴杆移到接触面，随后拉开接住承力者", "一次短压立即分离，下一次受阻更重")
    elif re.search(WINDUP, body) and not re.search(HEIGHT, body):
        kind, lens, motion, pace = ("蓄势", "过肩中近景，留出来势方向",
            "贴握点回收，再把焦点交给即将逼近的目标", "蓄势时外部压力仍在迫近，发力处提速")
    elif re.search(HEIGHT, body):
        kind, lens, motion, pace = ("高度", "低机位仰拍，地面参照和高处主体同框",
            "起跳先见支点，稍后跟升，让远端地标下沉", "离地快，抵达最高点后立即交代下一种压力")
    elif re.search(DANGER, body):
        kind, lens, motion, pace = ("险距", "受威胁者肩外近景，保留锋线与躲避间隙",
            "先跟锋端，允许短暂出框，落后半拍甩回，在擦身处追回焦点" if tracking else
            "贴着受威胁的一侧侧移，以前景遮挡显出擦身距离", "逼近急，错开时看清空隙，余势接下一招")
    elif re.search(BRACE + "|重击|砸|压|破防", body):
        kind, lens, motion, pace = ("重量", "低侧中景，看见握点和支脚",
            "循下压力短沉，在支撑失守时回稳", "接触瞬间压停，重心还在下沉")
    elif re.search(r"射|箭|子弹|弹道", body):
        kind, lens, motion, pace = ("弹道", "侧面保留发射点和弹道参照",
            "沿去向接到目标面，在受阻处停稳", "释放短，落点清楚才读余势")
    else:
        kind, lens, motion, pace = ("走向", "侧面中全景，保留动作前后的距离",
            "起动略让出画面，沿去向追上再稳住" if tracking else "随主动作横移，在支点变化处稳住",
            "从主动作起势进入，以第一个可见结果接续")
    if fixed:
        motion = "固定机位，用画内景深、遮挡与参照物交代变化"
        lens = "维持原景别和视点，焦点在" + kind
    return dict(priority=kind, frame=lens, movement=motion, timing=pace)


def build(brief, spec, selection, routes=()):
    text = brief["request"] + "\n" + brief.get("context", "")
    timed, locked, continuous = layout(brief)
    gallery = selection.get("items", [])
    fx = spec.get("impact", {})
    shots = []
    for span, raw in timed or [(None, text)]:
        body = positive(raw)
        # Explicit non-action beats in a mixed timeline keep their own camera and no contact.
        if (timed and re.search("文戏|对话|对白|交谈|答话|低声|登场|亮相|展示|转场|空镜|沉默", body)
                and not re.search(SIGNALS["fight"] + "|砸|重击|劈|刺|挥刀|挥剑|出手|冲撞|反手|击中|命中", re.sub(NEGATED, "", body))):
            camera = neutral_camera(body, routes, locked, continuous)
            shots.append(dict(span=span, camera=camera, camera_ids=[], actions=[], contacts=[], neutral=True))
            continue
        follow = [] if locked else methods(gallery, FOLLOW)
        recoil = [] if locked else methods(gallery, "机位被动|打击反馈")
        cam = choose_camera(body, locked, follow, recoil)
        if follow and cam["priority"] == "险距":
            cam["tracking"] = "快速接近时才让锋端暂时领先，接触时重新对焦。"
        if methods(gallery, "脉冲式") and cam["priority"] in ("险距", "短端撞击", "重量"):
            cam["timing"] = "先把连续抢拍放在一次呼气内，只在受力改变处拉开间隔。" + cam["timing"]
        if methods(gallery, "三阶升级") and cam["priority"] == "交会" and re.search("裂|断|塌|碎", body):
            cam["timing"] += "。让先前局部损伤成为最终失守的位置，已有胜负优先。"
        if continuous and not locked:
            cam["frame"] = "沿用同一视点路径，画内交代" + cam["priority"]
        if locked:
            cam.pop("tracking", None)
        if re.search(r"禁用慢动作|不要慢动作|常速|不慢放", text):
            cam["timing"] = "保持常速，用路径长短和受力差异组织快慢"
        targets = {
            "险距": FOLLOW, "走向": FOLLOW, "短端撞击": "机位被动|聚焦命中",
            "重量": "机位被动|聚焦命中", "高度": "展规模", "蓄势": "蓄力/结印",
            "交会": "聚焦命中|机位被动", "收势": "收束/灭世定场", "弹道": "跟远程弹道",
        }
        ids_for_camera = [] if locked else methods(gallery, targets[cam["priority"]])
        if ids_for_camera:
            samples = [r["excerpt"].splitlines() for r in gallery if r["id"] in ids_for_camera]
            cam["reference"] = [lines[1][:96] if len(lines) > 1 else lines[0][:96]
                                for lines in samples if lines]
            if cam["priority"] == "收势":
                cam["adapt"] = "只借尺度变化。先看清制动者，若要求保留人物，禁止一直退成远点。"
            if continuous:
                cam.pop("reference", None)
        hits = contacts(body, _tool(text)) if timed or not fx else [dict(x) for x in fx.get("beats", [])]
        for hit in hits:
            match = {"钝击": "棍端撞点", "架压": "枪杆压桥", "横切": "枪杆横扫",
                     "能量场": "冲击环|环形冲击" if re.search(WAVE, hit["cue"]) else "两个菱形对冲",
                     "切割穿刺": "枪尖压缩点"}.get(hit["family"])
            if match == "枪尖压缩点" and (hit["tool"] != "长兵" or not re.search("刺|扎入|枪尖", hit["cue"])):
                match = None
            if match in ("枪杆压桥", "枪杆横扫") and (hit["tool"] != "长兵" or hit["level"] == 1):
                match = None
            ids = methods(gallery, match) if match and fx else []
            hit["references"] = ids
            if ids:
                title = next(x["title"] for x in gallery if x["id"] == ids[0])
                hit["study"] = "借“" + title + "”的受力形状，保持本场对象和材质"
            if not fx:
                hit["geometry"] = "只看真实受力和位移，保持原有材质"
        actions = [k for k, pattern, _ in ACTIONS if re.search(pattern, body)] if timed else []
        if timed and not actions and re.search("出手|重击|挥刀|挥剑|出拳|挥拳|射箭|扣动|发射|踢|劈|斩|刺|锤击", body):
            actions.append("进攻")
        shots.append(dict(span=span, camera=cam, camera_ids=ids_for_camera,
                          actions=actions, contacts=hits))
    if fx:
        fx["beats"] = [x for s in shots for x in s["contacts"]]
    from combat_direction import direct
    scene = dict(shots=shots, fixed=locked, continuous=continuous)
    return direct(brief, scene, fx, gallery, routes)


def inspect_shots(scene, body, camera=True):
    """Check the actual shot, not an adjacent caption or the global prompt."""
    chunks = split(body)
    specs = scene["shots"]
    timed = specs[0]["span"] is not None
    if timed and [s["span"] for s in specs] != [span for span, _ in chunks]:
        return ["正文与既定剧本的时间段不一致"]
    from combat_direction import inspect_blocking
    problems = inspect_blocking(scene, chunks, body, camera)
    if not chunks:
        if not camera or not (scene["fixed"] or scene["continuous"]):
            return problems
        chunks = [(None, body)]
    errors, paths = problems, []
    action_terms = {key: check for key, _, check in ACTIONS}
    action_terms["进攻"] = r"手|刀|剑|拳|射|扣|踢|劈|斩|刺|锤|击|挥|发|砸"
    for i, (_, content) in enumerate(chunks):
        segment = re.sub(r"^[^\n】]{0,45}】", "", content, count=1)
        segment = positive(segment)
        tag = f"第{i+1}段"
        spec = specs[i] if timed else specs[0]
        if camera:
            row = re.search(r"(?m)^运镜\s*[｜|：:]\s*([^\n]*)", segment)
            words = row[1] if row else segment
            words = re.sub(r"(?:不|无)(?:切镜头?|硬切|推镜|拉镜|跟拍|震镜|环绕拍)", "", words)
            if re.search(r"(?m)^人物动作\s*[｜|：:]", segment) and not row and not scene["continuous"]:
                errors.append(tag + "缺运镜行")
            if scene["fixed"] and re.search(r"甩镜|镜头(?:快速|缓慢)?(?:推进|横移|拉远|后撤|环绕)|环绕拍|机位后挫|推镜|拉镜|跟拍|震镜", words):
                errors.append(tag + "违反固定机位")
            # "变线切回街心" describes a fighter's path, not an edit.
            edit_words = re.sub(r"(?:变线|侧身|斜向|抢步|交叉步|横移|变向|加速|冲刺|扭身)切(?:回|至|到)(?!画面|镜头|特写|近景|全景|侧拍)", "", words)
            player_segments = scene.get("game_camera", {}).get("segments", [])
            if player_segments and not timed and i <= 1:
                edit_words = re.sub(r"(?:唯一一次|首次|登场后|定势后)切镜(?=.{0,22}(?:第三人称|玩家|肩后))", "进入", edit_words, count=1)
            if player_segments and i == player_segments[0] and i > 0:
                edit_words = re.sub(r"^(.*?)(?:切至|切镜到)(?=.{0,14}(?:第三人称|玩家|肩后|右后|左后))", r"\1进入", edit_words, count=1)
            if scene["continuous"] and re.search(r"硬切|切至|切回|换机位|切镜", edit_words):
                errors.append(tag + "连续视点被切断")
            player = spec.get("direction", {}).get("game") and scene.get("game_camera", {}).get("continuous")
            if not scene["continuous"] and not player and not re.search(CAMERA, words):
                errors.append(tag + "缺可辨认的机位或运动")
            if row:
                paths.append(words.strip())
            else:
                # Repeating a stock camera sentence with different action tails is still flat.
                leading = re.split(r"[。；\n]", words, 1)[0]
                if re.search(CAMERA, leading):
                    paths.append(leading.strip())
        if timed:
            for name in spec["actions"]:
                if not re.search(action_terms[name], segment):
                    errors.append(tag + "漏掉剧本动作或需核对等义写法 " + name)
    if not (scene["continuous"] or scene.get("game_camera", {}).get("continuous")) and len(paths) >= 3 and max(paths.count(x) for x in set(paths)) >= 3:
        errors.append("三段以上重复同一运镜，检查是否需要连续或固定机位")
    return errors
