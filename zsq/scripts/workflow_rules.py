"""Stage-specific ZSQ checks. Only active dependencies are expanded."""
import re

from impact_design import FRAME, OFF

AI = "subskills/zsq-ai-production/"
FIGHT = "subskills/zsq-fight/"
AR = AI + "references/"
FR = FIGHT + "references/"
STAGES = {"task", "script", "board", "prompt", "design", "review", "generate", "technical"}
# A rule lists dependencies, local references, and observable obligations.
RULES = {
    "base": ([], ["SKILL.md"], {
        "scope": "核对原始目标、保留项、禁止项与本轮边界",
        "audit": "从原始需求反查遗漏，说明复核依据及仍待实测的边界",
    }),
    "script": (["media"], [], {"story": "动作目标、戏剧冲突、转折和最后的可见局面"}),
    "task": ([], [], {"verify": "交付物与实际验证结果"}),
    "media": ([], [AI + "SKILL.md"], {"inputs": "沿用的版本、素材职责和本阶段交付目标"}),
    "plan": (["media"], [AR + "models.md", AR + "continuity.md"], {
        "model": "生成用方案核对模型能力、规格及尚未证实的限制",
        "join": "生成方式与理由，切点、机位、动作起止及接镜状态",
    }),
    "board": (["plan", "visual"], [AR + "shot-workflow.md", "references/prompt-templates.md"], {
        "shots": "逐镜核对职责与起幅、景别焦点和主运镜、动作节拍、适用特效、反馈与承接、静音或声音安排",
    }),
    "prompt": (["plan"], ["references/prompt-templates.md"], {
        "prompt": "按任务选择统一架构或专用格式，最终可复制正文与输入引用、镜内时序和动作边界一致",
    }),
    "design": (["media", "art"], [], {}),
    "review": (["media", "visual"], [], {"review": "实看素材，按适用项附位置、偏差和影响"}),
    "generate": (["media"], ["references/ai-media.md"], {
        "permission": "执行前已有授权、模型、参考范围、声音、数量与费用覆盖",
        "delivery": "任务状态与实际交付，视频先交完整原片",
    }),
    "technical": (["media"], [AR + "delivery.md"], {"verify": "目标文件、技术规格与实测结果"}),
    "visual": ([], ["subskills/zsq-design-review/SKILL.md", AR + "review-checklist.md"], {
        "visual": "当前阶段的焦点、可读性和遮挡检查，区分计划与实测",
    }),
    "art": ([], ["subskills/zsq-art-direction/SKILL.md"], {"art": "造型、场景、光色与材质依据"}),
    "motion": ([], ["subskills/zsq-motion-design/SKILL.md"], {
        "motion": "预备、触发、结果、切出及主次运动的先后快慢",
    }),
    "role": ([], ["subskills/zsq-ai-video/SKILL.md"], {
        "role": "人物身份、持物侧、素材绑定及禁止漂移项",
    }),
    "vertical": ([], [AR + "playable-ad.md"], {"opening": "首帧触发、前三秒变化与安全区"}),
    "ad": ([], ["subskills/zsq-ad-analysis/SKILL.md"], {"ad": "实看参考、时间点、可迁移节奏和原创边界"}),
    "vfx": ([], ["references/prompt-templates.md", "references/vfx-prompts.md"], {
        "fx": "按允许范围核对特效量级、载体与轨迹归属、释放与消散，按景别检查五维描述、主导粒子和跨镜残留，大型效果另查空间分层，禁用时核实未添加",
    }),
    "fight": (["media"], [FIGHT + "SKILL.md", FR + "choreography-engine.md",
                           FR + "camera-animation.md", FR + "fights.md"], {
        "style": "已选打法、角色目标与双方行动差异",
        "cause": "发起、接触或落空、对方反应、位移和下一拍",
    }),
    "direction": (["media"], ["subskills/zsq-director/SKILL.md"], {
        "staging": "核对观众先看什么、何时发现变化、主体与地标的关系、收尾如何承接",
    }),
    "showcase": (["direction", "role", "motion"], [], {
        "identity": "从角色原设选辨识点，用标志动作揭示性格，末姿留出辨认时间",
    }),
    "transition": (["direction", "motion"], [], {
        "bridge": "核对前场出点、承接线索和后场落点，交代时间与空间变化",
    }),
    "performance": (["direction"], [AR + "scene-performance.md"], {
        "acting": "用动作或视线外显关系变化，检查观众何时看懂、剪点如何交还视线",
    }),
    "impact_only": (["vfx"], [FR + "impact-design.md"], {
        "locked_action": "只处理既有接触点，核对原动作、机位、时序和出画状态未变",
    }),
    "creative": (["direction", "fight"], [FR + "creative-direction.md", FR + "director-methods.md", FR + "combat-direction.md",
                             AR + "scene-performance.md", FR + "impact-design.md"], {
        "composition": "从双方目标和不同获胜路径选取动作与镜头句法，说明取舍及本场改造",
        "rhythm": "给出快慢、主视觉与收束，检查命中时机、遮挡和余势，按需留峰值",
    }),
    "variation": (["creative"], [], {"contrast": "脱掉镜头与光效，比较相邻和回归招式的受力、应对与局面变化"}),
    "game_camera": (["fight"], [FR + "game-camera.md"], {
        "player_view": "逐段检查操控者、同肩视点、地标视差和材质光照，排除追弹和旁观剪法",
        "game_payoff": "检查同一地标如何改变选择和证明结果；有冲击或终结时对照接触前后与余势",
    }),
    "combat_review": (["fight", "visual"], [AR + "review-checklist.md"], {
        "exchange": "连续攻防与可感知信号",
        "tension": "张力与对手可选空间变化",
        "force": "受力传递和身体位移",
        "continuity": "角色、武器及场地损伤连续",
        "impact": "轻重差、特效归属及命中可读性",
        "camera": "起追、追稳、切法与前后承接",
        "axis": "空间轴、方向与地标",
        "ending": "收尾状态与下一镜接口",
    }),
    "multi": (["fight"], [FR + "continuity-ledger.md"], {
        "ledger": "换镜前后角色、站位、能量、场损与余波记录",
    }),
    "ability": (["fight"], [FR + "weapons-abilities.md"], {"ability": "武器或能力的轨迹、接触与限制"}),
    "fast": (["combat_review"], [FR + "fight-rhythm.md"], {"fast": "连续威胁、密度、最长等待与轻重差"}),
    "command": (["motion"], [], {"signal": "发令手势、攻击源响应与第一次命中的先后"}),
    "finisher": (["combat_review", "vfx", "ability"], [], {"end_hit": "终击与末帧的可见后果、留白及余波"}),
    "kling45": (["fight"], [FR + "kling-4.5.md"], {"kling": "核实可灵入口、输入方式与分段"}),
    "bingchuan": ([], ["subskills/zsq-bingchuan/SKILL.md"], {"service": "冰川适用参数或未验证边界，实际执行时检查回执"}),
    "jimeng": ([], ["subskills/zsq-jimeng/SKILL.md"], {"canvas": "即梦项目与当前阶段记录"}),
    "ae": ([], ["subskills/zsq-ae/SKILL.md"], {"ae": "工程、图层、渲染或交接检查"}),
    "openmontage": ([], ["subskills/zsq-openmontage/SKILL.md"], {"edit": "时间线与剪辑交接核对"}),
}
SINGLE = r"只(?:有|做|写|拍|出|射|打)?一(?:击|招|刀|枪|箭|拳)|单次(?:命中|攻击)|单击(?:特写|被挡)|一击即止|仅一招|一招定胜负|射一箭|单箭|不能再添招"
PROJECTILE = r"射箭|拉弓|弓箭|弓手|射一箭|穿盾|弩|箭雨|远射"

# Share the same vocabulary for routing and negation, including short colloquial requests.
CLASH = r"互砍|对砍|互斩|对斩|拼刀|拼剑|拼枪|兵刃相接|短兵相接|互殴|互搏|互击|互捶|互攻|缠斗|近身肉搏"
STRIKE = r"斩击|挥斩|劈斩|横斩|竖斩|拔刀斩|拔剑斩|挥刀劈|挥剑砍|一剑斩|一刀劈|腾空踢|回旋踢|出拳|挥拳|踢击"
FAST_CLASH = r"(?:高速|快速|极速|高频|连续|密集)(?:贴身|近身|连续|高频|快速|地)*(?:" + CLASH + r"|" + STRIKE + r")"
COMBAT_CUE = r"(?:" + CLASH + "|" + STRIKE + r")"
NEGATED = (r"(?:不要|不用|没有|无需|不做|不含|不再|不安排|不需要|去掉|取消|不加|禁止|禁用|避免|别|不|无|非)"
           r"(?:出现|安排|添加|加入|再|任何|两人|双方|角色|人物|进行|发生|的|使用|用)*"
           r"(?:" + FAST_CLASH + "|" + COMBAT_CUE +
           r"|打斗|打戏|战斗|武打|武戏|文转武|武转文|交手|交锋|对决|对打|大招|攻防|连击|冲击帧|闪帧|特效|快打|高速对攻|对攻|格挡|突刺|连斩)")

# These signals supplement the agent's semantic selection, never grant permission.
SIGNALS = {
    "command": r"挥手(?:后|才|即|之后).{0,9}(?:打击|攻击|射击|落雷|齐射|轰击)|挥令|挥手下令|手一挥|下令|发令",
    "fight": COMBAT_CUE + r"|退射|边(?:后)?退边打|倒退连射|ACT战斗跟随|破锁追击|落掌压垮|金链锁腰|(?:冰龙|雷刃|光束|剑气|法术|巨刃|火龙).{0,16}(?:正撞|相撞|对撞)|射箭|拉弓|弓手.{0,6}射|射一箭|箭雨|穿盾|远射|万剑|剑阵|法相降临|对轰|施法对撞|拳脚|挥拳|近身搏斗|破防|武戏|文转武|武转文|双将试武|徒手对练|对练|地空连击|回马枪|挑枪|贴地冲杀|砍杀|冲杀|暴气震|震死|连招|连击|对刺|枪战对决|过招|交战|打斗|打戏|战斗|武打|攻防|交锋|对攻|对决|打一场(?=$|[\s，。！？、,.!?])|打起来|打成一团|对打|交手|贴身连打|兵器戏|格挡|突刺|连斩|盾阵|反击|击飞|劈砍|群战|对敌|破阵|轰击|对地.{0,4}打击|齐射|劈杀|清场|大招",
    "ability": PROJECTILE + r"|互砍|对砍|互斩|对斩|斩击|横斩|拼刀|拔刀斩|拔剑斩|剑客|剑阵|万剑|法相|挑枪|回马枪|蛇矛|枪尖|暴气|冰封|长枪|持枪|双刀|兵器|武器|挥剑|施法|刀波|刀光|刀枪|剑气|法术|落雷|雷暴|雷击",
    "multi": r"两名|二人|对轰|双将|双方|所有人|全军|多人|双人|两人|他俩|这俩|群战|敌军|敌人|敌阵|士兵|盾兵|围攻|反打|多机位|多镜|首尾帧",
    "motion": r"出场|登场|亮相|跃起|一跃|悬浮|悬停|下令|发令|挥手|手一挥|动效|转场",
    "vfx": r"冲击帧|闪帧|剑阵|法相|暴气|爆气|特效|风暴|能量|爆发|冰封|落雷|雷暴|雷击|雷霆|爆炸|刀波|刀光|剑气|光效|粒子|冲击波|两道光|拖着光|炸开|气浪|烟尘|法术|vfx",
    "finisher": r"震死所有人|冰封战场|全场冻裂|最后.{0,8}(?:暴气|爆气|摧毁)|重坠一击|大招|终击|末击|终结技|清场|地图炮",
    "fast": FAST_CLASH + r"|高速激烈对打|高速激烈的打斗|打斗要紧凑高速|紧凑快速交锋|极速破阵|高速连击|快打|高频对攻|高速对攻|高速贴身连打|连续抢攻",
    "vertical": r"竖屏|竖版|9\s*[:：∶]\s*16",
    "art": r"场景设计|换场景|光影|美术|画风|色调|暗黑",
    "role": r"原设|设定图|角色一致|人物展示|换角|换皮",
    "ad": r"拆解广告|参考广告|买量改编|仿节奏",
}


def expand(brief):
    stage = brief["stage"]
    features = brief.get("features", [])
    allowed = RULES.keys() - (STAGES - {"prompt", "board"})
    if stage not in STAGES or not isinstance(features, list) or not set(features) <= allowed:
        raise ValueError("stage/features 不在支持范围内")
    todo = {"base", stage, *features}
    text = brief["request"] + "\n" + brief.get("context", "")
    explicit_game = "game_camera" in brief or "game_camera" in features
    if explicit_game and stage not in {"prompt", "board", "review"}:
        raise ValueError("game_camera 仅用于提示词、分镜或审片")
    if stage in {"board", "prompt", "review", "design", "generate"}:
        if re.search(r"冰川|bingchuan", text, re.I):
            todo.add("bingchuan")
        if re.search(r"即梦|dreamina", text, re.I):
            todo.add("jimeng")
    request = brief["request"]
    writing = stage in {"script", "board", "prompt"}
    directed = {"direction", "transition", "showcase", "creative", "variation", "performance", "impact_only"}
    if not writing and directed.intersection(features):
        raise ValueError("创作项仅用于剧本、分镜和提示词")
    fixed = re.search(r"(?:只|仅)(?:改|换|调|调整|修|替换|修改|优化)(?:一下|了)?(?:角色|人|角|衣|光|背景|场景|特效|镜头|机位|发型|颜色|运镜|音效|字幕|配乐|原设|脸|主角)|原位换角|动作(?:完全)?不变|保留原动作|不(?:动|改)(?:原有|原)?(?:动作|编排)|照稿执行|只改这个|就改这个", request)
    add_hit = re.search(r"(?:只|仅|给这段|原文|原稿)[^。；\n]{0,22}(?:加|补|改|优化|强化|调整|设计)(?:一下|上)?(?:水墨|局部|单色|黑白)?(?:冲击帧|闪帧|命中帧)", request)
    if not add_hit:
        add_hit = re.search(r"(?:只|仅)(?:加强|强化|优化|调整)(?:一下)?[^，。；、\n]{1,18}的(?:冲击帧|闪帧|命中帧)", request)
    hit = re.search(FRAME, request, re.I)
    no_hit = re.search(OFF, request, re.I)
    local_hit = add_hit or (fixed and re.search(r"(?:加|补|调|改|优化|强化|设计).{0,5}(?:冲击帧|命中帧|闪帧|黑白闪)",request))
    effect_edit = "impact_only" in features or (hit and local_hit and not no_hit)
    if writing and effect_edit:
        todo.add("impact_only")
    if no_hit and hit and not re.search("新编|重写|重新设计|写一|编一|给我一", request) and re.search("去掉|取消|删", request):
        fixed = True
    if (fixed or effect_edit) and directed.intersection(features) - {"impact_only"}:
        raise ValueError("保留原编排时不能同时要求重编，请核对 features")
    if no_hit and "impact_only" in features:
        raise ValueError("未允许冲击帧，请核对 features")
    if stage in {"script", "board", "prompt", "review", "design"}:
        routed = re.sub(NEGATED, "", text)
        current_only = False
        # A fresh, explicitly non-combat scene supersedes an old combat brief.
        if writing and re.search(r"(?:非|无|不|不做|不要|没有|不含|取消|去掉|禁止|不安排|不需要|不再|不用)(?:打斗|战斗|武戏|打戏|对打|交手)|纯文戏|只做文戏|只(?:做|要)?(?:静态|展示造型)", request):
            current = re.sub(NEGATED, "", request)
            if not re.search(SIGNALS["fight"], current):
                routed = current
                # Keep context for identity and format, without reviving past action cues.
                current_only = True

        hits = {name for name, pattern in SIGNALS.items() if re.search(pattern, routed, re.I)}
        from film_rules import scope
        casting = scope(text) if not (fixed or effect_edit or current_only or stage == "design") else ""
        if casting and not re.search("静态|海报|四视图|设定图|只换人|仅换人",request):
            hits.update({"fight","ability","finisher"})
            if casting != "single":
                hits.add("multi")
        if current_only:
            hits.update(name for name in ("role", "vertical", "art") if re.search(SIGNALS[name], text, re.I))
        if stage in {"prompt", "board", "review"}:
            from game_camera import wants, configure, OTHER, REJECT
            from director_core import FIXED, positive
            blocked = (fixed or effect_edit or current_only or
                       re.search(FIXED, positive(text)) or re.search(OTHER, positive(request)) or
                       re.search(REJECT, request, re.I))
            if explicit_game and blocked:
                raise ValueError("game_camera 与本次固定视点、局部修改或排除条件冲突")
            battle = ("fight" in hits | todo or re.search(
                r"近战|退战|远程退射|重装强攻|高速游击|首领战|张辽式|张辽(?:那种|这套).{0,5}游戏镜头|"
                r"刀枪硬碰|肩撞破甲|挑飞长枪|甩墨|敌人|对战|首领攻|压制对手", routed))
            if not blocked and (explicit_game or (battle and wants(brief))):
                configure(brief)
                hits.update({"game_camera", "fight"})
        if stage == "design" or not (hits | todo).intersection({"fight", "fast", "finisher"}):
            hits -= {"ability", "multi", "fast", "fight", "finisher", "command"}
        action = (hits | todo) & {"fight", "fast", "finisher", "creative", "variation", "ability", "multi", "combat_review"}
        if writing and not fixed and not effect_edit and not no_hit and hit and not action and "performance" not in todo:
            todo.add("impact_only")
            effect_edit = True
        if writing and not fixed and not effect_edit:
            # Select the narrative purpose independently of the action vocabulary.
            scene = re.sub(r"(?:不做|不要|无需|不加|无|非)(?:剧情转场|转场|文戏|对白|对话|人物展示|角色展示)", "", routed)
            showcase = re.search(r"(?:人物|英雄|角色|主角|武将|剑客|人物卡|皮肤)\s*(?:展示|介绍|登场|出场|亮相|宣传|PV|短片)|(?:角色|人物).{0,8}PV|(?:登场|出场|亮相)(?:秀|PV)|展示(?:这个|一下)?(?:人物|角色)", scene, re.I)
            acting = re.search(r"文戏|对白|对话|交谈|对手戏|微表情|眼神|人物调度|表演|潜台词|情绪戏|掩饰|假装|隐瞒|试探|文转武|武转文", scene)
            transition = re.search(r"转场|换场衔接|场景过渡|匹配剪辑|接到下(?:一|一个|个)场", scene)
            camera = re.search(r"运镜|机位|长镜头|一镜到底|空镜|镜头调度|场面调度|跟拍|推镜|拉镜|环绕拍|镜头衔接|摄影机|镜头设计|镜头不动|固定镜头|剧情|叙事|宣传片|PV|分镜", scene, re.I)
            graphic = re.search(r"按钮|界面|花字|UI|静帧|静态图|海报|四视图|设定图", request, re.I)
            if not graphic or stage == "board" or re.search(r"视频|分镜|运镜|剧情", request):
                if showcase:
                    todo.add("showcase")
                if transition:
                    todo.add("transition")
                story = stage == "script" or re.search("剧情|叙事", scene)
                if acting or (story and not (action or showcase or transition or re.search("空镜|无人场景", scene))):
                    todo.add("performance")
                if stage == "board" or camera or stage == "script":
                    todo.add("direction")
        todo |= hits
        requested = re.sub(r"(?:不(?:要|用|需要|写|做|出)|无需|别|跳过)(?:再)?(?:分镜|提示词)", "", brief["request"])
        if stage == "prompt" and "分镜" in requested and not re.search(r"只.{0,2}提示词", requested):
            todo.add("board")
        paired = re.search(r"分镜(?:表)?\s*[和及与、+＋]\s*(?:可复制的?)?(?:正文|提示词)", requested)
        if stage == "board" and (paired or ("提示词" in requested and not re.search(r"只.{0,2}分镜", requested))):
            todo.add("prompt")
    seen, guides, checks = set(), {"SKILL.md", "references/workflow.md"}, {}
    while todo:
        key = todo.pop()
        if key in seen:
            continue
        seen.add(key)
        deps, paths, items = RULES[key]
        todo.update(deps)
        guides.update(paths)
        checks.update(items)
        if key == "fight" and stage in {"script", "board", "prompt", "review"}:
            if stage != "script":
                todo.add("combat_review")
            if stage in {"script", "board", "prompt"}:
                if stage != "script":
                    guides.add(FR + "prompt-formats.md")
                if not fixed and not effect_edit:
                    todo.add("creative")
                    single = re.search(SINGLE, text)
                    if not single and (re.search(CLASH + r"|打斗|过招|对打|攻防|交锋|多招|连[击招斩打]|来回|连环|轮番|反击|变招|破阵|不要重复|别重复|单调|不同招|动作.{0,4}(?:一样|重复)",text) or "fast" in todo | seen):
                        todo.add("variation")
                if "board" in seen | todo or re.search(r"[2-9二三四五六七八九十两]镜|参考视频|运镜参考", text):
                    todo.add("multi")
                if stage != "script" and re.search(r"(可灵|kling)\s*4\.5", text, re.I):
                    todo.add("kling45")
    if "creative" in seen:
        guides.add(FR + "scene-studio.md")
    if "impact_only" in seen:
        guides.add(FR + "creative-direction.md")
    return sorted(seen), sorted(guides), dict(sorted(checks.items()))
