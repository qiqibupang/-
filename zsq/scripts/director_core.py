"""Shared staging, shot constraints and non-combat scene plans."""
import re

SPAN = re.compile(r"^[ \t]*(?:\|[ \t]*|【|\[)?(\d+(?:\.\d+)?)\s*(?:秒|s)?\s*[-–—~至到]\s*"
                  r"(\d+(?:\.\d+)?)\s*(?=秒|s|\||｜|】|\]|\s|$)", re.I | re.M)
FIXED = r"固定机位|机位固定|固定镜头|锁机位|锁死机位|镜头不动|定机位|不运镜"
LONG = r"一镜到底|不切镜|长镜头|(?:禁止|不要|不许|不能|不得)切镜"


def continuous_view(text):
    return bool(re.search(LONG, positive(text)) or re.search(r"(?:禁止|不要|不许|不能|不得)切镜", text))


def split(text):
    marks = list(SPAN.finditer(text))
    out = []
    for i, m in enumerate(marks):
        body = text[m.end():marks[i+1].start() if i+1 < len(marks) else None]
        body = re.split(r"\n\s*【(?:全片连续性|负面|全局约束|禁止)", body, 1)[0]
        out.append(([float(m[1]), float(m[2])], re.sub(r"^(?:秒|[sS])?[\s】\]|｜]*", "", body).strip()))
    return out


def positive(text):
    return re.sub(r"(?:禁止|禁用|不能|不许|无需|不要|不用|不再|去掉|没有|避免)[^，,。；;\n]*", "", text)


def layout(brief):
    # Source matching may flatten the context. Timecodes require the original lines.
    text = brief["request"] + "\n" + brief.get("context", "")
    timed = split(text)
    locked = bool(re.search(FIXED, positive(text)))
    continuous = continuous_view(text) or locked
    if timed and "seconds" in brief:
        last = 0
        for (start, end), _ in timed:
            if last != start or start >= end:
                raise ValueError("请分清原片与采用稿，context 只留一套连续剧本时间")
            last = end
        if last != brief["seconds"]:
            raise ValueError("剧本时间与 seconds 不一致")
    return timed, locked, continuous


def narrative(text, routes):
    if "showcase" in routes:
        return "showcase", [
            ("signature", "从原设选一处轮廓、服装或随身物，让人先认出角色"),
            ("reveal", "用一个标志动作揭示角色习惯，让面部或完整身形可读"),
            ("hold", "落在能认清姿态和造型的状态，保留视线与持物侧"),
        ], "先认出是谁，再从动作读出性格，最后留下清晰的角色姿态。"
    if "performance" in routes:
        if re.search("隐瞒|隐忍|谎|假装|佯装|装作|试探|心虚|掩饰|猜疑", text):
            return "subtext", [
                ("mask", "先让表面意图成立，用原有物件或距离建立平静基准"),
                ("leak", "手、视线或呼吸中有一处违背表面态度，留给观众发现"),
                ("response", "让接收者或本人改变原动作，保留指定的知情差和结局"),
            ], "让观众先看到行为中的矛盾，按谁掌握信息决定何时看反应。"
        return "performance", [
            ("stimulus", "先给人物在意的对象或变化，明确视线落点"),
            ("response", "用距离、手势、呼吸或话音的变化给出可见回应"),
        ], "同一情境试两种表演，保留最能改变人物关系的一处微动作。"
    if "transition" in routes:
        return "transition", [
            ("out", "前场结束时给出能对应的形状、运动或视线"),
            ("bridge", "沿用相同方向、形状或遮挡，把注意力带到新场"),
            ("land", "以新地标或光线差让观众看清时空变化"),
        ], "让观众知道为什么要换场，并认出新场的第一个对象。"
    return "camera", [
        ("anchor", "明确起点、地标和最先被注意的对象"),
        ("change", "用遮挡变化、相对位移或光线引出新信息"),
        ("land", "在目标与原地标的关系清晰时收稳"),
    ], "以空间变化引导视线，落点揭示起幅看不到的信息。"


def staging(routes, intent):
    """One shared handoff even when the brief combines several specialties."""
    links = []
    if "showcase" in routes:
        links.append("从原设取辨识点，保留脸、轮廓与标志动作的可读时间。")
    if "performance" in routes:
        links.append("明确谁先察觉，用视线或手势把主动权交给下一位。")
    if "transition" in routes:
        links.append("让前场末态与下场首态共享一个可辨认线索，再交代新地标。")
    if "creative" in routes:
        links.append("将表演或登场的末姿接入起势，交锋的位移、体力与持物侧带回后续表演。")
    return dict(intent=intent, blocking="以稳定地标标记主体起止位置和朝向，改变方向前先让观众看懂路径。",
                handoff=links or ["让落点延续起始方向，停在新信息清楚的位置。"])


def neutral_camera(body, routes, locked, continuous):
    if re.search("空镜|无人场景", body):
        routes = ()
    if re.search("转场|过渡|匹配剪辑|换场", body) or ("transition" in routes and not {"performance", "showcase"}.intersection(routes)):
        focus, frame, move, pace = ("场景衔接", "让出点和入点占据同一视觉区域", "顺着遮挡或视线交给新地标", "先辨认共同线索，再读清新环境")
    elif re.search("对白|对话|交谈|台词|答话|低声|沉默|望向", body) or ("performance" in routes and "showcase" not in routes and not re.search("登场|亮相|展示", body)):
        focus, frame, move, pace = ("人物反应", "中景保留视线落点与人物间距", "让注意力从发出信号的一方移向接收者", "信号先到，给察觉或掩饰留一拍")
    elif "showcase" in routes or re.search("亮相|展示|登场|出场", body):
        focus, frame, move, pace = ("角色辨识", "保留轮廓、面部和标志细节的层次", "沿标志动作从辨识点引向完整姿态", "动作变化清晰后让轮廓停稳")
    else:
        focus, frame, move, pace = ("空间揭示", "用前景与远处地标确定纵深", "沿遮挡边缘移动，显出原先看不到的目标", "建立参照后再移动，在新目标上停稳")
    if locked:
        frame, move = "维持原景别和视点", "固定机位，靠画内运动、明暗或景深变化交接"
        if focus == "空间揭示":
            pace = "先建立静态参照，在目标显露后留出辨认时间"
    elif re.search("环绕|绕拍", body):
        move = "围绕主体沿同一方向移动，以背景视差交代角度，落稳时保留地标"
    if continuous:
        move += "，同一视点路径内完成，不切镜"
    return dict(priority=focus, frame=frame, movement=move, timing=pace)


def neutral_plan(brief, text, routes):
    timed, locked, continuous = layout(brief)
    shots = [dict(span=span, camera=neutral_camera(positive(body), routes, locked, continuous),
                  actions=[], camera_ids=[]) for span, body in timed or [(None, text)]]
    return dict(shots=shots, fixed=locked, continuous=continuous)


# Resolve headings in the selected archive. Use the selected film edition for staging and camera direction.
SECTIONS = {
    "acting": ("内心→外显速查", 9, "内心与可见表演"),
    "identity": ("5.1 资产卡", 2, "角色辨识与造型锚点"),
    "match": ("⑦匹配剪辑", 1, "匹配剪辑"),
    "scale": ("6.1 景别", 2, "景别与主体比例"),
    "path": ("7.3 位移轨迹", 1, "空间轨迹"),
    "axis": ("7.2 专属背景绑定", 2, "场面调度与背景参照"),
}


def section(lines, name):
    if name not in SECTIONS:
        return None
    heading, size, title = SECTIONS[name]
    for i, line in enumerate(lines):
        if line.strip().startswith(heading):
            end = min(i + size, len(lines))
            return dict(id="dir-" + name, group="method", doc="film", line=i+1,
                        end=end, title=title, text="\n".join(lines[i:end]))
    return None


def director_methods(rows, texts, routes, text):
    """Small, purpose-specific selection from the v12.13 film chapters."""
    wanted = []
    if "performance" in routes:
        wanted.append(("acting", "情绪关系映射"))
    if "showcase" in routes:
        wanted.append(("identity", "角色动线预规划"))
    if "transition" in routes:
        wanted.append(("path" if continuous_view(text) or re.search(FIXED, positive(text)) else "match", "跨镜头连贯性"))
    if "creative" in routes:
        wanted.append(("axis", "角色动线预规划"))
    elif not wanted:
        wanted.append(("path", "跨镜头连贯性"))
    if "script" not in routes and "creative" not in routes:
        cue = "视线匹配" if "performance" in routes else "运镜舒适度"
        if re.search(FIXED, positive(text)):
            cue = "跨镜头连贯性"
        wanted.append(("scale", cue))
    items = {}
    for name, cue in wanted:
        entry = section(texts.get("film", []), name)
        if entry:
            items[entry["id"]] = entry
        row = next((x for x in rows if x.get("doc") == "film" and
                    x.get("group") == "method" and cue in x["title"]), None)
        if row:
            items[row["id"]] = row
    return list(items.values())
