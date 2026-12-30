"""Stage-specific ZSQ checks. Only active dependencies are expanded."""
import re

AI = "subskills/zsq-ai-production/"
FIGHT = "subskills/zsq-fight/"
AR = AI + "references/"
FR = FIGHT + "references/"
STAGES = {"task", "board", "prompt", "design", "review", "generate", "technical"}
# A rule lists dependencies, local references, and observable obligations.
RULES = {
    "base": ([], ["SKILL.md"], {
        "scope": "核对原始目标、保留项、禁止项与本轮边界",
        "audit": "从原始需求反查遗漏，说明复核依据及仍待实测的边界",
    }),
    "task": ([], [], {"verify": "交付物与实际验证结果"}),
    "media": ([], [AI + "SKILL.md"], {"inputs": "沿用的版本、素材职责和本阶段交付目标"}),
    "plan": (["media"], [AR + "models.md", AR + "continuity.md"], {
        "model": "生成用方案核对模型能力、规格及尚未证实的限制",
        "join": "生成方式与理由，切点、机位、动作起止及接镜状态",
    }),
    "board": (["plan", "visual"], [AR + "shot-workflow.md"], {
        "shots": "逐镜职责、景别、焦点、主运镜及静音或声音安排",
    }),
    "prompt": (["plan"], ["references/prompt-templates.md"], {
        "prompt": "最终可复制正文与输入引用、动作边界一致",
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
        "fx": "特效量级、载体、主导粒子、释放与消散",
    }),
    "fight": (["media"], [FIGHT + "SKILL.md", FR + "choreography-engine.md",
                           FR + "camera-animation.md", FR + "fights.md"], {
        "style": "已选打法、角色目标与双方行动差异",
        "cause": "发起、接触或落空、对方反应、位移和下一拍",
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
# These signals supplement the agent's semantic selection, never grant permission.
SIGNALS = {
    "command": r"挥令|挥手下令|手一挥|下令|发令",
    "fight": r"打斗|打戏|战斗|武打|攻防|交锋|对攻|对决|格挡|突刺|连斩|盾阵|反击|击飞|劈砍|群战|对敌|破阵|轰击|对地.{0,4}打击|齐射|劈杀|清场|大招",
    "ability": r"长枪|持枪|双刀|兵器|武器|挥剑|施法|刀波|法术|落雷|雷暴|雷击",
    "multi": r"多人|群战|敌军|敌人|敌阵|士兵|盾兵|围攻|多机位|多镜|首尾帧",
    "motion": r"出场|登场|亮相|跃起|一跃|悬浮|悬停|下令|发令|挥手|手一挥|动效|转场",
    "vfx": r"特效|风暴|能量|爆发|冰封|落雷|雷暴|雷击|雷霆|爆炸|刀波|法术|vfx",
    "finisher": r"大招|终击|终结技|清场|地图炮",
    "fast": r"快打|高频对攻|高速对攻|连续抢攻",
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
    if stage in {"board", "prompt", "review", "design", "generate"}:
        if re.search(r"冰川|bingchuan", text, re.I):
            todo.add("bingchuan")
        if re.search(r"即梦|dreamina", text, re.I):
            todo.add("jimeng")
    if stage in {"board", "prompt", "review", "design"}:
        hits = {name for name, pattern in SIGNALS.items() if re.search(pattern, text, re.I)}
        if stage == "design" or not (hits | todo).intersection({"fight", "fast", "finisher"}):
            hits -= {"ability", "multi", "fast", "fight", "finisher", "command"}
        todo |= hits
        requested = re.sub(r"(?:不(?:要|用|需要|写|做|出)|无需|别|跳过)(?:再)?(?:分镜|提示词)", "", brief["request"])
        if stage == "prompt" and "分镜" in requested and not re.search(r"只.{0,2}提示词", requested):
            todo.add("board")
        if stage == "board" and "提示词" in requested and not re.search(r"只.{0,2}分镜", requested):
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
        if key == "fight" and stage in {"board", "prompt", "review"}:
            todo.add("combat_review")
            if stage in {"board", "prompt"}:
                guides.add(FR + "prompt-formats.md")
                if "board" in seen | todo or re.search(r"[2-9二三四五六七八九十两]镜|参考视频|运镜参考", text):
                    todo.add("multi")
                if re.search(r"(可灵|kling)\s*4\.5", text, re.I):
                    todo.add("kling45")
    return sorted(seen), sorted(guides), dict(sorted(checks.items()))
