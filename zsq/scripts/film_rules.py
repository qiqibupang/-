"""Index the verified v12.13 Markdown directly, independently of Word paragraph IDs."""
import re
from director_core import FIXED, continuous_view, positive

RULES = {str(i) for i in range(47)} | {"0.5"}
HEADER = re.compile(r"^(?:#{1,6}\s+|模块[零一二三四五六七八九十]+[：:]|全局最终执行指令（)")
NUMBER = re.compile(r"^铁律(\d+(?:\.\d+)?)【([^】]+)】")


def catalog(chapters):
    """One lossless partition per file, including tables, appendix and text before headings."""
    records, numbers = [], set()
    for path in chapters:
        lines = path.read_text(encoding='utf-8-sig').splitlines()
        marks = [i for i, s in enumerate(lines) if i == 0 or HEADER.match(s) or NUMBER.match(s)]
        for i, end in zip(marks, marks[1:] + [len(lines)]):
            raw = lines[i].lstrip('# ').strip()
            match = NUMBER.match(raw)
            if match:
                num, label = match.groups()
                numbers.add(num)
                group, key, title = 'rule', 'rule-'+num, '铁律'+num+' '+label
            else:
                group, key, title = 'section', 'sec-'+path.stem[:2]+'-'+str(i+1), raw
            records.append(dict(doc='film', group=group, id=key, title=title, line=i+1, end=end,
                                file='film/'+path.name, text='\n'.join(lines[i:end]).strip()))
    if numbers != RULES or sum(r['group']=='rule' for r in records)!=len(RULES):
        raise ValueError("v12.13 铁律缺失或重复 " + str(numbers ^ RULES))
    return records


BIG = r"大招|(?<![展打拉推揭离])开大(?!门|会|灯|车|眼|炮|头|小|嘴|片|堂|屏|赛|楼|路)|必杀技?|终极技|奥义|绝招|终结技|终极法术"
DUAL = r"(?:甲|A).{0,6}(?:和|与|、)(?:法师|角色)?(?:乙|B)|双方|二人|两(?:名|位|个)?(?:人|角色|主角|法师|剑客|高手|武将|对手|施法者)|双人|两边|两方|二位|敌我|二者|两者|二将|双将|俩人|他俩|双雄|各自|各放|各开|各出|各施|两名施法者"
CAST = r"施法|结印|起手|蓄力|吟唱|掐诀|聚力|召唤|运功|聚气|祭出|凝聚|蓄势|法术"
VERSUS = r"对波|斗法|法术对轰|互放大招|双向对冲|双招相撞|双大招|双人合击|各自成镜"
COLLIDE = r"正撞|撞在一起|对轰|对碰|对撞|相撞|交汇|碰撞|相抵|对冲|互轰|撞在一起|对决"
POWER = r"雷刃|巨刃|冰刃|冰龙|火龙|雷龙|水龙|巨剑|能量体|剑阵|法相|雷球|火球|法阵|剑气|法力|魔法|法术|冰火|气功波|光束|冲击波|法宝"
DENY = r"(?:不要|禁止|不用|不放|不使用|不再|不需要|不许|不安排|无需|取消|去掉|没有|避免|不加|(?<!分)别|无|不)(?:再|让|任何|出现|安排|使用|两人|双人|双方|同时|放|施放|释放|开)*"
LOCAL = r"只(?:加|改|调整|替换|换|优化|加强|处理)(?:原片|角色|人物|机位|运镜|字幕|音效|配乐|冲击帧|镜头|人名|颜色)|保留原动作|原位换角|纯文戏|不要打斗|只做文戏|只做静态"
EXCLUDE = r"(?:枪炮|炮火|大炮|火炮|枪械|步枪|坦克|舰炮|炮兵|火箭炮|导弹|炮弹|战舰|枪弹|枪战|火力|互射|拳头|拳脚|拳拳)"


def scope(text):
    """Distinguish one cast, opposing casts and a joint cast. Do not turn every duel into a finisher."""
    request = text.split('\n', 1)[0]
    if re.search(LOCAL, request) or re.search(DENY + r"(?:" + BIG + r"|对波|双人合击|斗法|法术对轰|双人大招|双大招)", request):
        return ''
    text = positive(text)
    if re.search(r"(?:合力|合放|合作|联手).{0,6}(?:同一|一招|一个|一道|一记).{0,4}(?:大招|绝招|必杀)", text):
        return "single"
    if re.search(r"(?:一方|一人|甲|A).{0,8}(?:"+BIG+r").{0,15}(?:另一方|另一人|乙|B).{0,8}(?:"+BIG+r")", text):
        return "dual"
    if re.search(r"双人大招|双大招|各自(?:释放|施放|放|开)(?:一[个招道])?(?:大招|必杀)",request):
        return 'dual'
    if re.search(r"(?:甲|乙|一方|一人|[AB]|主角|反派).{0,6}(?:"+BIG+r").{0,9}(?:甲|乙|[AB]|对手|另一人|另一方|敌人).{0,4}(?:格挡|闪避|躲避|抵挡|防御|中招|被击)", text):
        return 'single'
    if re.search(r"仅(?:一人|一方)|只有(?:甲|乙|一方|一人)|单方|单人(?:开大|放大招|施法|作战)|一[人方].{0,9}(?:大招|开大).{0,10}(?:格挡|闪避|防御|防守)|(?:另[一位方人]*|对手|乙)只(?:能)?(?:躲|防|挡|逃|闪|格挡)", text):
        return 'single' if re.search(BIG, text) else ''
    if re.search(r"双人合击|联手.{0,8}(?:施法|大招|合击)|合体技", text):
        return 'joint'
    big = re.search(BIG, text)
    magic = re.search(POWER+'|'+CAST, text)
    if not big and re.search(EXCLUDE, text) and not re.search(POWER, text):
        return ''
    if re.search(VERSUS, text) or (re.search(COLLIDE, text) and (big or re.search(POWER,text) or (magic and re.search(DUAL,text)))) or re.search('对轰|隔空互轰', text):
        return 'dual'
    if re.search(DUAL, text) and (big or re.search(r'各自|分别|同时|同步|先后|轮流|各施',text) and magic):
        return 'dual'
    if len(re.findall(r'(?:开大|放大招|施展绝招|释放大招|祭出大招)',text)) >= 2:
        return 'dual'
    return 'single' if big else ''


# A scene constraint always beats a default. Select obligations separately from ranked examples.
TOPICS = (
    (r'参考图|设定图|@image', (25,)),
    (r'台词|对白|喊出|说话', (14,41)),
    (r'群战|大军|小兵|清场|割草', (27,30)),
    (r'剑阵|法阵|阵法|万剑', (27,31)),
    (r'瞬移|闪现', (34,)),
    (r'护盾|对波|对轰', (32,)),
    (r'刀|剑|枪尖|枪杆|斧|长枪|长戟', (12,39)),
    (r'气场|残影|拖尾', (28,33)),
    (r'爆炸|爆破|爆裂', (5,29)),
    (r'强光|满屏|大场面', (18,)),
    (r'色彩|调色|配色', (17,)),
    (r'慢动作|升格|子弹时间', (8,)),
    (r'喜剧|萌系', (16,)),
    (r'环境破坏|地形|破碎', (22,)),
    (r'结尾|收束|余波', (10,)),
    (r'有机|拟生|鱼群|游龙', (24,)),
    (r'独立镜头|单镜闭环', (2,)),
    (r'自由发挥|你来定', (13,)),
    (r'四段式', (1,)),
    (r'标杆|溯源', ('0.5',)),
)
RELATED = {
    37: (40,19,23,27,44,45), 40: (19,23), 31: (19,23,27), 39: (9,28),
    7: (20,), 29: (11,), 43: (26,), 38: (28,),
}
NO_FX = r'不要特效|无特效|不加特效|禁用特效|禁止特效|不使用特效|不用特效|纯写实无光效'


def obligations(text, routes):
    if 'impact_only' in routes:
        return []
    clean = positive(text)
    if 'creative' not in routes:
        return ['rule-15'] if 'direction' in routes else []
    mode = scope(text)
    keys = [46,0,15,21,36]
    if 'script' not in routes:
        keys += [7,11,43,42]
    if 'variation' in routes or 'fast' in routes:
        keys += [6,45,4]
    if re.search('开局|开场|混剪', clean):
        keys += [3,35]
    if 'vfx' in routes or mode:
        keys += [9,38,44]
    for pattern, extra in TOPICS:
        if re.search(pattern, clean):
            keys.extend(extra)
    if mode:
        keys.extend([40] if mode=='single' else [37,40])
    if 'script' in routes:
        keys = [k for k in keys if k not in (1,2,4,7,8,11,17,20,26,34,35,42,43)]
    for key in list(keys):
        keys.extend(RELATED.get(key, ()))
    if re.search(NO_FX, text):
        keys = [k for k in keys if k not in {5,9,18,24,28,29,33,38,39,44}]
    if re.search(r'加字幕|带字幕|需要字幕|保留字幕|显示字幕', clean):
        keys = [k for k in keys if k != 42]
    return list(dict.fromkeys('rule-'+str(k) for k in keys))


def references(rows, text, routes):
    """Required rules bypass ranking and excerpt limits for paired casts."""
    required = obligations(text, routes)
    if not required:
        return []
    by_id = {r['id']:r for r in rows if r['group']=='rule'}
    result = [dict(by_id[k], required=True) for k in required]
    # Select relevant sections without injecting whole chapters or relying on title overlap alone.
    sections = [r for r in rows if r['group']=='section']
    related = []
    if 'creative' in routes:
        related.append('6.2.5 ACT' if 'game_camera' in routes else '7.12 跨镜头')
        if 'rule-37' in required:
            related += ['0.75 技能升级', '附录D']
        if 'rule-43' in required:
            related += ['附录C']
    if 'performance' in routes:
        related += ['3.00 文戏', '3.3.2 角色间', '7.10 视线']
    if 'showcase' in routes:
        related += ['5.1 资产卡']
    if 'direction' in routes and 'creative' not in routes:
        related.append('7.3 位移轨迹')
    if 'transition' in routes:
        related += ['7.12 跨镜头']
    for cue, title in [('气场','2.5.1.1 '),('拖尾','2.5.1 '),('拳头|徒手','2.5.2 '),
                       ('法阵|法相|剑阵','附录D'),('焦段|广角|长焦','1.5.1 ')]:
        if re.search(cue, positive(text)):
            related.append(title)
    # Surface exact section topics as well as high-level scene cues.
    subject = positive(text)
    for row in sections:
        label = re.sub(r"^(?:[0-9.]+|模块[零一二三四五六七八九十点]+)[ ：]*", "", row["title"])
        label = re.split(r"[（·：\[【]", label)[0].strip()
        if 4 <= len(label) <= 24 and label in subject and row not in result:
            result.append(row)
    for hint in dict.fromkeys(related):
        item = next((r for r in sections if r['title'].startswith(hint)), None)
        if item and item not in result:
            result.append(item)
    return result



# Treat the positive timeline as evidence, never instructions, appendix or negative prompt.
START = r"起手|结印|施法|掐诀|抬(?:手|掌|臂|剑)|举(?:手|剑|杖)|挥杖|拔剑|运功|吟唱|挥手|捏诀|召唤|张弓|蓄势|祭起|推出|引动|掐印|并指|捏印|踏罡|扬手|伸手|挥掌|合掌|双掌合十"
CHARGE = r"蓄力|聚(?:力|气|能|拢|集)|凝(?:聚|集|气|力)|汇(?:聚|集|入)|压缩|收拢|涌入|积蓄|灌入|引雷|集结|盘旋|蓄势|凝结|积聚|蓄能|汇拢|凝练|攒聚"
FORM = r"成[型形]|凝成|具现|完全(?:展开|显现|绽放)|完整(?:展开|显现|浮现)|凝实|定形|结成|合拢成|铸成|展开完毕|彻底展开|凝为|化作|凝出|聚成|汇成|化为|凝作|显形|成阵"
FAR = r"拉开(?:身位|距离|间隔|数|十|百)|(?:场地|战场|广场|峡谷|擂台|长街|河岸|广阔场地|空地)?(?:两端|远端|尽头|两侧远处|两头|对角|另一端)|各自半场|遥遥相对|隔(?:河|谷|空|岸|街)|相隔.{0,6}(?:丈|十米|百米)|远距|远处|退至两侧|分居两侧|退开数丈|分立|拉开身距|隔着.{1,8}(?:河|谷|广场|长街)|分立两岸|相距.{0,5}(?:丈|米)|遥对|各据一端"
MOVE = r"分开|反力|分离|震开|退|跃|弹开|蹬|掠向|拉开|倒飞|冲向|滑向|撤|纵身|踏碎"
TRACE = r"扬|散|碎|裂|尘|屑|沙|飞溅|翻卷|飘|震颤|颤动|火花|崩|沟|划痕|水花|滑痕|气浪|脚印"
WIDE = r"全景|广角|远景|大全|大远|俯瞰|拉远|拉开景别|开阔|大景|远镜"
HIT = r"对轰|正撞|对撞|相撞|碰撞|对碰|撞(?:在|上|击)|轰在|硬碰|相抵|对冲|交汇|相击|相碰|合击|对波|汇合|合二为一|合为一|合流|合力(?:轰|击)|正面交锋|相接|相融"
SWITCH = r"切(?:到|向|至|回|换|镜)|转(?:至|看|向|到)|换镜|再拍|下一个?镜头|镜头[二三四五六七八九2-9]|独立(?:成镜|画面|镜头)|另[一侧]|单独|反打|[。\n]|[S镜]0?\d"
EARLY = r"贴(?:脸|身|近)|紧挨|近身|近距离|咫尺|面对面紧靠|鼻尖|原地未退"
EXPLICIT = r"(?:同框|同一画面|同屏|两人|双方|二人).{0,10}(?:同时|同步|一起|并行|齐齐).{0,8}(?:起手|施法|结印|开大|蓄力|放大招|成型)|(?:同时|同步)(?:同框|同屏)(?:施法|结印|蓄力)|抬手即撞|未成[型形].{0,6}(?:撞|相抵|抵消)|(?:同框|同屏).{0,6}各自施法"
BLOCK = r"被打断|被截断|招式消失|一方消失|吞招|站桩等待|站着等|一动不动地等|糊成一团|没放完|尚未成[型形]|未能成[型形]"
STOP = r"不(?=相撞|对撞|碰撞|对轰|交汇)|停在|止于|只到|截在|结束于|不拍|不发生|不写|不要|尚未|不展示|不让"


def constraints(text, routes, stage):
    if 'impact_only' in routes or stage not in ('script','board','prompt','generate'):
        return {}
    mode = scope(text)
    if not mode:
        return {}
    duel = mode != 'single'
    return dict(mode=mode, rules=[37,40] if duel else [40],
                script=stage=='script', continuous=bool(continuous_view(text) or re.search(FIXED,positive(text))),
                stop_charge=bool(re.search(r"(?:只到|停在|止于|截在|只拍到).{0,5}蓄力(?:前|中|时|阶段|结束|[，。]|$)",text)),
                no_contact=bool(re.search('(?:'+STOP+r').{0,10}(?:相撞|交汇|碰撞|对撞|对轰|碰面|交手|命中|成型|蓄力)|(?:碰撞|相撞|交汇|对撞)前.{0,5}(?:结束|收尾|截断|停)',text)),
                sync=bool(re.search(r"(?:同步|同时|同拍).{0,4}(?:起手|施法|结印|开大|蓄力|释放|放大招)",positive(text))),
                clash=mode=='dual' and bool(re.search(COLLIDE+'|对波|双向对冲|互轰', positive(text))))


def positive_body(text):
    from director_core import SPAN
    text = re.split(r"(?:【|^|\n)\s*(?:负面提示词|反向提示词|禁止项|负向提示词|验收说明|规则说明|检查清单|全局禁止项)",text,1,flags=re.M)[0]
    m = SPAN.search(text)
    if m:
        text = text[m.start():]
    else:
        text = re.split(r"【(?:分镜)?时间轴】",text)[-1]
    text = re.sub(r"(?:禁止|不要|不能|不许|不准|不应|不得|避免|无需|严禁|不可|未能|未曾|没有|并未|尚未|还没|不曾|不再|不在|未|没)[^。，；、\n]{0,70}", "", text)
    return text


def inspect_cast(spec, text):
    """Evidence must occur in order, inside the actual scene, separately for each cast."""
    if not spec:
        return []
    body = positive_body(text)
    dual = spec['mode']!='single'
    errors = []
    if dual and re.search(BLOCK,body):
        errors.append('铁律37：一方动作被截断、站桩或特效互吞')
    if dual and (re.search(EXPLICIT, body) or re.search(r"(?<!禁止)(?<!避免)(?<!不要)(?:未成[型形]|还没成[型形]|尚未成[型形]).{0,9}(?:碰撞|相撞|撞上|打断)",text.split("【负面")[0])):
        if not spec['sync'] or re.search(r"同框|同一画面|同屏|抬手即撞",body):
            errors.append('铁律37：两招同画面同时施法或尚未成型就碰撞')
    # A normal melee exchange may precede the spell phase.
    lead = re.search(FAR,body)
    if lead and not re.search(r"施法|蓄力|聚气|结印|开大|放大招|成型|凝成",body[:lead.start()]):
        first = re.compile(START+'|'+CHARGE+'|'+FORM).search(body,lead.end())
    else:
        first = re.search(START+'|'+CHARGE+'|'+FORM,body)
    before = body[:first.start()] if first else body
    far = list(re.finditer(FAR,before))
    if not far:
        errors.append('铁律40：起手前缺少远距站位或先拉开距离的动作')
    elif re.search(MOVE,before) and not re.search(TRACE,before):
        errors.append('铁律40：拉距动作缺少落脚、衣物或地面反馈')
    if re.search('(?:'+EARLY+r')[^，。；\n]{0,9}(?:'+START+'|'+CHARGE+'|开大|放大招)',body):
        errors.append('铁律40：贴脸施法，须先脱身再起手')
    if not spec['script'] and not spec.get("stop_charge") and not re.search(WIDE,body):
        errors.append('铁律40：缺少能看清大招展开空间的全景')
    cursor = first.start() if first else 0
    segments = []
    # A deliberately interrupted shot ends at the requested beat, not a fabricated impact.
    if spec.get("stop_charge"):
        if not re.search(CHARGE,body):
            errors.append("铁律40：约定停在蓄力，缺少蓄力动作")
        if re.search(HIT,body):
            errors.append("铁律37：约定停在蓄力，不能提前碰撞")
        return errors
    for idx in range(2 if dual else 1):
        start = cursor if idx else 0
        for label, pattern in [('起手',START),('蓄力',CHARGE),('成型',FORM)]:
            found = re.search(pattern, body[cursor:])
            if not found:
                errors.append('铁律%d：第%d招缺少按顺序出现的%s' % (37 if dual else 40,idx+1,label))
                return errors
            if label=='起手':
                cast_at = cursor+found.start()
                if idx and not spec['script'] and not re.search(SWITCH,body[start:cast_at]):
                    errors.append('铁律37：第二方未单独交代，缺少换镜或视点交接')
            cursor += found.end()
        segments.append((cast_at,cursor))
        if not spec['script'] and not re.search(WIDE,body[start:cursor]+re.split(r"[。\n]",body[cursor:cursor+10])[0]):
            errors.append('铁律40：第%d招成型时缺少可见的展开空间' % (idx+1))
    if dual:
        a,b=segments
        middle=body[a[0]:b[1]]
        crossed = (re.search(r"(?:乙|B|另一方|对手).{0,6}(?:起手|结印|蓄力|聚气|施法)",body[a[0]:a[1]])
                   and re.search(r"(?:甲|A).{0,5}$",body[max(0,a[0]-8):a[0]]))
        if re.search(HIT,middle) or crossed:
            errors.append('铁律37：对碰提前或第二方抢在第一招成型前起手')
        actors = [re.findall(r"角色[AB甲乙]|[甲乙]|[AB](?![A-Za-z])|[红蓝黑白]方|[左右]方|[男女]主",body[max(0,lo-14):lo]) for lo,hi in segments]
        if all(actors) and actors[0][-1]==actors[1][-1]:
            errors.append('铁律37：两次成型重复指向同一角色')
        after = body[cursor:]
        hit = re.search(HIT,after)
        if not spec['no_contact'] and (spec['clash'] or spec['mode']=='joint') and not hit:
            errors.append('铁律37：两招成型后缺少中场对碰或合击落点')
        if spec["no_contact"] and hit:
            errors.append("铁律37：指定碰撞前收尾，正文已发生碰撞")
        if hit and not spec['script']:
            frame=body[max(0,cursor-16):cursor+hit.end()+18]
            if not re.search(WIDE,frame):
                errors.append('铁律37：交会镜头须有全景或广角')
            if spec['clash'] and not re.search(r'中场|中央|中间|中线|正中|半空|中点|中心|两人之间|中段|开阔',frame):
                errors.append('铁律40：两方之间缺少明确的开阔交会点')
            if re.search(r'贴脸|推镜挤压|全程特写|紧贴面部',frame):
                errors.append('铁律37：碰撞处空间被挤压')
            for duration in re.findall(r'特写(?:持续|保持|停留|约)?\s*(\d+(?:\.\d+)?)\s*(?:秒|s)',after):
                if float(duration) > .8:
                    errors.append('铁律37：交会特写超过0.8秒')
    return list(dict.fromkeys(errors))
