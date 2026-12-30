"""Offline scene tests for visual choices and evidence order. No local archive needed."""
from pathlib import Path
import os
import sys
import unittest

ROOT = Path(os.environ.get("ZSQ_ROOT", Path(__file__).resolve().parents[1] / "zsq"))
sys.path.insert(0, str(ROOT / "scripts"))
from impact_design import design, verify


class ImpactTests(unittest.TestCase):
    def test_equipment(self):
        cases = {"轻拳": "拳脚", "双刀": "刀", "软剑": "剑", "长弓": "弓弩",
                 "长枪": "长兵", "法术": "法术", "飞刀": "暗器", "重锤": "重械",
                 "步枪": "现代武器", "诅咒": "咒术", "异能": "异能", "剑阵": "阵法", "领域": "领域"}
        for word, tool in cases.items():
            with self.subTest(word=word):
                first = design(word + "命中", ["fight"])["beats"][0]
                self.assertEqual(first["tool"], tool)
                self.assertTrue(first["anchor"])

    def test_geometry_depends_on_action(self):
        cases = {"冰枪砸碎石板": "爆碎", "火箭穿盾": "切割穿刺", "两股法术对轰": "能量场",
                 "领域封锁": "封锁生长", "空间折叠": "异变", "法相显形": "显形", "水面结冰": "元素"}
        for action, family in cases.items():
            with self.subTest(action=action):
                b = design(action + "冲击帧", ["fight"])["beats"][0]
                self.assertEqual(b["family"], family)
        thrust, sweep = design("长枪直刺，再用枪尾横扫", ["fight"])["beats"]
        self.assertNotEqual(thrust["geometry"], sweep["geometry"])

    def test_weight_and_style(self):
        a = design("水墨动画，冰枪轻挡、重击、破防、终击", ["fight"])
        b = design("电影写实，冰枪轻挡、重击、破防、终击", ["fight"])
        self.assertEqual([x["level"] for x in a["beats"]], [1, 3, 4, 5])
        self.assertNotEqual(a["style"], b["style"])
        self.assertNotEqual(a["palette"], b["palette"])
        self.assertFalse(a["required"])
        self.assertEqual(verify(a, {}, "已有正文"), [])

    def test_scope(self):
        for denied in ("禁用冲击帧", "无特效", "去掉命中帧", "不要任何特效", "只换人"):
            self.assertEqual(design(denied + "\n双人重击命中", ["fight"]), {})
        for stage in ("design", "technical", "generate", "review"):
            self.assertEqual(design("只加冲击帧", [stage]), {})
        self.assertFalse(design("加强重击\n旧稿用了冲击帧", ["fight"])["required"])

    def test_order_and_local_edit(self):
        spec = design("只加命中帧\n弩箭穿盾", ["impact_only"])
        self.assertTrue(spec["locked"])
        self.assertEqual(spec["beats"][0]["tool"], "弓弩")
        body = "箭簇入木，切出一线暗口，木刺向后飞。"
        item = dict(hit="箭簇入木", look="一线暗口", after="木刺向后飞")
        self.assertEqual(verify(spec, dict(impacts=[item]), body), [])
        for bad in ([], [item, item], [None], [{**item, "look": "木刺"}], [{**item, "hit": "火星"}]):
            self.assertTrue(verify(spec, dict(impacts=bad), body))
        self.assertTrue(verify(spec, {}, body))
