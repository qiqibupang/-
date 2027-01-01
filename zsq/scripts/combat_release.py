"""Translate fight decisions into local checks on the prose actually leaving ZSQ."""
import re

from director_core import split, positive, FIXED, continuous_view, SPAN
from impact_design import OFF, FRAME
from impact_score import frame_policy, LEVELS
from intake import NO_FIGHT, NO_FAST, FAST
from workflow_rules import SIGNALS

FIGHT = SIGNALS["fight"] + r"|武斗|打斗|打戏|对打|战斗|交锋|格斗|战技|对决|厮杀|力劈华山|拆招|过招|刀来剑往|近战|对攻|交手|连招|重劈|挥剑.{0,10}挡|冲击帧"
SIDE = r"第三人称|[左右]?肩后|过肩|[左右]后(?:方|跟|视)|肩外"
WEAPON = r"(?:特效|元素|光效).{0,9}(?:刀剑|武器|兵器|贴刃)|(?:武器|刀剑|兵器|招招|每招|一招一式).{0,12}(?:特效|元素|光效|释放)"
RETURN = r"回彩|复色|恢复原色|回到原色|恢复实景|回实景|回到实景|原色不变|恢复常速"
STYLE = r"版画|木刻|剪影|反相|反色|负片|墨拓|水墨|网点|漫画|赛璐璐|线稿|硬边色块|套印|浮雕|拓印|明暗反转|轮廓反转|负形|反白|色块分割|素描|炭笔|蚀刻|撕纸|黑白闪"
SHAPE = r"十字|折线|斜线|竖线|横线|切线|刀痕|剑痕|斩痕|斜痕|切痕|裂纹|掌纹|放射|楔|同心|环|闭合|成.{0,1}扣|星芒|扇形|弧|分割|轮廓|锥|交叉|错位|棱|尖角|贯穿|轮辐|涟漪|刃痕|刀口|拳印|掌印|螺旋|裂隙|喷薄|三角|剪切"
FULL = r"全幅|全画|满幅|全屏|满屏|整屏|整幅|整个画面|全构图|整张|贯穿画幅"
AREA = FULL + r"|半幅|半画|半屏|半边|小半|三分之一|二分之一|1/[23]|局部|接触区"
TOUCH = r"实撞|撞|硬碰|碰上|磕|击中|砸中|拍中|顶住|斩中|压中|打中|命中|刺中|劈中|点中|踢中|掀开|压垮|击穿|撞实|锁腰|锁死|绷紧|勒紧|收紧|硬接|硬架|接住|封住|格住|挡住|相交|砸在|抵住|反砸|挑飞|破甲|击落|击碎|扣住|斩入|撞上|穿透|合拢|压住|相抵|交击|击在|钉入|咬合|贯入|劈开|砸落|触盾|触及|触地|砸地"
RESULT = r"退|滑|弹|屈|歪|偏|飞|压低|折|沉|抬|后仰|倾|倒|摔|松|脱|扬|塌|颤|压入|跌|翻|跪|滚|弯|撞|摇|勒|停|甩|砸|踉跄|坠|震高|下挫|掀|错步|陷|仰|垂|失衡|崩|破|裂|倒伏|顶开"
# A contact can have an ordered burst. A reference sheet, hold or return is not a contact.
MARK = re.compile(r"(?:冲击帧|命中帧|闪帧)(?!不|禁|同|也|均|都|统一|必须|要|只|次|的)|"
                  r"(?<![第下首每逐前后这那上单第])(?:连续)?(?:一|两|二|三|单|[123])帧(?!为|是|设定|人设|拼图|回彩|恢复|参考)|黑白闪|反相闪")
ATTACK = r"斩|劈|刺|扫|砸|砍|冲刺|突进|挥拳|击出|猛扑|踢|抡|抢攻|反攻|横切|突袭|挑|顶|进逼|射|撩|削|直冲|反手|冲锋"
REPLY = r"格挡|接刀|接剑|接招|硬接|挡|格|拨|避|闪身|还击|反击|截|卸|封|架|让过|躲|硬扛|蹲|压腕|顶开|弹开|偏头|折腰|侧身|劈空|闪过|扑空|反刺|反扫|回撩|回砍|错步|抢回|撬开|伏身"


def detect(brief, routes, body=""):
    request = brief["request"]
    text = request + "\n" + brief.get("context", "")
    if brief["stage"] not in {"script", "board", "prompt", "generate"}:
        return False
    if "impact_only" in routes:
        return True
    if re.search(NO_FIGHT, request) or re.search("只(?:改|换|处理|调整)(?:人名|角色|机位|镜头|字幕|运镜|服装|颜色|音效)", request):
        return False
    return "fight" in routes or (brief["stage"] == "generate" and bool(re.search(FIGHT, positive(text + "\n" + body))))


def prepare(brief, plan, body=""):
    routes = plan["routes"]
    if not detect(brief, routes, body):
        return {}
    request, context = brief["request"], brief.get("context", "")
    text = request + "\n" + context
    fx = plan.get("director", {}).get("impact", {})
    only = "impact_only" in routes
    policy = frame_policy(request + "\n" + context.replace("\n", " "), True, fx.get("unique", False))
    policy.update(fx.get("policy", {}))
    policy["no_shake"] |= bool(re.search(FIXED, positive(text)))
    off = re.search(OFF, request) or (not re.search(FRAME, request) and re.search(OFF, context))
    required = not off and "natural" not in plan["checks"] and (
        only or fx.get("required") or "visible_impact" in plan["checks"] or
        (brief["stage"] == "generate" and (re.search(FRAME, positive(text), re.I) or list(events(body)))))
    policy["required"] = bool(required)
    policy["plain"] = bool(re.search("保留原色|保持原色|原色不变|配色不变|不改色|不变色|色彩不变|不变调|不抽色", text))
    if re.search("明显的?冲击帧|强冲击帧|冲击帧要明显", positive(text)):
        policy["strong"] = True
    policy["no_shake"] |= bool(re.search("禁止震镜|禁用震镜", text))
    policy["off"] = bool(off or "natural" in plan["checks"])
    fast = bool("fast" in routes or (re.search(FAST, text) or re.search("高速|高频|紧凑|快打", text))
                and not (re.search(NO_FAST, request) or (not re.search(FAST, request) and re.search(NO_FAST, context))))
    lock = continuous_view(text) or "镜头连续" in text
    shoulder = bool(re.search(SIDE, positive(text)) and not re.search("不限机位|镜头不限|不规定镜头|不要第三人称|改用电影", request))
    timed = split(context)
    slots = fx.get("accents", [])
    if not slots and required:
        slots = [dict(span=span, cue=cue) for span, cue in timed if re.search(FRAME, positive(cue))]
    n = policy["count"] or len(slots) or 1
    finish = bool(re.search("终结|决胜|击败|收尾一击|大招|最后一击", positive(text)) or "finisher" in routes)
    result = dict(policy=policy, generation=brief["stage"] == "generate", only=only, fast=fast, shoulder=shoulder, continuous=lock,
                  weapon=bool(re.search(WEAPON, positive(text))), finish=finish,
                  each=bool(re.search("一招一式|每一?招|每一?击|招招", positive(text))),
                  side=next(iter(re.findall(r"([左右])(?:肩后|后方跟拍)", positive(text))), ""),
                  front=bool(re.search("正面|正前方|中轴", text) and re.search("[三3]次瞬移|三闪", text)),
                  duel=not re.search("单方面|单向|单方压制|无法还手|无力还手|不能还手|不能反击|独舞|单人练", text),
                  fixed=bool(re.search(FIXED, positive(text))), frames=[], shots=[])
    if required:
        for i in range(min(n, 100)):
            slot = slots[i] if i < len(slots) else {}
            last = finish and i == n-1
            level = 5 if last else 1 + (3*i//max(1, n-1))
            template = slot.get("frame", {})
            level = template.get("level", level)
            hold, shake, area = LEVELS[level-1]
            area = template.get("area", area)
            hold = template.get("hold", hold)
            shake = template.get("shake1080", shake)
            result["frames"].append(dict(
                trigger=slot.get("cue") or ("决定胜负的实触" if last else "第%d次改变攻守的实触" % (i+1)),
                span=slot.get("span"), shape=template.get("graphic", "沿实际受力方向设计主形"),
                art="保留现场材质" if policy["plain"] else ("反相剪影" if last else "硬边色块" if i%2 else "木刻"),
                palette="保留原色" if policy["plain"] else "暗部六成、施力主色三成、纯白受力边一成",
                area="接触区" if policy["local"] else area, level=level,
                hold=0 if policy["no_hold"] else hold, shake1080=[0,0] if policy["no_shake"] else list(shake),
                release="回彩接同一姿态，落脚或握点变化决定下一招"))
    if not only:
        for span, cue in timed:
            if not re.search(ATTACK+"|"+TOUCH+"|"+REPLY+"|对打|交手|追击|连招|交锋|拆招|对攻", cue):
                continue
            result["shots"].append(dict(span=span, cue=cue[:90],
                film="写出兵器带出的形色、实触、对手失位与现场反应，换向即收" if result["weapon"] else "来力落点改变重心，带出环境或衣物惯性",
                camera="同肩锁敌，地标反向滑过，脚步改变距离" if shoulder else "固定画框内交代双方位移" if result["fixed"] else "动作带动视点，下一段继承落点",
                anime="让上一招的破绽立刻引出还击" if result["duel"] else "每拍封掉一条退路，受方仍有可见反应",
                hits=[i+1 for i, f in enumerate(result["frames"]) if f["span"] == span]))
    return result


def clean(text):
    text = re.sub(r"(?:始终|全程)?不(?:换肩|越轴|切镜|跳切|硬切|切到反打|震镜|黑屏|绕后|横移|脱离武器)", "", text)
    return positive(re.sub(r"(?:绝无|不准|禁止|拒绝|不许|不要|不用|避免|不能|无需|不得|取消|无须|并无|(?<![形毫])无(?=版画|剪影|震镜|黑屏|反相|冲击帧|卡肉))[^，,。；;\n]*", "", text))


def action_text(piece):
    return re.split(r"\n\s*(?:全局|全片|每招|说明|统一|总则|备注|附注|所有冲击|【全局|【全片)|【全片|【全局", piece)[0]


def events(text):
    for span, raw in split(text) or [(None, text)]:
        body = clean(action_text(raw))
        marks = list(MARK.finditer(body))
        start = 0
        for i, m in enumerate(marks):
            if m.start() < start:
                continue
            before = body[max(start, m.start()-60):m.start()]
            if re.search(r"(?:卡肉|停留|定格|保持|顿|震|设定图|参考图|首帧|拼图|人设|仅有|最多|不超过|[处个组]明显|[处个组])\s*$", before):
                continue
            if not re.search("冲击|命中|闪|反相", m[0]) and not re.search(TOUCH, before):
                continue
            if not span and not re.search(TOUCH, before) and not re.search(r"[①-⑳]|第[一二三四五六七八九十\d]+处", m[0]+body[m.end():m.end()+1]+before[-3:]):
                continue
            if re.match(r"(?:要|不|禁|也|沿用|延续|继承|统一|均|都|同构图|保持原|只在|只给|时仍|清楚|明显)", body[m.end():]):
                continue
            # Don't borrow a later strike's recovery, or mistake its time code for this strike's.
            limit = m.end()+180
            for other in marks[i+1:]:
                between = body[m.end():other.start()]
                if re.search(RETURN, between) or re.search(r"(?:。|！|；)[^。！；]*?(?:"+TOUCH+r")", between):
                    limit = other.start()
                    break
            region = body[m.start():limit]
            back = re.search(RETURN, region)
            look = region[:back.start()] if back else region
            after = region[back.end():] if back else ""
            after = re.split(r"[！；\n]|。(?!镜头|相机|机位)", after, 1)[0][:80]
            yield span, before, look, after
            start = m.start() + (back.end() if back else len(region))


SHAKE = r"(?:镜头|机位|相机|[上下后前左右斜向])[^，。]{0,8}(?:震|振|后坐)|震镜|震\d+像素"


def check_frames(spec, text):
    policy = spec["policy"]
    rows = list(events(text))
    if policy["off"]:
        return ["已禁用冲击帧，正文仍出现变调"] if rows else []
    if not policy["required"] and not rows:
        return []
    errors = []
    count = policy["count"]
    if not rows or (count and len(rows) != count) or len(rows) < len(spec["frames"]):
        errors.append("冲击帧应核对%s处实触，找到%d处，火星或普通发光不能代替" %
                      (count or "至少%d" % len(spec["frames"]), len(rows)))
    if policy["no_black"] and re.search("黑屏|全黑|黑场|整屏黑", clean(text).replace("不黑屏","")):
        errors.append("冲击帧不能切成黑屏")
    holds, shapes = [], []
    for i, (span, before, look, after) in enumerate(rows):
        tag = (("%g–%g秒 " % tuple(span)) if span else "") + "冲击%d缺" % (i+1)
        local = before + look
        if i < len(spec["frames"]):
            planned = spec["frames"][i]["span"]
            if planned and (not span or not planned[0] <= span[0] < span[1] <= planned[1]):
                errors.append(tag.split("缺")[0]+"偏离计划命中时段")
        missing = []
        if not re.search(TOUCH, before[-44:]+look[:16]):
            missing.append("实触")
        if not re.search(SHAPE, look):
            missing.append("受力主形")
        if not policy["plain"]:
            if not re.search(STYLE, look):
                missing.append("具体画法")
            colors = set(re.findall("[赤红橙黄绿青蓝紫金银灰粉黑白朱绯靛墨铜黛碧]", re.sub("水墨|墨拓|木刻|金属|黑屏", "", look)))
            if not (2 <= len(colors) and colors.intersection("黑白")):
                missing.append("明暗配色及黑或白受力边")
        final = spec["finish"] and i == len(rows)-1
        if policy["local"] and re.search(FULL, look):
            errors.append(tag.split("缺")[0]+"违反局部范围要求")
        if not policy["local"] and not re.search(FULL if final else AREA, look):
            missing.append("终击全幅" if final else "画幅范围")
        if not policy["no_hold"] and not re.search(r"卡肉[2-8]帧|短挫|骤停|压停|顿帧|顿住|卡住[2-8]帧|凝滞|受阻停|定住", local[-(len(look)+18):]):
            missing.append("接触停顿")
        if policy["no_hold"] and re.search("卡肉|顿帧|骤停|压停|定格", local):
            errors.append(tag.split("缺")[0]+"违反禁停顿要求")
        if policy["no_shake"] and re.search(SHAKE, look+after):
            errors.append(tag.split("缺")[0]+"违反固定或禁震要求")
        if policy["plain"] and re.search("反相|反色|负片|抽色|撞色|变色|黑白版画", look):
            errors.append(tag.split("缺")[0]+"违反原色要求")
        if not policy["no_shake"] and not re.search(SHAKE, look+after):
            missing.append("顺势震镜")
        if not re.search(RESULT, re.sub(r"(?:镜头|相机|机位)[^，。]*", "", after)):
            missing.append("同动作回彩及受力后果")
        if re.search("两帧|二帧|2帧", re.sub(r"(?:卡肉|卡住|顿住|停顿)2帧","",look)) and not re.search("次帧|第二帧|再一帧|随后一帧", look):
            missing.append("多帧顺序")
        hold = re.search(r"卡肉(\d+)帧", local)
        if hold:
            holds.append(int(hold[1]))
        shapes.append(re.findall(SHAPE, look))
        if missing:
            errors.append(tag+"、".join(missing))
    if holds and (max(holds)>8 or min(holds)<2 or (len(holds)>1 and spec["finish"] and holds[-1]<=max(holds[:-1]))):
        errors.append("卡肉须在2–8帧内分级，终击最重")
    if len(shapes)>1 and spec["finish"] and shapes[-1] in shapes[:-1]:
        errors.append("终击重复普通命中主形，未升级")
    return errors


def approach(steps):
    if len(set(steps)) != 3 or any(not re.search(
            r"米|步|丈|尺|柱|阶|线|门|梁|面前|身前|近身|脚边|跟前|廊|砖|身位|落点|中段|近处", step) for step in steps):
        return False
    distances = [re.search(r"(\d+(?:\.\d+)?)米", step) for step in steps]
    known = [float(m[1]) for m in distances if m]
    return all(a > b for a, b in zip(known, known[1:]))


EFFECT = r"焰|炎|火|暗幕|暗影|刃影|紫影|黑影|雾|霜|冰|雪|雷|电弧|风刃|沙浪|墨痕|水刃|光刃|剑光|刀光|芒|气浪|暗刃|暗刀|暗柄|流彩|气劲|剑气|刀气"
TOOL = r"刀|剑|枪|戟|刃|弓|锤|棍|鞭|斧|笔|兵器|锋|扫|刺|斩|砍|劈|撩|削|横切"
SWING = re.compile(r"横斩|挥剑|挥刀|斜斩|重劈|猛劈|横扫|反刺|反撩|横切|下劈|横削|回撩|上挑|刺腰|上斩|削肩|低挑|斜砍|反砸|斩腰|追腰|反顶|扫脚|直刺|横劈|反斩|竖劈|连斩")


def weapon_moves(text):
    """A neighboring attack, its parry or its sparks cannot color an earlier swing."""
    for sentence in re.split(r"[。！；、\n]", text):
        parts = re.split("[，,]", sentence)
        for i, part in enumerate(parts):
            if not SWING.search(part):
                continue
            # Allow e.g. 挥刀，火焰沿刀锋迸出 but not 挥刀，对手用火剑格挡.
            if i+1 < len(parts) and not re.search(SWING.pattern+"|"+REPLY, parts[i+1]) and re.match(
                    r"(?:刀锋|剑锋|刃口|锋口|刀尖|剑尖|金焰|火焰|暗影|刃影|带出|卷起|拖出|迸出|拉出)", parts[i+1]):
                part += parts[i+1]
            yield re.split("逼他|逼她|被对手|被他|被她|被火剑|被暗刀", part)[0]


def inspect(spec, text):
    if not spec:
        return []
    errors = check_frames(spec, text)
    if not re.search(TOUCH+"|"+ATTACK+"|"+REPLY+"|战斗|交手|交锋|打斗|施法|结印|蓄力|对轰|开大|落雷|雷击|打击|对峙|逼近|对决|攻防|对打", clean(text)) and spec.get("generation"):
        errors.append("实际投词缺战斗动作")
    if spec["only"]:
        return errors
    body = clean(text)
    pieces = [(span, action_text(s)) for span, s in split(body)] or [(None, action_text(body))]
    if SPAN.search(body):
        body = body[:SPAN.search(body).start()] + "\n".join(s for _, s in pieces)
    else:
        body = pieces[0][1]
    third = re.search(SIDE, body)
    action = body[third.start():] if third else body
    if spec["shoulder"]:
        if spec["side"] and not re.search(spec["side"]+r"(?:肩|后)", action):
            errors.append("运镜：未保留约定肩侧")
        if not third or not re.search(r"(?:左|右)(?:斜)?(?:后|肩)|肩外|肩侧|背影.{0,8}(?:左|右)", body):
            errors.append("运镜：第三人称缺肩侧和前后景定位")
        if not spec["fixed"] and not re.search(r"跟拍|跟随|跟进|跟着|随.{0,7}(?:移动|后退|腰|平移)|跟.{0,5}腰", action):
            errors.append("运镜：缺跟随对象或位移")
        if spec["continuous"] and (re.search(r"换肩|换到|越轴|绕到身前|绕到正面|反打镜头", action) or
                (re.search("右后|右肩后", action) and re.search("左后方|左肩后", action))):
            errors.append("运镜：交战中跳轴换肩")
    if spec["continuous"] and re.search("切到反打|换机位|切到特写|硬切|跳切|反切|切成特写|切侧拍|切镜至", action):
        errors.append("运镜：连续段插入剪切")
    if spec["front"]:
        seq = re.search(r"(?:正前方|正面|中轴).{0,220}第一闪(.{1,68}?)第二闪(.{1,68}?)第三闪(.{1,130}?)(?:力劈华山|当头劈|当头砸|垂直劈)", body, re.S)
        if not seq or not approach(seq.groups()) or re.search("原地不动|仍在原地|仍然原地|还是原地|侧面入|侧方冲|横移|绕后|左右横跳|斜冲|侧翼|侧面现身", body[:seq.end()]):
            errors.append("运镜：须正面三次独立落位后当头劈")
    if spec["weapon"]:
        if not re.search(r"(?:换向|收招|回手|收势|回刀|停刃|转向|反向|转腕|收剑).{0,12}(?:收|灭|消|散|熄|止|敛|隐)", body):
            errors.append("电影：武器换向后特效没有收灭")
        if re.search("凭空出现|脱离(?:刀|剑|武器)|悬停不散|独立飞行|特效先行", body):
            errors.append("电影：特效脱离武器")
    exchanges = 0
    if spec["generation"] and spec["fast"]:
        for shot in spec["shots"]:
            start, end = shot["span"]
            if not re.search("快打|对攻|追击|拆招|反追|反扑|互攻|交锋|连斩", shot["cue"]):
                continue
            local = "".join(s for span, s in pieces if span and start <= span[0] < span[1] <= end)
            if not re.search(ATTACK, local) or (spec["duel"] and not re.search(REPLY, local)):
                errors.append("%g–%g秒 日漫：计划中的快打段缺攻防" % (start, end))
    for span, piece in pieces:
        # Exclude end cards and global summaries from timed action evidence.
        moves = re.sub(r"(?:冲击帧|命中帧|闪帧).*?(?:回彩|复色|$)", "", piece, flags=re.S)
        strikes = len(re.findall(ATTACK, moves))
        counters = len(re.findall(REPLY, moves))
        if not strikes:
            continue
        tag = ("%g–%g秒 " % tuple(span)) if span else ""
        if spec["weapon"] and (spec["each"] or re.search("剑|刀|枪|戟|刃|弓|锤|棍|鞭|斧|笔|兵器",moves)):
            if not re.search("(?:"+TOOL+r")[^。！]{0,12}(?:"+EFFECT+")", moves) and not re.search(
                    "(?:"+EFFECT+r")[^。！]{0,12}(?:"+TOOL+")", moves):
                errors.append(tag+"电影：本段缺兵器动作带出的特效")
            if spec["each"]:
                for move in weapon_moves(moves):
                    if not re.search(EFFECT, move):
                        errors.append(tag+"电影：此招未写随刃特效 "+move[:22])
        exchanges += min(strikes, counters)
        if spec["fast"] and spec["duel"] and strikes>=3 and not counters:
            errors.append(tag+"日漫：连续出招没有拆解或反抢")
    if spec["fast"] and spec["duel"]:
        if exchanges < (2 if len(pieces)>1 else 1) or re.search("站着挨打|轮流摆姿势|停下等|原地等招|只挨打|站桩不动", body):
            errors.append("日漫：缺连续威胁、应招和争回主动")
    return errors
