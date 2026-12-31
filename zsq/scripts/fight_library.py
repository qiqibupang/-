"""Local creative source index. Read only text/XML. Never execute package contents."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from impact_design import OFF, BUTT, BRACE, CLASH, WAVE
from director_core import director_methods, section
from fight_sources import film_sections, link_cases, markdown_sections

DEFAULT_HOME = Path.home()/'.codex/zsq-library/fight-v1'
HOME = Path(os.environ.get('ZSQ_FIGHT_LIBRARY') or DEFAULT_HOME)
BUNDLE = Path(__file__).resolve().parents[1]/'subskills/zsq-fight/references/library'
BUNDLED = dict(film='film', hui='hui.md', impact='impact', anime='anime')
BUNDLE_SHA256 = '02dd6bc6a92c16186078b92cdea9edc7cff1b3ea9d0aa1f1fc297d9eed0fe41c'
FILES = {'film': '电影工业级分镜提示词生成器skill_v12.13.docx', 'hui': '会风.md',
         'impact': '冲击帧优化器1.0(900款冲击帧).zip', 'anime': '日漫高燃打斗skill（冲击帧大招）.zip'}


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def extract(root):
    texts = {}
    for source, name in FILES.items():
        p = root/name
        if source == 'hui':
            texts[source] = p.read_text(encoding='utf-8-sig').splitlines()
            continue
        with ZipFile(p) as z:
            if sum(e.file_size for e in z.infolist()) > 64*1024**2:
                raise ValueError('资料包过大')
            if source == 'film':
                w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
                tree = ET.fromstring(z.read('word/document.xml'))
                lines = [''.join(node.text or '' for node in el.iter(w+'t')).strip() for el in tree.iter(w+'p')]
                texts[source] = [x for x in lines if x]
            else:
                for file in sorted(z.namelist()):
                    if file.endswith('.md'):
                        texts[source+'/'+Path(file).stem] = z.read(file).decode('utf-8-sig').splitlines()
    return index_texts(texts, {k: fingerprint(root/n) for k, n in FILES.items()})


# Only the published source files participate in both hashing and indexing.
BUNDLE_FILES = (
    'anime/AI打斗技能_安装说明.md',
    'anime/ai-fight-scene-design/SKILL.source.md',
    'anime/ai-fight-scene-design/references/flash-family.md',
    'anime/ai-fight-scene-design/references/principles.md',
    'anime/ai-fight-scene-design/references/quick-ref.md',
    'anime/ai-fight-scene-design/references/styles.md',
    'anime/ai-fight-scene-design/references/templates.md',
    'film/01-overview.md',
    'film/02-timing.md',
    'film/03-weapons-lenses.md',
    'film/04-combat.md',
    'film/05-performance.md',
    'film/06-magic.md',
    'film/07-continuity.md',
    'film/08-production.md',
    'film/09-moves.md',
    'film/10-unarmed.md',
    'film/11-combos.md',
    'film/12-elements.md',
    'film/13-scenes.md',
    'film/14-examples.md',
    'film/15-finisher.md',
    'impact/impact-frame-palette/SKILL.source.md',
    'impact/impact-frame-palette/agents/doubao.yaml',
    'impact/impact-frame-palette/agents/openai.yaml',
    'impact/impact-frame-palette/references/f1-crush.md',
    'impact/impact-frame-palette/references/f2-cut.md',
    'impact/impact-frame-palette/references/f3-field.md',
    'impact/impact-frame-palette/references/f4-lock.md',
    'impact/impact-frame-palette/references/f5-mutate.md',
    'impact/impact-frame-palette/references/f6-manifest.md',
    'impact/impact-frame-palette/references/f7-element.md',
    'impact/impact-frame-palette/references/families.md',
    'impact/impact-frame-palette/references/frames.md',
    'impact/impact-frame-palette/references/output.md',
    'impact/impact-frame-palette/references/style-color.md',
    'impact/impact-frame-palette/references/weapon-map.md',
)


def source_files(path):
    if path.name == 'hui.md':
        return [path]
    return [path.parent / name for name in BUNDLE_FILES if name.startswith(path.name + '/')]


def bundle_digest(path):
    # Hash paths and canonical UTF-8 so Git's CRLF setting cannot change the result.
    h = sha256()
    files = source_files(path)
    for file in files:
        if file.suffix not in {'.md', '.yaml'}:
            continue
        if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(BUNDLE.resolve()):
            raise ValueError('内置知识库缺少原始文件或路径异常 ' + file.name)
        h.update(file.relative_to(path).as_posix().encode() + b'\0')
        h.update(file.read_text(encoding='utf-8-sig').encode() + b'\0')
    return h.hexdigest()


def film_paragraphs():
    # Recover the original logical line numbers, including one paragraph per table cell.
    for chapter in source_files(BUNDLE/BUNDLED['film']):
        box = []
        for line in chapter.read_text(encoding='utf-8-sig').splitlines():
            if line.startswith('> '):
                box.append(line[2:].replace('&#32;', ' '))
            elif line.startswith('| '):
                cells = line[2:-2].split(' | ')
                if not all(cell == '---' for cell in cells):
                    yield from cells
            elif line and line != '>':
                paragraph = re.sub(r'^#{1,4} ', '', line)
                # Word indexes a paragraph with an anchored text box before its children.
                yield (''.join(box) + paragraph).strip()
                yield from (child.strip() for child in box)
                box.clear()


DIRECTOR_SHA256 = "2b898e73bb228a0365c6c8ba5b441ad7897894011c928b2427ba88ed02fd9839"


def director_data():
    """Verify and read just the two common archives, without building a fight index."""
    sources = {k: bundle_digest(BUNDLE/BUNDLED[k]) for k in ("film", "hui")}
    if source_id(sources) != DIRECTOR_SHA256:
        raise ValueError("公共导演资料校验失败")
    texts = {"film": list(film_paragraphs()),
             "hui": (BUNDLE/BUNDLED["hui"]).read_text(encoding="utf-8-sig").splitlines()}
    rows = []
    def add(group, key, doc, i, end, title):
        if group == "method":
            rows.append(dict(id=key, group=group, doc=doc, line=i+1, end=end, title=title,
                             text="\n".join(texts[doc][i:end]).strip()))
    markdown_sections(texts, add)
    return dict(version=2, rows=rows, texts=texts, archive="director")


def bundled_data():
    sources = {k: bundle_digest(BUNDLE/name) for k, name in BUNDLED.items()}
    if source_id(sources) != BUNDLE_SHA256:
        raise ValueError('内置知识库不完整或内容已变，请核对四组资料和版本')
    texts = {'film': list(film_paragraphs()),
             'hui': (BUNDLE/BUNDLED['hui']).read_text(encoding='utf-8-sig').splitlines()}
    for key in ('impact', 'anime'):
        for path in source_files(BUNDLE/BUNDLED[key]):
            if path.suffix != '.md':
                continue
            # Keep the upstream section ID without registering extra SKILL.md entries.
            stem = 'SKILL' if path.name == 'SKILL.source.md' else path.stem
            texts[key+'/'+stem] = path.read_text(encoding='utf-8-sig').splitlines()
    return dict(index_texts(texts, sources), archive='bundled')


def source_id(sources):
    return sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()


def index_texts(texts, sources):
    rows = []
    def add(group, key, doc, i, end, title):
        body = '\n'.join(texts[doc][i:end]).strip()
        rows.append(dict(id=key, group=group, doc=doc, line=i+1, end=end, title=title, text=body))
        return rows[-1]
    film_sections(texts['film'], add)
    link_cases(rows)
    markdown_sections(texts, add)
    stats = Counter(r['group'] for r in rows)
    if any(stats[k]!=n for k,n in dict(
            move=50, case=27, extension=38, impact=907, template=5, rhythm=6,
            formation=10, sword_array=5, manifestation=1, element=13, camera=9, ending=7, curve=5, syntax=31
    ).items()) or len({r['id'] for r in rows}) != len(rows) or any(
            r['group'] == 'case' and not r['related'] for r in rows):
        raise ValueError('资料结构变化，保留旧索引 '+str(stats))
    return dict(version=2, stats=stats, rows=rows, texts=texts, sources=sources)


def build(source):
    HOME.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=HOME) as temp:
        p = Path(temp)
        for n in FILES.values():
            shutil.copyfile(source/n,p/n)
        data = extract(p)
        token = source_id(data['sources'])
        if not (HOME/token).exists():
            p.rename(HOME/token)
        elif any(fingerprint(HOME/token/n)!=data['sources'][k] for k,n in FILES.items()):
            raise ValueError('原件校验异常，请核对本地副本')
    data['archive'] = token
    with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=HOME,delete=False) as f:
        json.dump(data,f,ensure_ascii=False)
    Path(f.name).replace(HOME/'index.json')
    return data['stats']


def use_bundle():
    # Keep an explicitly selected private library isolated, including missing/old indexes.
    return HOME == DEFAULT_HOME and not (HOME/'index.json').exists() and BUNDLE.is_dir()


def data():
    if use_bundle():
        return bundled_data()
    return json.loads((HOME/'index.json').read_text(encoding='utf8'))


def archive(db):
    token = source_id(db['sources'])
    if db['archive'] == 'bundled' and token == BUNDLE_SHA256:
        return BUNDLE
    if db['archive'] != token or any(fingerprint(HOME/token/n) != db['sources'][k]
                                     for k, n in FILES.items()):
        raise ValueError('本地原件与登记摘要不符，请先核对来源')
    return HOME/token


def rank(rows, query, group, limit=3, exclude=()):
    """Prefer exact names and phrases. Do not pad with zero matches."""
    words = set(re.findall(r'[a-zA-Z0-9]+|[\u4e00-\u9fff]', query))
    pairs = set(re.findall(r'(?=([\u4e00-\u9fff]{2}))', query))
    def score(r):
        title, body = r['title'], r['text'][:260]
        name = re.split(r'[·【]', title.split('】')[0])[-1]
        exact = 100 if (len(name) >= 2 and name in query) or r['id'] in query else 0
        single = sum(3*(k in title)+(k in body) for k in words)
        return (exact + min(9, single)
                + sum(15*(p in title)+4*(p in body) for p in pairs))
    scores = [(score(r), r) for r in rows if r['group'] == group
              and not any(x in r['text'] for x in exclude)]
    return [r for s, r in sorted(scores, key=lambda pair: -pair[0]) if s][:limit]


# Query cues, compatible move categories, impact images.
WEAPONS = (
    ('弓|箭|弩', None, '弓弦|箭|弩|穿盾'),
    ('枪械|步枪|手枪|枪弹|枪口|机枪|狙击|子弹', None, '枪口|枪弹|子弹|弹道'),
    ('枪|矛|戟', '枪', '枪|矛|戟|上挑'),
    ('刀|居合|砍杀|互砍|对砍', '刀|居合', '刀|刃|斩|劈'),
    ('剑', '剑', '剑|刺点|格挡'),
    ('拳|腿|体术|徒手|空手|肘击|格斗', '拳|掌|体术', '拳|掌|腿|肘|踢'),
    ('鞭|锁链|绳索|软兵|骨伞', '索|软兵', '链|丝|缠|绳'),
    ('法术|施法|雷法|冰封|咒术', '法术|法·', '法术|雷|冰|符'),
)


def choose(rows, text, routes, texts=None):
    common = []
    if {"direction", "performance", "showcase", "transition"}.intersection(routes) and "impact_only" not in routes:
        common = director_methods(rows, texts or {}, routes, text)
        if "creative" not in routes:
            return common
    banned = []
    def omit(match):
        word = re.split('特效|效果|元素|造型', match[1])[0]
        if word:
            banned.append('龙' if '龙' in word else word)
        return ' '
    query = re.sub(r'(?:不要|禁止|不许|不出现|避免|不用|禁用|无需|去掉|无(?=龙|特效|配乐))'
                   r'(?:再|出现|加入|使用|有|加|用)*([^，。；、,;\s]{1,10})', omit, text)
    def hit(pattern):
        return re.search(pattern, query)
    fx = not re.search(r'(?:无|不要|禁止|禁用|不用|不使用|不加|无需|去掉)(?:任何|全部)?特效', text)
    fixed = hit('固定机位|机位固定|镜头不动|锁机位|锁死机位|固定镜头|定机位|不运镜')
    exclusions = bool(banned)
    if hit('射一箭|一支箭|单箭|一箭|仅一支'):
        banned.extend(['箭雨', '齐射', '多箭', '齐发'])
    if hit('挡下|挡住|未穿透|不能穿|不可穿'):
        banned.extend(['贯穿', '穿盾', '入体', '穿透'])
    ranged = hit(WEAPONS[1][0])
    weapons = [(kind, image) for cue, kind, image in WEAPONS if hit(cue) and not (ranged and kind=='枪')]
    if hit('徒手|空手|拳击|拳肘') and not hit('腿|踢'):
        query += ' 拳法'
    if 'fast' in routes:
        query += ' 连段'
    if 'finisher' in routes:
        query += ' 终结'
    items = {}

    def take(group, hint='', n=1, pool=rows):
        selected = rank(pool, query+' '+hint, group, n, banned)
        items.update((r['id'], r) for r in selected)
        return selected

    def method(doc, cue):
        take('method', cue, pool=[r for r in rows if r['doc'] == doc and re.search(cue, r['title'])])

    def include(*keys):
        wanted = set(keys)
        for row in rows:
            if row["id"] in wanted:
                items[row["id"]] = row

    def impact():
        if not fx or re.search(OFF, text, re.I):
            return
        from impact_design import contacts
        from impact_score import image
        titles = {image(b["cue"], b["family"]) for b in contacts(query)}
        include(*(r["id"] for r in rows if r["group"] == "impact" and r["title"] in titles))
        # Select by contact surface before expanding by weapon. Never drop a
        # blunt handle hit just because its visual reference is filed under clubs.
        preferred = []
        for pattern, titles in ((BUTT, "棍端撞点"), (BRACE, "枪杆压桥"),
                                (CLASH, "两个菱形对冲"), (WAVE, "冲击环|环形冲击"),
                                ("横扫|横切", "枪杆横扫"), ("突刺|直刺", "枪尖压缩点")):
            if not hit(pattern):
                continue
            if "枪" in titles and not hit("长枪|枪杆|枪尖|横枪|枪尾|蛇矛|戟|长棍"):
                continue
            preferred.extend(take("impact", titles, pool=[
                row for row in rows if row["group"] == "impact" and re.search(titles, row["title"])]))
        for _, image in ([] if preferred else weapons):
            if hit('剑阵|万剑') and image.startswith('剑'):
                continue
            take('impact', n=2, pool=[r for r in rows if r['group']=='impact' and
                 re.search(image, r['title']) and (ranged or not re.search('枪口|枪弹|子弹', r['title']))])
        cues = re.findall('法相|法阵|剑阵|领域|冰封|落雷|爆炸', query)
        if cues:
            for cue in dict.fromkeys(cues):
                take('impact', cue, pool=[r for r in rows if cue in r['title']])
        elif not weapons and not preferred:
            take('impact', n=2)
        for doc, cue in [('frames','五级强度'), ('weapon-map','主族与取材'),
                         ('style-color','适配矩阵|元素主色|画风与修饰')]:
            method('impact/'+doc, cue)
        if hit('闪|漫画|日漫|冲击帧|命中帧'):
            method('anime/flash-family', '配合|组合用法')

    if 'impact_only' in routes:
        impact()
        return list(items.values())
    for row in common:
        items[row["id"]] = row

    from combat_direction import ACT, KITE
    if "creative" in routes:
        include("film-6066")
        if not fixed and ("game_camera" in routes or re.search(ACT, query, re.I)):
            include("hui-3588")
        if hit(KITE + "|对攻|追击|格挡|破锁|攻防|逼近|追兵|反击|交锋"):
            include("TD")
    for kind, _ in weapons:
        if not kind:
            continue
        for group in ('move', 'extension'):
            pool = [r for r in rows if r['group'] == group
                    and re.search(kind, r.get('discipline', r['title']))]
            if kind == '拳|掌|体术':
                pool = [r for r in pool if not re.search('伞柄|剑柄|刀|矛|一枪|枪杆', r['text'])]
                if hit('拳肘|拳击|挥拳|只用拳') and not hit('腿|踢'):
                    pool = [r for r in pool if re.search('拳|掌|肘', r['title'])]
            if kind == '剑' and hit('剑阵|万剑|结阵|剑域'):
                pool = [r for r in pool if re.search('剑阵|万剑|结阵|剑域',r['text'])]
            take(group, n=1 if len(weapons)>1 else 2, pool=pool)

    if fx and hit('法阵|阵法|剑阵|万剑|结阵|大阵|领域|法相|符文阵'):
        take('formation', '阵', 2)
        if hit('剑阵|万剑|符文'):
            take('sword_array', '剑阵', 2)
        if hit('法相'):
            take('manifestation')
        take('extension', pool=[r for r in rows if '法阵' in r.get('discipline', '')])
    if fx and hit('法术|大招|元素|水墨|冰封|雷法|烈焰|法相|特效|火系'):
        take('element', n=2, pool=[r for r in rows if r['group']=='element'
                                  and set(r['title']) & set(query) & set('剑刀枪拳链雷火冰风土')])
    cases = [r for r in rows if r['group']=='case']
    if weapons:
        cases = [r for r in cases if any(re.search(cue, r['title']) for _, cue in weapons)]
    if hit('拳肘|拳击|挥拳|只用拳') and not hit('腿|踢'):
        cases = [r for r in cases if not re.search('腿|踢', r['title'])]
    selected = take('case', n=2, pool=cases)
    links = {key for row in selected for key in row.get('related', [])}
    take('syntax', pool=[r for r in rows if r['id'] in links])
    cue = '群体结构' if hit('剑阵|群战|军阵|万剑') else ('打击反馈' if hit('命中|重击') else '运镜')
    if fixed:
        cue = '打击反馈'
    take('syntax', cue, pool=[r for r in rows if cue in r['title']])
    if hit('箭|弓|弩'):
        cue = '弹道'
    elif hit('法相|大阵|剑阵|万剑|规模|巨物'):
        cue = '规模'
    else:
        cue = '高速位移' if 'fast' in routes else '命中'
    if not fixed:
        take('camera', cue, pool=[r for r in rows if r['group']=='camera' and cue in r['title']])
        # A scene may contain changes of speed, height, contact and recovery.
        for trigger, target in (
                (BUTT + "|" + BRACE + "|" + CLASH, "聚焦命中"),
                ("跃|升空|巨刃|拔高", "展规模"),
                ("收枪|蓄势|聚力|凝出|蓄力", "蓄力/结印"),
                ("滑退|止退|收势|对望|收刀", "收束/灭世定场"),
                ("横扫|掠过|闪避|突刺", "跟高速位移")):
            if hit(trigger):
                take("camera", target, pool=[r for r in rows if r["group"] == "camera" and target in r["title"]])
    if 'finisher' in routes or hit('收束|结局|收势|收尾'):
        take('ending', '收束')
    take('curve', '攻防转换' if 'multi' in routes else '单挑')
    take('rhythm', '连击' if 'fast' in routes else '蓄力 爆发', 2)
    method('hui', '动线预规划|跨镜头连贯性' if 'multi' in routes or hit('固定机位|固定镜头') else '机位被动|运镜舒适度')
    if not fixed and hit('反击|横扫|贴身|突刺|迎击|快打|追击|下劈|冲刺'):
        method('hui', '追赶机位')
        method('hui', '机位被动')
    method('anime/principles', '三阶升级|唯一性' if 'finisher' in routes else '超载|容量上限|环境反馈|动画力学')
    choices = [('TA', not fixed and hit('一镜到底|长镜穿越')), ('TB', 'finisher' in routes or hit('高燃|升级')),
               ('TC', hit('拆条|分段生成|多段生成')), ('TD', 'multi' in routes or hit('攻防|连击|对打')),
               ('TE', exclusions and not fixed)]
    for key, enabled in choices:
        if enabled:
            take('template', key, pool=[r for r in rows if r['id']==key])
    if 'vfx' in routes or 'finisher' in routes or hit('命中|冲击帧|重击|碰撞|贯穿|破防|穿盾|反磕|横扫|撞|架住|对轰'):
        impact()
    return list(items.values())


def personal_notes(text):
    """Use only explicit local Markdown entries matching a full keyword."""
    folder = HOME / "notes"
    if not folder.is_dir() or folder.is_symlink():
        return []
    matches = []
    for file in sorted(folder.glob("*.md")):
        try:
            if file.is_symlink() or not file.is_file() or file.stat().st_size > 65536:
                continue
            lines = file.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeError):
            continue
        if len(lines) < 2 or not lines[0].startswith("# "):
            continue
        title = lines[0][2:].strip()
        tags = re.fullmatch(r"关键词[：:]\s*(.+)", lines[1])
        keywords = re.split(r"[、，,\s]+", tags[1]) if tags else [title]
        hits = {word.casefold() for word in keywords
                if len(word) >= 2 and word.casefold() in text.casefold()}
        body = "\n".join(lines[2 if tags else 1:]).strip()
        if title and hits and body:
            matches.append((len(hits), dict(title=title, excerpt=body[:420],
                                            sha256=sha256(body.encode()).hexdigest())))
    return [note for _, note in sorted(matches, key=lambda pair: -pair[0])[:3]]


def select(text, routes):
    if not use_bundle() and not (HOME/'index.json').exists():
        return dict(state='local-guides', items=[], note='所选知识库不可用，按创作指南原创并注明未调库')
    try:
        shared = "direction" in routes and "creative" not in routes and "impact_only" not in routes
        db = director_data() if shared and use_bundle() else data()
    except (OSError, ValueError):
        if use_bundle():
            return dict(state="local-guides", items=[], note="内置知识库校验失败，请检查安装完整性")
        return dict(state="local-guides", items=[], note="私有索引不可读，按原创方法工作，检查本地原件后重新 build")
    if not isinstance(db, dict) or not isinstance(db.get('rows'), list):
        return dict(state="local-guides", items=[], note="私有索引结构异常，请先核实原件并重新 build")
    if db.get('version') != 2:
        return dict(state='local-guides', items=[], note='旧索引未使用，可执行 fight_library.py rebuild 迁移')
    items = choose(db['rows'], text, routes, db.get('texts'))
    if use_bundle():
        digest = DIRECTOR_SHA256 if shared else BUNDLE_SHA256
    else:
        digest = fingerprint(HOME/'index.json')
    return dict(state='indexed', library=digest, items=[
        {**{k:v for k,v in row.items() if k!='text'}, 'chars':len(row['text']),
         'excerpt':row['text'][:420]} for row in items])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['build','rebuild','status','search','show','find'])
    ap.add_argument('value',nargs='?',default='')
    ap.add_argument('--group')
    ap.add_argument('--limit',type=int,default=6)
    ap.add_argument('--doc')
    ap.add_argument('--bundled', action='store_true', help='只读内置知识库，忽略本机索引')
    a=ap.parse_args()
    if a.bundled and a.action in ('build', 'rebuild'):
        ap.error('内置知识库只读，build 和 rebuild 仅用于个人库')
    if a.action=='build':
        if not a.value:
            ap.error("请指定四份原件目录")
        print(build(Path(a.value)))
        return
    if a.action == 'rebuild' and not (HOME/'index.json').is_file():
        ap.error('未安装个人库，无需为内置库执行 rebuild')
    if not (a.bundled or use_bundle() or (HOME/'index.json').is_file()):
        ap.error('未找到所选资料库，可用 --bundled 读取内置资料')
    try:
        if a.action == "show" and (a.bundled or use_bundle()) and (a.value or "").startswith(("dir-", "hui-")):
            db = director_data()
        else:
            db = bundled_data() if a.bundled else data()
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    if a.action=='rebuild':
        print(build(archive(db)))
        return
    if a.action=='status':
        if db.get('version')!=2:
            ap.error('旧索引，请先执行 rebuild')
        bundled = db.get('archive') == 'bundled'
        if not bundled and extract(archive(db)) != {k:v for k,v in db.items() if k!='archive'}:
            raise ValueError('索引与原件不一致')
        print('OK', 'bundled' if bundled else 'private', dict(db['stats']), len(db['texts']), 'documents')
    if a.action=='find':
        found=0
        for doc,lines in db['texts'].items():
            if a.doc and doc!=a.doc: continue
            for i,line in enumerate(lines,1):
                if a.value in line:
                    print(doc,i,line)
                    found+=1
                    if found>=a.limit: return
    if a.action=='search':
        for g in ([a.group] if a.group else db['stats']):
            for r in rank(db['rows'],a.value,g,a.limit):
                print(g,r['id'],r['title'],r['text'][:100])
    if a.action=='show':
        r=next((x for x in db['rows'] if x['id']==a.value),None)
        if not r and a.value and a.value.startswith("dir-"):
            r = section(db["texts"]["film"], a.value[4:])
        if not r: ap.error('unknown id')
        print(r['doc'],r['line'],r['text'])
        if r.get('related'):
            print('关联条目（show ID）')
            for linked in db['rows']:
                if linked['id'] in r['related']:
                    print(linked['id'],linked['title'])


if __name__=='__main__':
    main()
