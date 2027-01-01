"""Parse the local edition by section boundaries, not fixed excerpt lengths."""
import re


def sections(lines, start, stop, pattern, boundary=None):
    marks = [i for i in range(start, stop) if re.match(pattern, lines[i])
             or (boundary and re.match(boundary, lines[i]))] + [stop]
    for i, end in zip(marks, marks[1:]):
        if re.match(pattern, lines[i]):
            yield i, end


def move_sections(v, base, arrays, add):
    # The first pose may occupy the title paragraph. Some moves span a full scene.
    for i, end in sections(v, base, arrays, r'^【[^】]+】（.{1,9}）(?:起手式.*)?$', r'^(附录|拔刀术·)'):
        if '起手式' in v[i]+v[i+1] and '动作轨迹' in v[i+1]+v[i+2]:
            add('move', 'M'+str(i+1), 'film', i, end, v[i].split('起手式')[0])


def film_methods(lines, add, shared_only=False):
    """Index v12.13 by heading so Word and the Markdown chapters share the same IDs."""
    headings = [
        ("relations", "3.3.2 角色间情绪关系映射", "3.3.3 言行一致性"),
        ("gaze", "7.10 视线匹配", "7.11 角色动线"),
        ("blocking", "7.11 角色动线", "7.12 跨镜头"),
        ("continuity", "7.12 跨镜头", "模块八：声音设计"),
        ("comfort", "维度2：运镜舒适度", "维度3：节奏感知"),
    ]
    if not shared_only:
        headings.extend([
            ("camera-rule", "铁律7【运镜按剧情推理", "铁律8【"),
            ("recoil", "三、机位被动力驱动", "四、空间穿越式运镜"),
            ("act", "6.2.5 ACT战斗跟随运镜", "6.3 速度档位"),
        ])

    def locate(prefix, start=0):
        for i in range(start, len(lines)):
            if lines[i].startswith(prefix):
                return i
        raise ValueError("v12.13 缺少章节 " + prefix)

    for key, heading, following in headings:
        i = locate(heading)
        end = locate(following, i + 1)
        add("method", "film-" + key, "film", i, end, lines[i])
    if not shared_only:
        first = locate("0.6 六套剪辑节奏公式") + 5
        stop = locate("0.7 情绪六维", first)
        if stop - first != 6 * 4:
            raise ValueError("v12.13 剪辑节奏表结构变化")
        for i in range(first, stop, 4):
            add("rhythm", "R" + str(i+1), "film", i, i+4, lines[i])


def film_sections(v, add):
    def at(prefix, start=0):
        for i in range(start, len(v)):
            if v[i].startswith(prefix):
                return i
        raise ValueError('缺少章节 ' + prefix)

    base = at('附录一：招式库')
    arrays = at('附录·大型法阵', base)
    ext = at('附录·案例入库招式库', arrays)
    elements = at('附录A：', ext)
    syntax = at('附录B：', elements)
    endings = at('第三部分：7种标准收束', syntax)
    cameras = at('第四部分：运镜链', endings)
    curves = at('第六部分：节奏曲线', cameras)
    cases = at('附录：16案例核心句法索引', curves)
    appendix = at('附录C：', cases)
    spells = at('附录D：', appendix)
    avatar = at('第二部分：阵法加持', spells)

    def entry(group, i, end, title=None):
        return add(group, 'film-' + str(i+1), 'film', i, end, title or v[i])

    move_sections(v, base, arrays, add)
    for i, end in sections(v, arrays, at('视觉标准参考', arrays), r'^【.+】（', '^🔴'):
        entry('formation', i, end)
    groups = r'^[一二三四五六七]、'
    for start, stop in sections(v, ext, elements, groups):
        kind = v[start].split('、')[1].split('·案例')[0]
        for i, end in sections(v, start, stop, r'^【[^】]+】.*C[12][0-9]'):
            row = add('extension', 'X'+str(i+1), 'film', i, end, v[i])
            row['discipline'] = kind

    first = at('一、武器类五种', elements)
    for i, end in sections(v, first, at('三、使用规范', first), r'^\d+\. ', '^二、'):
        entry('element', i, end)
    for i, end in sections(v, syntax, endings, r'^[12]\.\d+ ', '^第二部分'):
        entry('syntax', i, end)
    for i, end in sections(v, endings, cameras, r'^S\d$'):
        entry('ending', i, end, v[i+1])
    for group, header, stop, width in [('camera', cameras, '4.2 ', 3), ('curve', curves, '6.2 ', 6)]:
        lo = at('代表案例' if group == 'camera' else '静默点', header)+1
        hi = at(stop, lo)
        if (hi-lo) % width:
            raise ValueError('表格结构变化 ' + group)
        for i in range(lo, hi, width):
            entry(group, i, i+width)
    for i, end in sections(v, cases, appendix, r'^C\d\d '):
        entry('syntax', i, end)
    for i in range(cases, appendix):
        if re.fullmatch(r'C\d\d', v[i]):
            add('case', v[i], 'film', i, i+3, v[i+1])

    # Link a named formation to its full choreography and camera example.
    table = {v[i]:i for i in range(spells, avatar) if re.fullmatch('[1-5]', v[i])}
    for i, end in sections(v, spells, avatar, r'^第\d段'):
        j = table[v[i][1]]
        row = entry('sword_array', i, end, v[j+1])
        row['text'] = '\n'.join(v[j+1:j+6]) + '\n' + row['text']
        row['summary_line'] = j+2
    entry('manifestation', avatar, len(v))
    for i, end in sections(v, syntax, cases, r'^5\.[234] ', '^第六部分'):
        entry('syntax', i, end)


def link_cases(rows):
    references = {}
    for row in rows:
        if row['group'] in ('extension', 'syntax', 'camera', 'ending'):
            for code in sorted(set(re.findall(r'C\d\d(?!\d)', row['text']))):
                references.setdefault(code, []).append(row['id'])
    for row in rows:
        if row['group'] == 'case':
            row['related'] = references.get(row['id'], [])


def markdown_sections(texts, add):
    for doc, lines in texts.items():
        if doc == 'film':
            continue
        if re.match(r'impact/f\d-', doc):
            for i, x in enumerate(lines):
                if x.startswith('|') and not re.match(r'^\|\s*(意象|:?-)', x):
                    key = doc.split('/')[1].split('-')[0].upper()+'-'+str(i+1)
                    add('impact', key, doc, i, i+1, x.split('|')[1].strip())
        elif doc == 'anime/templates':
            for i, end in sections(lines, 0, len(lines), r'^## 模板 [A-E]'):
                add('template', 'T'+lines[i][6], doc, i, end, lines[i][3:])
        elif not ('安装说明' in doc or doc.endswith('/SKILL')):
            for i, end in sections(lines, 0, len(lines), r'^#{1,5} '):
                title = lines[i].lstrip('# ')
                body = ''.join(lines[i+1:end]).strip()
                if body and not re.search('已废弃|已作废', title):
                    add('method', doc+'-'+str(i+1), doc, i, end, title)
