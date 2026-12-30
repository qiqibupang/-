"""Synthetic offline regression tests. No personal material or service calls."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(os.environ.get("ZSQ_ROOT", Path(__file__).resolve().parents[1] / "zsq"))
sys.path.insert(0, str(ROOT / "scripts"))
import fight_library as library
import workflow
from impact_design import design
from scene_direction import inspect_shots
from scene_studio import render, template, validate_delivery

STORY = """0–2秒 短棍横扫，对手后仰闪避。
2–4秒 棍端反磕护腕，长枪横架。
4–6秒 双方滑退，各自站稳后对望。"""
DRAFT = """0–2秒 近景，短棍横扫，守方后仰。
2–4秒 过肩，棍端撞上护腕。长枪架住短棍。
4–6秒 平视，两人滑退，相隔半丈对望。"""


class SceneTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        ctx = patch.object(library, "HOME", self.root / "library")
        ctx.start()
        self.addCleanup(ctx.stop)
        self.brief = dict(request="两人长枪与短棍的近身交锋，按剧本写提示词", context=STORY,
                          stage="prompt", seconds=6, files=["out.txt"], timelines=["out.txt"])
        self.plan = workflow.plan(self.brief)
        self.scene = self.plan["director"]["scene_plan"]

    def test_source_changes_a_camera_not_the_outcome(self):
        library.HOME.mkdir()
        rows = [dict(id="test", title="机位被动", group="method", doc="hui", text="接触后反震")]
        (library.HOME/"index.json").write_text(json.dumps(dict(version=2, rows=rows)), encoding="utf8")
        other = workflow.plan(self.brief)["director"]["scene_plan"]
        self.assertEqual(other["shots"][1]["camera_ids"], ["test"])
        self.assertNotEqual(other["shots"][1]["camera"]["movement"], self.scene["shots"][1]["camera"]["movement"])
        self.assertEqual(other["shots"][1]["actions"], self.scene["shots"][1]["actions"])

    def test_distinct_tempos(self):
        shots = self.scene["shots"]
        self.assertEqual([s["camera"]["priority"] for s in shots], ["险距", "短端撞击", "收势"])
        self.assertEqual(len(set(x["camera"]["timing"] for x in shots)), 3)

    def test_story_routes_without_hand_labels(self):
        p = workflow.plan(dict(self.brief, request="按场面写提示词",
                               context="火龙与巨刃正撞，气浪向外扩散"))
        self.assertEqual(p["director"]["mode"], "duel_cast")

    def test_specific_contacts(self):
        pairs = [("枪尾反磕护甲", "钝击"), ("盾牌架住", "架压"), ("矛杆横扫", "横切"),
                 ("长枪直刺", "切割穿刺"), ("气浪横扫栈道", "能量场")]
        for text, shape in pairs:
            self.assertEqual(design(text, ["fight"])["beats"][0]["family"], shape)
        for sep in ("", "，", "、", "：", ", "):
            hits = design("最后一击" + sep + "冰龙与雷刃正撞", ["fight"])["beats"]
            self.assertEqual([(x["family"], x["level"]) for x in hits], [("能量场", 5)])

    def test_contact_surface_before_weapon_class(self):
        rows = [dict(group="impact", title=n, id=n, text=n, doc="fixture") for n in
                ("棍端撞点", "两个菱形对冲", "枪阵齐刺", "枪杆压桥", "枪阵交错网")]
        hit = "长枪交锋，枪尾反磕护甲，横枪架住，火龙与冰刃正撞"
        items = library.choose(rows, hit, ["fight", "vfx"])
        self.assertEqual({r["title"] for r in items}, {"棍端撞点", "两个菱形对冲", "枪杆压桥"})
        self.assertFalse(library.choose(rows, hit+"，禁用特效", ["fight", "vfx"]))

    def test_camera_and_ending_deletions(self):
        self.assertFalse(inspect_shots(self.scene, DRAFT))
        for delete in ["近景", "过肩", "平视", "后仰", "棍端撞上护腕", "滑退", "对望"]:
            with self.subTest(delete=delete):
                self.assertTrue(inspect_shots(self.scene, DRAFT.replace(delete, "")))
        self.assertTrue(inspect_shots(self.scene, DRAFT.replace("2–4", "2–5")))

    def test_fixed_is_not_a_missing_camera(self):
        scene = workflow.plan(dict(self.brief, request="固定机位拍长枪打斗"))["director"]["scene_plan"]
        self.assertTrue(scene["fixed"])
        self.assertFalse(inspect_shots(scene, DRAFT.replace("近景", "")))
        self.assertTrue(inspect_shots(scene, DRAFT.replace("近景", "甩镜")))
        self.assertTrue(all("固定机位" in s["camera"]["movement"] for s in scene["shots"]))

    def test_no_misrepresentation_without_originals(self):
        with self.assertRaisesRegex(ValueError, "本机原件"):
            workflow.plan(dict(self.brief, approach="external"))
        self.assertEqual(self.plan["creative"]["state"], "local-guides")

    def test_independent_path_never_runs_fusion(self):
        db = dict(sources={k:"example" for k in library.FILES})
        with patch.object(library, "data", return_value=db), patch.object(library, "archive", return_value=self.root), \
             patch.object(library, "select", side_effect=AssertionError), patch("directing.compose", side_effect=AssertionError):
            p = workflow.plan(dict(self.brief, approach="external"))
            self.assertNotIn("director", p)
            self.assertEqual(len(p["creative"]["originals"]), 4)
            self.assertNotIn("variation", p["routes"])

    def test_render_and_compare(self):
        path = self.root / "second.txt"
        path.write_text(DRAFT, encoding="utf8")
        data = template(self.plan, path)
        data["external_file"] = path.name
        for i, row in enumerate(data["shots"]):
            row["internal"] = dict(opening="窄巷", camera="侧面全景", action="棍端撞上护腕",
                                    accent="手腕震动", result="长枪架住", handoff="护腕移出")
            row["reason"] = ["近距离保留棍尖的危险距离", "让两个握点同时进入画面", "保留停止与重新对望的全过程"][i]
            row["take"] = ("external", "blend", "zsq")[i]
        data["shots"][1].update(prose="过肩看短棍，棍端撞上护腕，手腕震动。长枪架住。",
                                from_zsq="手腕震动", from_external="棍端撞上护腕")
        data["shots"][2]["prose"] = "侧面全景，两人滑退，对望。"
        text = render(self.plan, data, path)
        self.assertNotIn("人物动作｜", text)
        self.assertIn("守方后仰", text)
        self.assertNotIn("全过程", text)
        (self.root/"draft.json").write_text(json.dumps(data), encoding="utf8")
        (self.root/"out.txt").write_text(text, encoding="utf8")
        brief = dict(self.brief, studio="draft.json", files=["draft.json", path.name, "out.txt"])
        self.assertFalse(validate_delivery(brief, self.plan, self.root))
        (self.root/"out.txt").write_text(text+"变动", encoding="utf8")
        self.assertTrue(validate_delivery(brief, self.plan, self.root))
        path.write_text("被篡改", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "独立稿"):
            render(self.plan, data, path)

    def test_repeat_flat_camera_and_omitted_shift(self):
        timeline = ("0–2秒 后仰躲开，刀锋掠过，削断树枝。\n"
                    "2–4秒 刀客踏出沙坑，拧身收枪。\n"
                    "4–6秒 两人滑退，以刀撑地止退，隔着沙坑相望。")
        scene = workflow.plan(dict(self.brief, context=timeline))["director"]["scene_plan"]
        good = ("0–2秒 贴地追拍，后仰躲开，削断树枝。\n"
                "2–4秒 手部特写，踏出沙坑拧身收枪。\n"
                "4–6秒 侧面全景，两人滑退以刀撑地，隔坑相望。")
        self.assertFalse(inspect_shots(scene, good))
        for phrase in ["踏出沙坑", "以刀撑地", "隔坑相望", "手部特写"]:
            self.assertTrue(inspect_shots(scene, good.replace(phrase, "")))
        flat = good
        for phrase in ["贴地追拍", "手部特写", "侧面全景"]:
            flat = flat.replace(phrase, "同一全景平拍。")
        self.assertTrue(inspect_shots(scene, flat))

    def test_missing_timeline_and_silent_fallback(self):
        with self.assertRaisesRegex(ValueError, "timelines"):
            workflow.plan(dict(request=self.brief["request"], context=STORY, stage="prompt", files=["a"]))
        with self.assertRaisesRegex(ValueError, "原件"):
            workflow.plan(dict(self.brief, request="只用原版外部 Skill 独立写打斗"))
        with self.assertRaisesRegex(ValueError, "创作"):
            workflow.plan(dict(self.brief, request="原位换角", approach="external"))

    def test_untimed_script_does_not_force_camera(self):
        p = workflow.plan(dict(request="写两人短棍交手的剧情", stage="script", files=["a"]))
        self.assertIsNone(p["director"]["scene_plan"]["shots"][0]["span"])
        self.assertNotIn("generate", p["routes"])
