"""Turn host interpretation, conversation decisions and local hints into a bounded plan."""
import re

from branch import resolve

from capabilities import search
from preferences import MODES, OPTIONS, read, validate
from workflow_rules import SINGLE, expand
from impact_design import OFF

WRITE = {"board", "script", "prompt"}
NO_FIGHT = r"(?:不(?:要|再|用|做|安排|需要|含)?|无|非|没有|取消|去掉|禁止)(?:有)?(?:打斗|打戏|战斗|对打|武戏|交手)|只(?:做|要)?(?:静态|展示造型|文戏)|纯文戏"
NO_FAST = r"慢速|慢节奏|慢打|慢慢拆招|一招一式(?:慢|拆开|分解)|不(?:用|要|需要|做|打)(?:再|那么|这么)?(?:快|高速|高频|密集)|一招定胜负"
FAST = r"(?:高速|激烈|高频|极速|紧凑|快节奏|密集|快速|极限).{0,6}(?:对打|打斗|交锋|对攻|打戏|互殴|过招|连招|抢攻)|(?:打斗|打戏|对打|节奏|攻防).{0,7}(?:高速|快点|快些|紧凑|高频|密集)|紧凑高速|高速激烈|不给.{0,4}喘息|没空复位|不要一招一等|一招接一招|别停手|打快点"
LOCK = r"只(?:换|改|修|加|补|调整|优化)|仅(?:换|改|修|加|补|调整)|照稿执行|原样复投|不改动作|动作不变|保留原动作|不动原|原位换角"
DIRECT = r"直接(?:做|写|执行|出稿|生成|开始|开工)|自行判断|不要问|别问|你决定|你来定|按之前的来|沿用定稿"
DEEP = r"深度[ ]*(?:grill|访谈|追问)|仔细盘问|先问清楚"
STRONG = r"明显.{0,3}冲击帧|冲击帧.{0,5}(?:明显|加强|强烈|清楚|夸张)|高反差冲击帧|冲击帧别再搞成黑屏"
SHOULDER = r"肩后|过肩|第三人称|张辽.{0,6}(?:镜头|视角|游戏感)|视角像游戏"
GOALS = {"fight", "fast", "strong", "game_camera", "showcase", "performance", "finisher",
         "art", "visual", "ad", "motion", "transition", "ability", "role", "vfx", "direction",
         "ae", "openmontage", "jimeng", "bingchuan", "pressure"}
TITLES = {
    "opponent": "对手怎样给主角制造压力？",
    "finish": "这段交手要怎样收尾？",
    "pace": "这场交手更想看哪种节奏？",
    "impact": "重击时，画面要怎样表现力量？",
    "view": "镜头怎样看这场交手？这项只决定摄影。",
    "focus": "这段最想让观众记住什么？",
    "design": "这次画面最需要解决什么？",
    "ad": "这条广告想先解决哪一件事？",
}
CUES = {"extreme": "极限快打", "comic": "漫画式高反差冲击帧，速度线色块，不黑屏",
        "wave": "冲击波沿场景传播", "long": "动态长镜头一镜到底",
        "charged": "蓄势大招命中，冲击波改变环境", "element": "借元素施法，终结技实击",
        "clash": "双方终结技对轰分胜负", "close": "贴身破防短促终结技", "open": "留悬念收势",
        "able": "对手变招，主角被迫调整", "overwhelmed": "单方压制",
        "impact": "要冲击帧", "fast": "高速高频对攻", "duel": "虚实拆招", "heavy": "重击硬碰",
        "strong": "冲击帧要明显，保留现场轮廓，不黑屏", "natural": "不要冲击帧",
        "shoulder": "第三人称肩后跟拍，仅限摄影", "film": "电影分镜",
        "pressure": "单方持续压制", "showcase": "人物展示PV", "performance": "人物表演",
        "finisher": "终结技", "fight": "对打", "game_camera": "第三人称肩后跟拍，仅限摄影"}


def ask(axis, preferred):
    pool = OPTIONS[axis]
    default = preferred.get(axis, next(iter(pool)))
    return {"id": axis, "title": TITLES[axis],
            "options": [{"id": k, "label": pool[k]} for k in [default, *[k for k in pool if k != default]]]}


def _fields(brief):
    hints = brief.get("intent", {})
    if not isinstance(hints, dict) or set(hints) - {"mode", "goals", "answers", "guides", "objective", "branch", "choice", "requirements"}:
        raise ValueError("intent 仅支持 mode/goals/answers/guides/objective/branch/choice/requirements")
    answers = validate(hints.get("answers", {}))
    goals, paths = hints.get("goals", []), hints.get("guides", [])
    if ("mode" in answers or not isinstance(goals, list) or not all(isinstance(x, str) and x in GOALS for x in goals) or
            not isinstance(paths, list) or not all(isinstance(k, str) for k in paths)
            or not isinstance(hints.get("objective", ""), str)):
        raise ValueError("请核对语义目标、能力资料与已确认选项")
    return hints, answers, set(goals), paths


def analyze(brief):
    request, stage = brief["request"], brief["stage"]
    context = brief.get("context", "")
    hints, answers, goals, chosen = _fields(brief)
    prefs = read()
    mode = hints.get("mode", prefs.get("mode", "smart"))
    if re.search(DEEP, request, re.I):
        mode = "deep"
    elif re.search(DIRECT, request) and not re.search("不要直接|别直接", request):
        mode = "direct"
    if mode not in MODES:
        raise ValueError("未知访谈模式")
    if (stage in WRITE and "branch" not in hints and not re.search(LOCK, request)
            and re.search(r"张辽(?:那种|那版|那套|那条)(?:的)?(?:感觉|味道|效果)(?:[，。！ ]|$)", request)
            and not re.search(SHOULDER, request)):
        hints = dict(hints, branch=dict(title="想从张辽那版借哪一点？", options=[
            dict(id="eye", label="只借肩后视角，角色按自己的身段打", goals=["fight", "game_camera", "showcase"]),
            dict(id="exchange", label="借贴身连抢与反击节奏，机位另定", goals=["fight", "fast"]),
            dict(id="hit", label="借重击变调和场景破坏收尾", goals=["fight", "strong", "finisher"])]))
    if (stage in WRITE and "branch" not in hints and not brief.get("context") and not goals
            and re.fullmatch(r"(?:做|接着做|继续做).{1,8}的部分吧?[。！ ]*|这版不够爽[。！ ]*", request.strip())):
        hints = dict(hints, branch=dict(title="这段想让人记住什么？", options=[
            dict(id="pv", label="人物展示，靠标志动作立住角色", goals=["showcase"]),
            dict(id="duel", label="人物战斗 PV，让强敌逼出绝招", goals=["fight", "showcase"]),
            dict(id="scene", label="人物关系，用表演推剧情", goals=["performance"])]))
    branch = resolve(hints, mode, GOALS)
    if branch["selected"]:
        goals.update(branch["selected"]["goals"])
        chosen = chosen + branch["selected"]["guides"]
    base = set(expand(brief)[0])
    features = set(brief.get("features", []))
    writing = stage in WRITE
    locked = bool(re.search(LOCK, request) or "impact_only" in base)
    static = stage == "design" or bool(re.search(NO_FIGHT, request))
    text = request + "\n" + context
    perceived = set(goals)
    if re.search(r"交手|打起来|打得|两人.{0,4}互殴|厮杀|杀成一团|刀来剑往|拼个高下|两人.{0,5}过两招|单挑|拆招", request):
        perceived.add("fight")
    if re.search(r"角色PV|人物\s*PV|战斗\s*PV|人物展示|角色魅力|展示用的", text, re.I):
        perceived.add("showcase")
    for key, pattern in {
        "ad": "拆.{0,6}(广告|买量)|这条素材.{0,6}(吸量|留人)|广告.{0,5}(卖点|开头)",
        "art": "画风|光影|材质|美术定调|(?:颜色|画面).{0,3}脏",
        "motion": "弹一下|按钮.{0,4}(反馈|按下)|花字|标题.{0,4}动",
        "visual": "帮我看看.{0,5}(画面|构图)|画面.{0,4}(问题|哪里)|视觉层次",
        "ae": r"\bAE\b|After Effects", "openmontage": "openmontage",
        "jimeng": "即梦|dreamina", "bingchuan": "冰川",
    }.items():
        if re.search(pattern, request, re.I):
            perceived.add(key)
    combat = bool(({"fight", "fast", "pressure"} & (base | perceived)) and not static)
    creative = combat and writing and not locked
    speed = re.search(FAST, request) or re.search(FAST, context)
    single = bool(re.search(SINGLE, text))
    restricted = bool(single or re.search(r"单方压制|单向压制|不能反击|只守不攻|一击结束", text))
    slow = bool(re.search(NO_FAST, request) or
                (not re.search(FAST, request) and re.search(NO_FAST, context)))
    no_fx = bool(re.search(OFF, request) or
                 ("冲击帧" not in request and re.search(OFF, context)))
    no_view = bool(re.search("固定机位|固定镜头|第一人称|不要第三人称|不跟拍|电影分镜|取消游戏视角|不要游戏视角|不用游戏视角", request))
    dialogue = writing and not locked and not single and not re.search(
        "按(?:已有|原|这版|给定)?(?:剧本|分镜|定稿|原稿)(?:写|转|生成|执行|制作|来)|沿用原稿", request)
    if static or locked or stage not in WRITE | {"review"}:
        perceived -= {"fight", "fast", "strong", "game_camera", "ability", "finisher", "pressure"}
    if not writing or locked:
        perceived -= {"showcase", "performance", "transition", "direction"}
    if not creative and stage != "review":
        perceived.discard("fast")
    if combat and (creative or stage == "review"):
        perceived.add("fight")
        if speed and not slow and not restricted:
            perceived.add("fast")
        if re.search(STRONG, request) or ("冲击帧" not in request and re.search(STRONG, context)):
            perceived.add("strong")
        if stage in {"board", "prompt", "review"} and re.search(SHOULDER, request) and not no_view:
            perceived.add("game_camera")
    if not writing:
        perceived.discard("strong")
    if no_fx:
        perceived.discard("strong")
    if no_view:
        perceived.discard("game_camera")
    if "pressure" in perceived or (creative and answers.get("opponent") == "overwhelmed"):
        perceived.add("pressure")
        restricted = True
    if slow or restricted:
        perceived.discard("fast")

    questions = [branch["question"]] if branch["question"] else []
    picks, origins = {}, {}
    def choose(axis, known=None, needed=True):
        value = known or answers.get(axis)
        if value:
            picks[axis] = value
            origins[axis] = "request/context" if known else "answer"
        elif needed:
            if mode == "direct":
                picks[axis] = prefs.get(axis, next(iter(OPTIONS[axis])))
                origins[axis] = "preference" if axis in prefs else "delegated"
            else:
                questions.append(ask(axis, prefs))

    if not branch["question"] and dialogue and creative:
        high = "fast" in perceived or "fast" in base
        defined = bool(re.search(r"退射|压制|强攻|只守|高速游击|一击|各自放大招|地空连击|对轰|(?:已选|沿用|按原).{0,8}(?:打法|节奏|定稿)|照着.{0,6}原片|战斗段采用", text))
        broad = bool(re.search(r"打斗|打戏|交锋|打架|对打|对决|打起来|武打|过招|战斗|单挑|厮杀|打得|交手|对攻|拆招|互砍|拼刀|打.{0,2}一场|打得不够|不够爽", text) or "fight" in goals)
        if not restricted:
            known = ("extreme" if "极限快打" in request and not slow else "duel" if slow or re.search("拆招博弈", request) else
                     "fast" if high else "heavy" if re.search("重击硬碰", text) else None)
            choose("pace", known, (broad and not defined) or mode == "deep")
        elif answers.get("opponent") == "overwhelmed" and "pace" in answers:
            choose("pace")
        known_fx = ("natural" if no_fx else "strong" if "strong" in perceived else None)
        specified = re.search(r"冲击帧|闪帧|命中帧|按原样|沿用原稿", text)
        choose("impact", known_fx, not specified and (broad or mode == "deep") and not restricted)
        if stage in {"prompt", "board"} and not no_view:
            view = "shoulder" if "game_camera" in perceived | base else None
            if not view and re.search("一镜到底|动态长镜头", text):
                view = "long"
            choose("view", view, mode == "deep" or bool(broad and "showcase" in perceived | base))
        if not restricted and (mode == "deep" or "opponent" in answers or re.search("不够爽|对手不强|没压迫感", request)):
            choose("opponent", "able" if re.search("对手.{0,4}变招|敌人.{0,5}(反击|压迫感)", text) else None,
                   not defined)
        elif answers.get("opponent") == "overwhelmed":
            choose("opponent")
        fin_set = "finisher" in base | perceived or re.search("收尾|结尾|终结|大招|结局|定稿|按原", text)
        if not fin_set and (mode == "deep" or (broad and "showcase" in perceived | base) or "finish" in answers):
            choose("finish")
    elif not branch["question"] and dialogue and not combat and not static:
        if "showcase" in base | perceived and not ({"performance", "showcase"} & goals) and "performance" not in base and not re.search(r"亮相|定稿|登场|展示为主|人物展示|角色展示", text):
            choose("focus")
    if not questions and not locked and stage in WRITE | {"design"} and not combat:
        if re.search("广告|买量", request) and not re.search("拆解|只做|仿节奏|只分析", request):
            choose("ad")
        if stage == "design" and re.search("不够|不对劲|不好看|优化一下|怎么改|提升一下", request):
            choose("design")
    if not locked and writing and not combat and not static and mode == "deep" and not questions:
        choose("focus", needed=not ({"performance", "showcase"} & (base | perceived)))
    for axis, v in answers.items():
        if axis not in picks or picks[axis] != v:
            raise ValueError("已答选项与当前任务冲突或已过期，请以最新要求为准：" + axis)

    # Only curated descriptors may reach the creative pipeline. Never execute search results.
    actions = set(perceived)
    for v in picks.values():
        if v in {"fast", "strong", "ad", "art", "visual", "motion", "performance", "showcase"}:
            actions.add(v)
        if v == "shoulder":
            actions.add("game_camera")
    if picks.get("finish") not in (None, "open"):
        actions.add("finisher")
    if picks.get("pace") == "extreme":
        actions.add("fast")
    if picks.get("impact") == "comic":
        actions.add("strong")
    if restricted:
        actions.discard("fast")
    if "strong" in actions:
        actions.add("vfx")
    elif creative and not no_fx and "冲击帧" not in request and re.search(
            r"(?:沿用|默认|保留|必须|要).{0,7}冲击帧|冲击帧.{0,7}(?:必|默认|保留)", context):
        actions.add("vfx")
        actions.add("impact")
    if ("game_camera" in actions and (stage not in {"board", "prompt", "review"} or
           not combat or re.search(r"固定机位|固定镜头|第一人称", context))):
        actions.remove("game_camera")
    if not combat and "fast" in actions:
        actions.remove("fast")
    if stage not in WRITE | {"review", "design"}:
        actions &= {"ae", "openmontage", "jimeng", "bingchuan"}
    features.update(actions - {"strong", "pressure", "impact"})
    if combat and writing and not locked and "fight" not in base:
        features.add("fight")
    effective = dict(brief, features=sorted(features))
    cues = [CUES[k] for k in sorted(set(picks.values()) | actions)
            if k in CUES and (k not in base or k == "strong") and CUES[k] not in request]
    if cues and writing and not locked:
        effective["request"] = request + "。" + "，".join(dict.fromkeys(cues))
    routes, guides, checks = expand(effective)
    if slow or restricted or static or locked:
        if "fast" in routes:
            routes.remove("fast")
            checks.pop("fast", None)
    objective = hints.get("objective", "")
    query = request + " " + objective + " " + " ".join(cues)
    found = search(query, limit=8)
    candidates = [dict(guide=item["guide"], skill=item["skill"], title=item["title"], matches=item["matches"])
                  for item in found if item["guide"] not in guides][:4]
    if branch["selected"]:
        checks["decision"] = "按选定方向复核实际成果：" + branch["selected"]["label"]
    if chosen:
        known = {row["guide"]: row for row in search()}
        for path in sorted(set(chosen)):
            if path not in known:
                raise ValueError("能力索引未收录 " + path)
            guides.append(path)
            owner = known[path]["skill"]
            entry = "subskills/" + owner + "/SKILL.md"
            if entry in known:
                guides.append(entry)
            checks["guide:" + path] = "指出本次采用或排除的具体方法及交付物证据：" + known[path]["title"]
    if "game_camera" in routes and ("shoulder" in picks.values() or re.search("只有视角|只要视角|仅限摄影|只有摄影", text)):
        if "showcase" in routes or re.search(r"只.{0,5}(?:视角|摄影)|仅限摄影|不跑圈", text):
            settings = dict(brief.get("game_camera", {}))
            if settings.get("profile", "auto") == "auto":
                settings["profile"] = "portrait"
                effective["game_camera"] = settings
    for axis in ("focus", "ad", "design"):
        if axis in picks:
            checks["priority"] = OPTIONS[axis][picks[axis]]
    if creative and not locked and restricted and "pressure" not in actions and re.search(
            r"单方压制|单向压制|不能反击|只守不攻", text):
        actions.add("pressure")
    if "strong" in actions and creative:
        checks["visible_impact"] = "用真实触点、画面明暗变调及回彩后的受力验证强冲击，普通光效不计"
    # Stage-limited evidence: no permission is inferred and no external operation occurs here.
    if ("fast" in routes and creative and not restricted and not slow):
        checks["tempo"] = "绑定实际攻防原句和交锋秒点，核对密度、最长间隔及连续快打"
    for axis in ("finish", "opponent"):
        if axis in picks:
            checks[axis] = OPTIONS[axis][picks[axis]]
    if picks.get("impact") in ("wave", "comic"):
        checks["impact_style"] = OPTIONS["impact"][picks["impact"]]
    if picks.get("view") == "long":
        checks["continuous_view"] = "同一时空内移动跟拍，动作接续可追踪"
    if "pace" in picks and picks["pace"] not in ("fast", "extreme"):
        checks["pacing_choice"] = OPTIONS["pace"][picks["pace"]]
    if picks.get("view") == "film":
        checks["view_choice"] = "分镜采用电影视角，按动作决定剪点"
    if picks.get("impact") == "natural":
        checks["natural"] = "只用受力形变和回弹，核对无闪帧"
    if "pressure" in actions:
        checks["pressure"] = "单方持续压制，不擅自加入逆转或平等对攻"
    requirements = hints.get("requirements", [])
    if not isinstance(requirements, list):
        raise ValueError("逐条登记具体验收要求")
    for i, need in enumerate(requirements):
        if not isinstance(need, str) or len(need.strip()) < 2:
            raise ValueError("验收要求不能为空")
        checks["need_" + str(i+1)] = need.strip()
    if stage != "task":
        guides.append("references/intake.md")
    if creative and picks.get("pace") == "extreme" and restricted:
        checks["pursuit"] = "高速单向追击，检查追击间隔，禁止强加反击"
    if dialogue and creative and not questions and ("answers" in hints or goals or branch["selected"]):
        checks["coverage"] = "对照用户原意、推荐项与已选能力，标明落实位置及有意舍弃的做法"
    hints_for_task = {k: OPTIONS[k][v] for k, v in prefs.items()
                      if k != "mode" and (k in {q["id"] for q in questions} or
                        (creative and k in {"audio", "opponent"} and not restricted))}
    return effective, sorted(routes), sorted(set(guides)), checks, {
        "recommendations": hints_for_task, "branch": branch["selected"], "mode": mode, "objective": objective or request, "goals": sorted(actions),
        "selected": picks, "sources": origins, "candidates": candidates,
        "questions": questions, "state": "ask" if questions else "ready",
        "requirements": requirements,
        "scope": stage, "locked": locked, "guides": sorted(set(chosen)),
    }
