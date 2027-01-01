"""Offline tests with miniature invented examples. No private files required."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(os.environ.get('ZSQ_ROOT', Path(__file__).resolve().parents[1] / 'zsq'))
sys.path.insert(0, str(ROOT / 'scripts'))
import fight_library as library
from fight_sources import move_sections, link_cases


def sample(group, title, body='', doc='film', **extra):
    return dict(id=title, group=group, doc=doc, line=1, end=1, title=title, text=title+body, **extra)


class SourceTests(unittest.TestCase):
    def test_moves_until_next_heading(self):
        lines = ['【刀招甲】（普通）起手式：蓄势', '动作轨迹：转', '肩沉', '抬腕',
                 '【剑招乙】（连段）', '起手式：下沉', '动作轨迹：回旋', '虚晃', '玄幻版',
                 '转向', '分流', '重新合拢', '附录·第三节', '其他']
        rows = []
        move_sections(lines, 0, len(lines), lambda g,k,d,i,end,name: rows.append((name,lines[i:end])))
        self.assertEqual(rows[0][0], '【刀招甲】（普通）')
        self.assertEqual(rows[1][1][-1], '重新合拢')
        self.assertEqual(len(rows[1][1]), 8)

    def test_case_reaches_multiple_sources(self):
        rows = [sample('case', 'C12'), sample('syntax','先攻', 'C12'),
                sample('camera','追随', 'C12 C12'), sample('ending', '留白','C11')]
        link_cases(rows)
        self.assertEqual(rows[0]['related'], ['先攻','追随'])

    def test_compatible_moves_only(self):
        rows = [sample('move', '双刀突击'), sample('move', '单剑格挡'),
                sample('extension','上挑连段','长枪',discipline='枪法'),
                sample('impact','箭头穿盾'),sample('impact','枪弹击发')]
        combo = library.choose(rows, '双刀对长枪，旋身上挑', ['multi'])
        self.assertEqual({r['title'] for r in combo}, {'双刀突击','上挑连段'})
        arrow = library.choose(rows, '弓箭手拉弓，箭头穿盾命中', ['multi'])
        self.assertEqual([r['title'] for r in arrow], ['箭头穿盾'])
        self.assertEqual(library.choose(rows, '徒手快打，不要特效', ['fast','vfx']), [])

    def test_exclude_and_specialized_routes(self):
        rows = [sample('method', '情绪关系映射', doc='film'), sample('impact','刀刃裂纹'),
                sample('move','双刀出鞘'),sample('move','双刀龙影'),sample('template','TD')]
        local = library.choose(rows, '只加双刀冲击帧', ['impact_only','multi'])
        self.assertEqual([r['group'] for r in local], ['impact'])
        drama = library.choose(rows, '两人交谈，双刀在桌上', ['performance'])
        self.assertEqual([r['group'] for r in drama], ['method'])
        self.assertEqual([r['title'] for r in library.choose(rows,'双刀出鞘，不要龙形',[])], ['双刀出鞘'])

    def test_formations_and_manifestation(self):
        rows = [sample('formation','防御大阵'),sample('sword_array','滚动剑阵'),
                sample('manifestation','法相分段'), sample('move','剑劈')]
        self.assertEqual({x['group'] for x in library.choose(rows,'剑阵结阵，法相显现',[])},
                         {'formation','sword_array','manifestation'})

    def test_legacy_index_preserved(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(library,'HOME',Path(directory)):
            self.assertEqual(library.select('长枪',[])['state'],'indexed')
            path = Path(directory)/'index.json'
            data = dict(rows=[],archive='../wrong',sources={})
            path.write_text(json.dumps(data),encoding='utf8')
            self.assertEqual(library.select('长枪',[])['library'],library.BUNDLE_SHA256)
            with self.assertRaises(ValueError):
                library.archive(data)
            self.assertEqual(json.loads(path.read_text(encoding='utf8')),data)
