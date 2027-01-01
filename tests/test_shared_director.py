"""Run public planning and review against representative briefs without remote services."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(os.environ.get("ZSQ_ROOT", Path(__file__).resolve().parents[1] / "zsq"))
sys.path.insert(0, str(ROOT / "scripts"))
import fight_library as library
import fight_review
from scene_direction import inspect_shots
import workflow


class SharedDirectorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        home = self.root / "private"
        ctx = patch.multiple(library, DEFAULT_HOME=home, HOME=home)
        ctx.start()
        self.addCleanup(ctx.stop)

    def plan(self, request, stage="prompt", **kwargs):
        self.brief = dict(request=request, stage=stage, files=["body.md"], **kwargs)
        return workflow.plan(self.brief)

    def test_common_sources_are_scoped_and_retrievable(self):
        examples = [
            ("人物展示 PV，剑客手持长枪，非战斗运镜", "showcase", "dir-identity"),
            ("父子目光交错的文戏，短暂对话", "performance", "dir-acting"),
            ("雨滴与车灯之间的剧情转场", "transition", "dir-match"),
            ("一镜到底穿过回廊的空镜运镜", "camera", "dir-path"),
        ]
        with patch.object(library, "bundled_data", side_effect=AssertionError("不应建立战斗索引")), \
                patch.object(library, "personal_notes", side_effect=AssertionError("不应读取武打心得")):
            for request, mode, source in examples:
                with self.subTest(request=request):
                    plan = self.plan(request)
                    spec = plan["director"]
                    self.assertEqual(spec["mode"], mode)
                    self.assertIn("staging", spec)
                    self.assertIn("subskills/zsq-director/SKILL.md", plan["guides"])
                    self.assertFalse(any("zsq-fight" in guide for guide in plan["guides"]))
                    self.assertFalse(set(plan["routes"]) & {"fight", "multi", "variation", "creative"})
                    self.assertNotIn("impact", spec)
                    self.assertEqual(spec["sources"]["library"], library.DIRECTOR_SHA256)
                    items = spec["sources"]["items"]
                    self.assertEqual({x["doc"] for x in items}, {"film"})
                    self.assertEqual({x["group"] for x in items}, {"method","rule","section"})
                    self.assertEqual({x["id"] for x in items if x["group"]=="rule"}, {"rule-15"})
                    self.assertIn(source, [x["id"] for x in items])

    def test_new_scope_overrides_old_action(self):
        plan = self.plan("这次改成角色展示，不要打斗", context="原先双刀高速互砍，最后大招清场")
        self.assertEqual(plan["director"]["mode"], "showcase")
        self.assertTrue({"showcase", "role", "motion"} <= set(plan["routes"]))
        self.assertFalse({"fight", "fast", "finisher", "impact_only"} & set(plan["routes"]))

    def test_script_has_no_camera_or_impact_requirements(self):
        plan = self.plan("两人对话，姐姐假装不认识他", "script")
        spec = plan["director"]
        self.assertEqual(spec["mode"], "subtext")
        self.assertNotIn("scene_plan", spec)
        self.assertNotIn("dir-scale", str(spec["sources"]))
        self.assertNotIn("camera", plan["checks"])

    def test_mixed_scene_preserves_quiet_shots(self):
        plan = self.plan("文转武，一镜到底", context="0-2s 两人低声对话\n2-4s 两人互砍\n4-6s 沉默",
                         timelines=["body.md"], seconds=6)
        self.assertTrue({"direction", "performance", "creative", "fight"} <= set(plan["routes"]))
        scene = plan["director"]["scene_plan"]
        self.assertTrue(scene["continuous"])
        first, fight, last = scene["shots"]
        for shot in [first, last]:
            self.assertEqual(shot["camera"]["priority"], "人物反应")
            self.assertEqual(shot["contacts"], [])
            self.assertEqual(shot["camera_ids"], [])
        self.assertIn("互砍", fight["actions"])
        self.assertIn("dir-axis", [x["id"] for x in plan["creative"]["items"]])
        self.assertIn("fight", self.plan("文转武")["routes"])

    def test_camera_rules_apply_to_noncombat_board(self):
        plan = self.plan("角色展示，固定机位", "board", seconds=5,
                         context="0-2s 人物展示\n2-5s 角色停步", timelines=["body.md"])
        scene = plan["director"]["scene_plan"]
        self.assertTrue(scene["fixed"])
        self.assertEqual([x["span"] for x in scene["shots"]], [[0, 2], [2, 5]])
        issues = inspect_shots(scene, "0-2s 镜头推进\n2-5s 硬切特写")
        self.assertIn("违反固定机位", str(issues))
        self.assertIn("连续视点被切断", str(issues))
        self.assertFalse(inspect_shots(scene, "0-2s 固定机位，人物入画\n2-5s 镜头不动，人物停步"))
        with self.assertRaisesRegex(ValueError, "不一致"):
            self.plan("空镜运镜", "board", seconds=3, context="0-4s 城门", timelines=["body.md"])
        scene = self.plan("空镜环绕拍，禁止切镜")["director"]["scene_plan"]
        self.assertTrue(scene["continuous"])
        self.assertFalse(scene["fixed"])
        self.assertIn("背景视差", scene["shots"][0]["camera"]["movement"])

    def test_review_checks_actual_showcase(self):
        plan = self.plan("人物展示 PV")
        body = "铜铃先露出。她按住铃舌侧身。她停在廊下。"
        (self.root/"body.md").write_text(body, encoding="utf8")
        record = workflow.snapshot(self.brief, plan, self.root)
        evidence = record["direction"]
        self.assertEqual(list(evidence["moments"]), ["signature", "reveal", "hold"])
        evidence["moments"].update(signature="铜铃先露出", reveal="按住铃舌", hold="停在廊下")
        evidence["uses"] = [dict(id="dir-identity", quote="铜铃先露出", reason="沿用原设铜铃让观众先认出她")]
        self.assertFalse(fight_review.inspect(self.brief, plan, record, self.root))
        evidence["moments"]["hold"] = "举剑击中"
        self.assertIn("moments.hold", str(fight_review.inspect(self.brief, plan, record, self.root)))

    def test_skip_unrelated_and_locked_tasks(self):
        for req, stage in [("只改运镜，原动作不变", "prompt"), ("UI 按钮转场", "prompt"),
                           ("角色展示海报", "prompt"), ("人物展示 PV", "review"),
                           ("角色登场", "generate"), ("角色展示视频", "technical")]:
            self.assertNotIn("director", self.plan(req, stage), req)
        self.assertEqual(self.plan("只给这段双刀打斗加冲击帧")["director"]["mode"], "impact_only")
        with self.assertRaises(ValueError):
            self.plan("审片", "review", features=["direction"])

    def test_private_library_unavailable_still_provides_blocking(self):
        with patch.object(library, "HOME", self.root/"missing"):
            spec = self.plan("人物登场后匹配剪辑转场")["director"]
            self.assertEqual(spec["sources"]["state"], "indexed")
            self.assertEqual(len(spec["staging"]["handoff"]), 2)
            self.assertNotIn("impact", spec)
