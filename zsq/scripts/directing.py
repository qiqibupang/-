"""Turn a brief into scene decisions before consulting optional private examples."""
import re

from director_core import narrative, staging, neutral_plan, FIXED, continuous_view, positive
from workflow_rules import SINGLE, PROJECTILE

from impact_design import design


def shape(text, routes):
    """Select observable turns, not a fixed number of shots or an imposed outcome."""
    def has(pattern):
        return re.search(pattern, text)

    if "impact_only" in routes:
        return "impact_only", [], "沿用原动作和切点，仅在原接点设计视觉强调，回彩接回原来的运动方向。"
    if "creative" not in routes:
        return narrative(text, routes)
    from film_rules import scope
    casting = scope(text)
    if casting in ("dual", "joint"):
        if has("同时(?:放|出|施|起)|同步(?:放|出|施|起)|同拍"):
            start = [("pair", "先以退步或反力分开。按指定时间同步起势，独立机位分别交代每一方施法、蓄力、完整成型，避免同画面互吞")]
        else:
            start = [("first", "先借交锋反力拉开距离，地面或衣物给出反馈。第一方单独起手、蓄力，全景交代完整成型"),
                     ("second", "再单独交代另一方在远端起手、蓄力和完整成型，保留第一招与地标的关系")]
        return "duel_cast", start + [
            ("contact", "两招各自成型后才用开阔全景交代中场交会，保持两种轮廓可辨，合击则指向共同目标"),
            ("result", "交点变化传给身体或场地，指定悬念结尾就停在危险将至的征兆"),
        ], "分清谁先看懂对方的破绽。两侧视点交还共同地标，沿景深交代接点和反作用。"
    if "command" in routes:
        return "command", [
            ("cue", "分清待命与发令，明确起效的身体信号"),
            ("response", "信号之后才允许对应的队列、弹道或地面开始变化"),
            ("result", "留一个在作用方向上变化的目标，体现阵线或退路改变"),
        ], "从发令者的手势追到执行者，再用首个可见落点确认命令生效。"
    if has("万剑|剑阵|结阵|阵法|法相|领域展开|群剑|法阵"):
        return "formation", [
            ("origin", "找到阵眼、发令者或生成面，用近处参照交代起点"),
            ("formation", "展现层间次序，先导、跟随与边缘补位至少两层存在相对运动"),
            ("result", "让改变传到目标或界限。止于命中前时，给遮蔽、逼近或退路缩小"),
        ], "决定场面由谁控制、约束谁的行动。先让观众看懂局部秩序，再用人和地标同框给出量级。"
    if has(SINGLE) and not has(PROJECTILE):
        return "single", [("action", "交代发力支点和路线"), ("result", "给接触、掠空或威胁到达的可见变化")], "一次动作只突出一处受阻或失衡，保留指定停点，不增招。"
    if has("单方|单人压制|单向|碾压|一边倒|无双|只攻不守|不(?:许|能|要)反击|清场"):
        return "pressure", [
            ("entry", "让第一道威胁堵住退路，防守方能采取符合要求的自救"),
            ("cost", "退路或支撑持续减少，手段升级或换线，保留压制关系"),
            ("result", "回到同一地标，明确还剩多少行动空间"),
        ], "比较直追与预判封路的代价，避免擅自增加反杀、回合复位或停手等候。"
    if has("地空|空中连|空战|升空追|挑飞|俯冲"):
        return "vertical_exchange", [
            ("launch", "说明第一次改变高度的支点或推力来源"),
            ("redirect", "空中换向前交代旧惯性和新外力，用高度差制造第二次威胁"),
            ("result", "借掠过的固定物或变化的落点确认速度与结果"),
        ], "先看脚下再跟重心，升降时保留参照物，切换前辨明追击者与落点。"
    if has(PROJECTILE):
        return "projectile", [
            ("release", "用弓臂回弹或发射装置变化明确离手方向"),
            ("path", "让弹道经过可定位的前景，或从靶方视点看遮蔽物逼近"),
            ("result", "交代受力点，再带到支撑、躲闪或后景的后果"),
        ], "先决定攻击封哪条路线。用掠过的物体传递速度，避免把弓手编成近身剑客。"
    if "variation" in routes or has("逆转|反转|破局|博弈|陷阱|反制|借力"):
        return "exchange", [
            ("setup", "交代目标和一处会再用到的距离、握法、习惯或场地条件"),
            ("pressure", "让一方原本的选择被封住，下一招从被迫改变的重心开始"),
            ("payoff", "兑现前面的条件，给新机会或代价，沿用原有胜负和收尾"),
        ], "比较两条赢法，选一条只有这两个人在这里才成立的路线。用场地改变招式选择。"
    return "action", [
        ("action", "选取符合人物能力与目的的动作，给出可辨认的触发"),
        ("result", "显示受力、落空、取位或对方选择的变化，停在约定处"),
    ], "同一控制目标试两个不同的力向，用对手可察觉的信号或环境变化解释当下的选择。"


def craft(text, routes, mode, constraints):
    """Give the writer usable choices even without source documents."""
    notes = []
    def add(pattern, advice):
        if re.search(pattern, text):
            notes.append(advice)
    if mode in ("performance", "subtext"):
        add("守护|保护|送别|离别", "先在同框里量出两人的距离。用挡住视线、让出路径或一次没完成的动作改变关系。")
        add("猜疑|隐瞒|谎|试探", "台词与身体可以传递相反信息。眼神先落在证物上，再回到对方，按知情顺序安排反应。")
    elif "creative" in routes:
        add("万剑|剑阵|箭雨|飞剑|群剑", "前缘先转向，中段错层补隙，后列因惯性迟转；只让前缘推动云尘或投下移动阴影，避免整群像一块板。")
        add("法相|巨像|召唤", "用环境遮挡露出局部，再让局部与施术者的动作产生呼应，最后露出巨像和参照物，别让缩放代替成形。")
        add("剑阵|符文|结阵|阵法|领域|法阵", "先按用途选阵形。护持围住缺口，封锁从出口合拢，攻阵先显缺齿再补位。明确外界、阵心和破坏后还在的边界。")
        add("拳脚|徒手|近身|肘击", "保留手脚的实际距离。区分挡偏、落空与撞停，下一拍从残留重心发起，特写后回到双方关系。")
        add("长枪|蛇矛|回马枪|枪杆", "远距看尖端控线，近距看握点与杆尾；换线交代支点，镜头不截断两端相对位置。")
        add("箭雨|弩|射箭|弓箭|弓手|射一箭|拉弓|穿盾", "用弦松、箭离、遮挡掠过和受力滞后串起路线，保留原定数量。")
        add("绳索|软鞭|锁链|长鞭", "标出固定端、松弛段和张紧时机，先传到拐点再带动自由端，松开后保留回摆。")
        add("大招|爆炸|爆裂|对轰", "先显局部挤压，再给外扩、迟到的环境反应和留痕。用同一参照量出改变，悬念结尾按要求截停。")
    if "creative" in routes:
        add("对白|文戏|表演|隐瞒|情绪|对话", "让上一句的气口、手势或目光改变下一招的时机。交锋后，负重和伤势延续到下一句。")
    if continuous_view(constraints):
        notes.append("用人物移动、遮挡和焦点转移完成信息交接，同一连续视点内验证方向与距离，取消所有切镜建议。")
    if re.search(FIXED, positive(constraints)):
        notes.append("机位锁定，取消跟随、推拉和震镜，用景深、遮挡和画内运动引导注意力。")
    if "vertical" in routes:
        notes.append("竖幅让主轨迹走纵深或对角，关键细节与承接对象留在安全区内。")
    return notes


def compose(brief, routes, text, sources=None):
    # The suggestions never change the requested duration, viewpoint, plot or delivery stage.
    clean = re.sub(r"(?:不要|不用|不加|禁用|禁止|去掉|取消|无)(?:再|出现|任何)?(?:大招|法相|剑阵|特效|闪帧|冲击帧|连击|反转|切镜|慢动作)", "", text)
    mode, moments, scene = shape(clean, routes)
    spec = {"mode": mode, "scene": scene, "moments": [{"key": k, "task": v} for k,v in moments],
            "craft": craft(clean, routes, mode, text)}
    from film_rules import constraints
    cast = constraints(text, routes, brief["stage"])
    if cast and "creative" in routes:
        if cast["no_contact"] and mode == "duel_cast":
            spec["moments"] = [m for m in spec["moments"] if m["key"] not in {"contact","result"}]
            spec["scene"] = "按指定终点停在两边约定的动作，保留双方在画内的位置，不续写交会或胜负。"
        if cast["stop_charge"]:
            spec["moments"] = [dict(key="charge",task="拉开距离后交代蓄力，停在用户指定的时刻")]

        spec["cast_plan"] = ["先用位移与现场反馈建立远距，开阔处起手、蓄力，全景看清成型"]
        if cast["stop_charge"]:
            spec["cast_plan"] = ["交代远距站位、身体起势与蓄力过程，在指定时刻停止，不追加成型或碰撞"]
        elif cast["mode"] != "single":
            spec["cast_plan"].append("先后独立交代两套招式各自起手、蓄力、成型，保持色彩和轮廓独立")
            if cast["continuous"]:
                spec["cast_plan"].append("遵守约定机位，靠先后动作、分区和焦点交接，不强加切镜")
            if cast["sync"]:
                spec["cast_plan"].append("按用户指定时间同步起势，分别展示两套完整过程，不用同框挤压")
            if not cast["no_contact"]:
                spec["cast_plan"].append("两招都成型后才全景交代中场对碰或共同目标，特写不超过0.8秒")
    if "direction" in routes:
        spec["staging"] = staging(routes, scene)
        if "creative" not in routes and brief["stage"] != "script":
            spec["scene_plan"] = neutral_plan(brief, text, routes)
    if mode == "projectile" and re.search(FIXED, positive(text)):
        spec["moments"][1]["task"] = "让弹道掠过画面内固定参照，用同一视点交代去向"
    if mode != "impact_only":
        if mode in ("subtext", "performance"):
            rhythm = "用平常的动作速度建立预期，关系改变时让一次动作提前中断，结尾让观众自己补完。"
        elif mode == "showcase":
            rhythm = "先看清辨识点，在一个标志动作上改变姿态，主体落稳后再让衣料或光影收束。"
        elif mode == "transition":
            rhythm = "让前场线索先被辨认，变化最快处交接，后场留时间读清新地点或时间。"
        elif mode == "camera":
            rhythm = "先建立空间参照，随新信息出现改变视点或焦点，在目标清晰时停稳。"
        elif mode == "single" or re.search(SINGLE, clean):
            rhythm = "只给一次出手，缩短预备，在受力方向改变的瞬间看清接点，留意余势。"
        elif mode == "pressure" or "fast" in routes:
            rhythm = "威胁重叠，短动作换线维持压力。仅在最难挽回的后果处拉开轻重差，节拍间不复位。"
        elif mode in ("formation", "duel_cast", "command") or "finisher" in routes:
            rhythm = "局部预兆逐步占据空间，在边界改变时给最强一拍，余波沿先前运动方向收束。"
        else:
            rhythm = "先看清距离，变化处压缩间隔，给改变局面的一拍足够时间。"
        spec["rhythm"] = rhythm
        seconds = brief.get("seconds")
        if mode in ("performance", "subtext"):
            load = "同一行为可兼顾交代关系和引出疑问，保留接收者察觉或错过信号的时间。"
        elif "creative" not in routes:
            load = "同一时刻只突出一个辨认对象，允许一镜完成多个信息节点。"
        else:
            load = "连续位移可共享一个目标。新威胁、形态变化、场地改变各自需要辨认时间。"
        if seconds and seconds <= 6:
            load += "短段保留一个主要改变，前因合入起势，结果从动作内部带出。"
        if re.search("拆条|分段生成|多条|多段生成", clean):
            load += "按可接续的动作交界分段，继承朝向、轴线、光线和下一段起速。"
        spec["load"] = load
    if "creative" in routes or mode == "impact_only":
        spec["impact"] = design(text, routes)
    if mode == "impact_only" and spec.get("impact"):
        from impact_score import arrange
        fx = spec["impact"]
        arrange(fx, [{"span": None, "contacts": fx["beats"]}], (sources or {}).get("items", []),
                bool(re.search(FIXED, positive(text))))
    if "creative" in routes:
        from scene_direction import build
        scene = build(brief, spec, sources or {}, routes)
        spec["scene_plan"] = scene
        if len(scene["shots"]) > 1:
            spec["rhythm"] = [dict(span=x["span"], purpose=x["camera"]["priority"],
                                   timing=x["camera"]["timing"]) for x in scene["shots"]]
    return spec
