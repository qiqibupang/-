"""Local preference hints shared by both hosts. No raw conversation, assets or approvals."""
import argparse
import json
import os
from pathlib import Path
import tempfile

OPTIONS = {
    "opponent": {"able": "对手会变招，逼主角调整打法", "overwhelmed": "从头压制，追击不留空隙"},
    "audio": {"effects": "强化交手和环境音，不配乐不说话", "silent": "静音展示"},
    "finish": {"charged": "蓄势后重击命中，环境沿受力方向爆开", "element": "借场内元素逆转，法术命中清场",
               "close": "贴身破防后短促收招", "clash": "两股力量对轰，一方压溃另一方", "open": "不放大招，留悬念"},
    "pace": {"fast": "短招连续抢攻", "extreme": "极限快打，连续贴身抢拍", "duel": "虚实拆招，留出读招时间", "heavy": "少招重击，突出重量"},
    "impact": {"strong": "高反差冲击帧，保留人物和现场", "natural": "用实景形变和反弹，不加闪帧",
               "comic": "漫画式冲击帧，色块和速度线定形", "wave": "打出冲击波，让现场物件证明力度"},
    "view": {"shoulder": "肩后连续跟拍，人物自由表演", "long": "动态长镜头，顺着交手换位", "film": "电影分镜，依动作切换视角"},
    "focus": {"showcase": "以人物气质与标志动作为主", "performance": "以人物关系和情绪转折为主"},
    "design": {"art": "先定造型、光影与画风", "visual": "先查现有画面的可读性"},
    "ad": {"ad": "拆解开头、节奏与卖点", "motion": "先做视觉节奏与动效设计"},
}
MODES = {"smart", "deep", "direct"}


def location():
    return Path(os.environ.get("ZSQ_STATE_DIR") or Path.home()/".zsq") / "preferences.json"


def validate(values):
    if not isinstance(values, dict):
        raise ValueError("偏好须为对象")
    for key, value in values.items():
        pool = MODES if key == "mode" else OPTIONS.get(key, {})
        if not isinstance(value, str) or value not in pool:
            raise ValueError("仅支持已登记的创作偏好或访谈模式")
    return dict(sorted(values.items()))


def read():
    path = location()
    if not path.exists():
        return {}
    return validate(json.loads(path.read_text("utf-8-sig")))


def update(key, value=None):
    if key not in OPTIONS and key != "mode":
        raise ValueError("未知偏好")
    values = read()
    if value is None:
        values.pop(key, None)
    else:
        values[key] = value
    values = validate(values)
    path = location()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf8", dir=path.parent, delete=False) as fp:
        json.dump(values, fp, ensure_ascii=False, indent=2)
    os.replace(fp.name, path)
    return values


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["show", "set", "forget"])
    parser.add_argument("pairs", nargs="*")
    args = parser.parse_args()
    if args.action == "show" and args.pairs or args.action != "show" and len(args.pairs) != 1:
        parser.error("show | set key=value | forget key")
    if args.action == "set":
        key, _, value = args.pairs[0].partition("=")
        update(key, value)
    elif args.action == "forget":
        update(args.pairs[0])
    print(json.dumps(read(), ensure_ascii=False))
