"""Offline workflow regression tests with synthetic briefs only."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(os.environ.get("ZSQ_ROOT", Path(__file__).resolve().parents[1] / "zsq"))
sys.path.insert(0, str(ROOT / "scripts"))
import workflow as gate


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        # Isolate both in-process and CLI tests from a developer's optional archive.
        offline = self.dir / "absent"
        import fight_library
        for ctx in (patch.object(fight_library, "HOME", offline),
                    patch.dict(os.environ, ZSQ_FIGHT_LIBRARY=str(offline))):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.brief = dict(stage="board", request="完善武将出场分镜和提示词，悬浮挥手后持续对地面打击",
                          context="竖屏，长枪，角色原设，群战，暗黑风暴大招",
                          seconds=12, files=["分镜.md", "正向.txt"], timelines=["分镜.md", "正向.txt"])
        self.body = ("| 0–3.2 秒 | 蹬碎地面后撤拉开距离，仰拍跟升，双脚蹬地后升空，抬手蓄力 |\n| 3.2–5.3 秒 | 远景拉开，风暴展开成型 |\n"
                     "| 5.3–6.4 秒 | 手部特写，左手下令 |\n| 6.4–12 秒 | 俯拍，雷击盾阵，旗杆落下 |\n")
        for name in self.brief["files"]:
            self.write(name, self.body)
        self.record = gate.snapshot(self.brief, gate.plan(self.brief), self.dir)

    def write(self, name, body):
        (self.dir / name).write_text(body, encoding="utf-8")

    def complete(self):
        # Synthetic evidence tests structure, never judges creative quality.
        self.record["direction"] = dict(file="正向.txt", fallback="把手势、落雷和倒旗安排在相继三拍",
                                        moments=dict(cue="左手下令", response="雷击盾阵", result="旗杆落下"))
        self.record["direction"]["uses"] = [dict(id=r["id"], reason="按所选条目核对实际动作"+r["id"],quote="雷击盾阵") for r in self.record["creative"]["items"]]
        for key, item in self.record["checks"].items():
            quote = "左手下令" if key == "motion" else "双脚蹬地后升空"
            item.update(status="pass", file="正向.txt" if key.startswith("rule-") else "分镜.md", quote=quote, result="离线测试结论 " + key)

    def errors(self):
        return "\n".join(gate.verify(self.brief, self.record, self.dir))

    def test_machao_routes_and_nested_guides(self):
        self.assertTrue({"fight", "multi", "ability", "vertical", "visual", "motion", "vfx",
                         "finisher", "prompt", "combat_review", "role", "art"} <= set(self.record["routes"]))
        self.assertNotIn("generate", self.record["routes"])
        self.assertIn("subskills/zsq-ai-production/references/review-checklist.md", self.record["guides"])
        self.assertIn("subskills/zsq-fight/references/continuity-ledger.md", self.record["guides"])

    def test_valid_timing_does_not_replace_fight_review(self):
        self.complete()
        self.assertFalse(self.errors())
        for k in ("exchange", "axis", "impact", "force", "end_hit", "ledger"):
            del self.record["checks"][k]
            self.assertIn(k + ":", self.errors())

    def test_tampered_routes_and_rules(self):
        self.complete()
        self.record["routes"].remove("fight")
        self.record["checks"]["camera"]["rule"] = "读过即可"
        self.record["guides"].clear()
        for k in ("guides", "routes", "camera"):
            self.assertIn(k, self.errors())

    def test_empty_or_stale_evidence(self):
        self.record["checks"]["scope"]["status"] = "pass"
        self.assertIn("scope:", self.errors())
        self.complete()
        self.record["checks"]["scope"]["result"] = "已读取已读取"
        self.assertIn("scope:", self.errors())
        self.complete()
        self.write("分镜.md", self.body.replace("双脚蹬地", "双手举枪"))
        self.assertIn("原文", self.errors())

    def test_reused_finding_and_missing_output(self):
        self.complete()
        self.record["checks"]["scope"]["result"] = self.record["checks"]["audit"]["result"]
        self.assertIn("重复", self.errors())
        self.write("正向.txt", "")
        self.assertIn("正向.txt", self.errors())

    def test_unquoted_line_changed(self):
        self.complete()
        self.write("分镜.md", self.body.replace("风暴展开", "提前落雷"))
        self.assertIn("终稿已变", self.errors())
        self.record = gate.restore(self.brief, self.record)
        self.assertIn("终稿已变", self.errors())
        self.record = gate.snapshot(self.brief, self.record, self.dir)
        self.assertIn("force:", self.errors())

    def test_command_and_model_from_plain_request(self):
        self.brief.update(request="冰川 8 秒竖屏静音，武将正面跃起，挥手下令雷暴轰击盾阵，只给分镜",
                          seconds=8, context="")
        record = gate.plan(self.brief)
        self.assertTrue({"ability", "vfx", "bingchuan", "command", "multi"} <= set(record["routes"]))
        self.assertNotIn("generate", record["routes"])

    def test_replan_after_steering(self):
        self.complete()
        self.brief["request"] += "，去掉龙形"
        self.assertIn("brief_sha256", self.errors())

    def test_timing(self):
        for body in ("0-3s\n4-12s", "0-5秒\n4-12秒", "0-0s\n0-12s", "0-13s", "0-11s", "无时间"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                gate.timeline(body, 12)
        self.assertEqual(gate.timeline("【0–6.5秒｜起势】\n【6.5–12秒｜余波】", 12)[1], (6.5, 12))

    def test_different_cuts(self):
        self.complete()
        self.write("正向.txt", self.body.replace("3.2", "3.1"))
        self.assertIn("切点", self.errors())

    def test_followup_and_technical_stage(self):
        for stage, expected in [("prompt", True), ("technical", False)]:
            routes = gate.plan(dict(files=["结果.txt"], request="再猛一点" if expected else "只改名", stage=stage,
                                    context="已定持枪群战，冰封清场，竖屏"))["routes"]
            for key in ("fight", "ability", "multi", "vfx", "vertical"):
                self.assertEqual(key in routes, expected)

    def test_static_design_and_fast_fight(self):
        static = gate.plan(dict(files=["正文.txt"], request="持枪角色设定图，战斗造型", stage="design"))
        self.assertNotIn("fight", static["routes"])
        action = gate.plan(dict(files=["正文.txt"], request="可灵4.5 双刀对长枪，极限快打", stage="prompt"))
        self.assertTrue({"fight", "fast", "kling45", "ability"} <= set(action["routes"]))

    def test_documented_example_and_extra(self):
        doc = (ROOT / "references/workflow.md").read_text(encoding="utf-8")
        brief = json.loads(re.search(r"\x60{3}json\n(.*?)\n\x60{3}", doc, re.S)[1])
        self.assertIn("command", gate.plan(brief)["checks"])
        brief["extra"]["scope"] = brief["extra"]["command"]
        with self.assertRaises(ValueError):
            gate.plan(brief)

    def test_bad_plan(self):
        for patch in ({"stage": "wrong"}, {"seconds": True}, {"features": ["typo"]}, {"timelines": []},
                      {"extra": {"extra": dict(guide="../not-here.md", rule="新增")}}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                gate.plan({**self.brief, **patch})

    def test_all_evidence_same(self):
        self.complete()
        for row in self.record["checks"].values():
            row.update(file="正向.txt",quote="双脚蹬地后升空")
        self.assertIn("同一处", self.errors())

    def test_restore_never_approves_missing_work(self):
        self.complete()
        self.record["checks"].pop("force")
        self.record["routes"].remove("fight")
        self.record = gate.restore(self.brief, self.record)
        self.assertIn("fight", self.record["routes"])
        self.assertIn("force:", self.errors())
        self.assertIn("audit:", self.errors())
        self.assertNotIn("camera:", self.errors())
        with self.assertRaises(ValueError):
            gate.restore({**self.brief, "context": "改版"}, self.record)

    def test_prompt_only_and_ability(self):
        routes = gate.plan(dict(files=["正文.txt"], request="武将起跳挥手，雷暴轰击盾阵，只给提示词，不要分镜", stage="prompt"))["routes"]
        self.assertTrue({"ability", "fight", "vfx"} <= set(routes))
        self.assertFalse({"board", "generate"} & set(routes))

    def test_cli_exit_codes_and_no_overwrite(self):
        def run(mode, *args):
            return subprocess.run([sys.executable, "-B", "-X", "utf8", gate.__file__, mode,
                                   "brief.json", "run.json", *args], cwd=self.dir, capture_output=True).returncode
        self.write("brief.json", json.dumps(self.brief))
        self.assertEqual(run("plan"), 0)
        self.assertEqual(run("check"), 2)
        self.assertEqual(run("snapshot", "--out", "review.json"), 0)
        (self.dir / "review.json").replace(self.dir / "run.json")
        self.assertEqual(run("check"), 1)
        self.assertEqual(run("restore", "--out", "new.json"), 0)
        self.complete()
        self.write("run.json", json.dumps(self.record))
        self.assertEqual(run("plan"), 2)
        self.assertEqual(run("check"), 0)
        self.write("run.json", '{"checks":{}, "checks":{}}')
        self.assertEqual(run("check"), 2)
