"""Allow the host to surface a task-specific decision backed by any installed guide."""
from capabilities import search


def resolve(hints, mode, allowed):
    branch, reply = hints.get("branch"), hints.get("choice")
    if branch is None:
        if reply is not None:
            raise ValueError("答复缺少对应的创作问题")
        return dict(question=None, selected=None)
    if (not isinstance(branch, dict) or set(branch) != {"title", "options"} or
            not isinstance(branch["title"], str) or not branch["title"].strip() or
            not isinstance(branch["options"], list) or not 2 <= len(branch["options"]) <= 4):
        raise ValueError("创作分支须提供问题和两至四个方案")
    known = {item["guide"] for item in search()}
    choices, labels = {}, []
    for option in branch["options"]:
        if (not isinstance(option, dict) or set(option) - {"id", "label", "goals", "guides"}
                or not all(isinstance(option.get(k), str) and option[k].strip() for k in ("id", "label"))):
            raise ValueError("每项须有编号和实际画面差异")
        key = option["id"]
        guides, goals = option.get("guides", []), option.get("goals", [])
        if (key in choices or not (guides or goals) or
                not all(isinstance(items, list) and all(isinstance(v, str) and v in scope for v in items)
                        for items, scope in [(guides, known), (goals, allowed)])):
            raise ValueError("方案须绑定有效的目标或已安装资料，编号不得重复")
        labels.append(dict(id=key, label=option["label"]))
        choices[key] = dict(**labels[-1], guides=guides, goals=goals)
    if reply is None and mode == "direct":
        reply = labels[0]["id"]
    if reply is None:
        return dict(question=dict(id="branch", title=branch["title"], options=labels), selected=None)
    if not isinstance(reply, str) or reply not in choices:
        raise ValueError("答复与当前方案不匹配")
    return dict(question=None, selected=dict(**choices[reply],
                source="answer" if "choice" in hints else "delegated"))
