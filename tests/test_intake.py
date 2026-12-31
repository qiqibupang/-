"""Offline dialogue replay. Only short, non-identifying creative requests belong here."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(os.environ.get("ZSQ_ROOT", Path(__file__).resolve().parents[1] / "zsq"))
sys.path.insert(0, str(ROOT / "scripts"))
import acceptance
import capabilities
import impact_design
import intake
import preferences
import scene_studio
import workflow


def brief(request, context="", stage="board", **intent):
    data = dict(request=request, context=context, stage=stage, intent=intent, files=["body.txt"])
    if stage == "board":
        data.update(seconds=20, timelines=["body.txt"])
    return data


def ids(plan):
    return [item["id"] for item in plan["intake"]["questions"]]


class Replay(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        env = patch.dict(os.environ, ZSQ_STATE_DIR=temp.name)
        env.start()
        self.addCleanup(env.stop)

    def test_colloquial_questions(self):
        for phrase in ("你去找个敌方英雄对打吧", "做貂蝉的部分吧 一样4s登场16s打斗", "让他们打起来", "写一段打斗"):
            with self.subTest(phrase=phrase):
                p = workflow.plan(brief(phrase))
                self.assertEqual(ids(p), ["pace", "impact"])
                self.assertEqual(p["intake"]["selected"], {})
                self.assertNotIn("tempo", p["checks"])
                with self.assertRaisesRegex(ValueError, "grilling"):
                    workflow.snapshot(brief(phrase), p, self.dir)
                with self.assertRaisesRegex(ValueError, "未决"):
                    scene_studio.render(p, {})

    def test_real_context_fills_gaps(self):
        b = brief("太糟糕了 简直太糟糕了 你去找个敌方英雄对打吧",
                  "一对一人物展示PV。4秒登场加16秒紧凑快速交锋。第三人称右肩后视角一镜到底，只有机位有游戏感，"
                  "主角以优雅舞姿接招。元素法术有来由，沿用明显冲击帧与震撼终结技。")
        p = workflow.plan(b)
        self.assertFalse(ids(p))
        self.assertEqual(p["intake"]["selected"], dict(pace="fast", impact="strong", view="shoulder"))
        self.assertTrue({"fast", "fight", "game_camera", "finisher", "showcase"} <= set(p["routes"]))
        self.assertTrue({"tempo", "visible_impact"} <= p["checks"].keys())
        self.assertTrue(p["director"]["impact"]["policy"]["strong"])
        self.assertEqual(p["director"]["scene_plan"]["game_camera"]["profile"], "portrait")
        self.assertTrue(impact_design.verify(p["director"]["impact"], {}, "火星四溅"))
        self.assertEqual(acceptance.timing(b)["start"], 4)

    def test_only_photography(self):
        b = brief("我只要视角像游戏就行 其实这是人物pv做展示用的 不用什么移动都这么像游戏，你这打斗没有逻辑")
        p = workflow.plan(b)
        self.assertNotIn("view", ids(p))
        self.assertEqual(p["director"]["scene_plan"]["game_camera"]["profile"], "portrait")
        self.assertNotIn("fast", p["routes"])

    def test_fast_phrasings(self):
        for phrase in ["高速激烈对打", "高速对攻", "打斗要紧凑高速，元素特效和冲击帧要明显",
                       "给我一段高速激烈的打斗，要冲击帧", "交手不给对方喘息"]:
            with self.subTest(phrase=phrase):
                p = workflow.plan(brief(phrase))
                self.assertIn("tempo", p["checks"])
                self.assertNotIn("pace", ids(p))

    def test_host_semantics_no_literal_trigger(self):
        b = brief("上一版两边都像在排队，别等对面把气喘匀了", goals=["fight", "fast", "strong"],
                  objective="武器刚弹开，对面就抢回来，重音留清晰轮廓")
        p = workflow.plan(b)
        self.assertIn("tempo", p["checks"])
        self.assertTrue(p["director"]["impact"]["policy"]["strong"])
        self.assertNotIn("generate", p["routes"])
        self.assertFalse(ids(p))

    def test_answer_changes_obligations(self):
        b = brief("人物PV，写一段交手", answers=dict(pace="heavy", impact="natural", view="film", finish="close"))
        p = workflow.plan(b)
        self.assertFalse(ids(p))
        self.assertNotIn("fast", p["routes"])
        self.assertTrue({"natural", "pacing_choice", "view_choice"} <= p["checks"].keys())
        self.assertNotIn("game_camera", p["routes"])
        self.assertFalse(p["director"].get("impact", {}).get("required"))
        (self.dir/"body.txt").write_text("全程锁定肩后，双方交手。反相闪。", "utf8")
        self.assertEqual(len(acceptance.examine(b, p, p, self.dir)), 4)

    def test_smart_deep_direct(self):
        deep = brief("先问清楚，写一段对打")
        self.assertEqual(ids(workflow.plan(deep)), ["pace", "impact", "view", "opponent", "finish"])
        p = workflow.plan(brief("写一段对打，直接做"))
        self.assertFalse(ids(p))
        self.assertEqual(p["intake"]["sources"]["pace"], "delegated")
        self.assertNotIn("permission", p["checks"])
        self.assertFalse(preferences.location().exists())

    def test_memory_ranks_only_then_forget(self):
        preferences.update("pace", "heavy")
        preferences.update("impact", "natural")
        p = workflow.plan(brief("两人对打"))
        self.assertEqual(p["intake"]["questions"][0]["options"][0]["id"], "heavy")
        self.assertFalse(p["intake"]["selected"])
        p = workflow.plan(brief("两人对打，直接写"))
        self.assertEqual(p["intake"]["selected"], {"pace": "heavy", "impact": "natural"})
        p = workflow.plan(brief("高速激烈对打，冲击帧要明显"))
        self.assertEqual(p["intake"]["selected"], {"pace": "fast", "impact": "strong"})
        preferences.update("impact")
        self.assertEqual(preferences.read(), {"pace": "heavy"})
        for k, v in [("approval", "yes"), ("price", "8"), ("pace", "上传")]:
            with self.assertRaises(ValueError):
                preferences.update(k, v)
        self.assertEqual(preferences.read(), {"pace": "heavy"})

    def test_scope_and_negative_overrides(self):
        for r in ("只做文戏，不再打斗", "不要打斗，纯文戏", "这回只展示造型", "不做战斗，只要人物展示"):
            p = workflow.plan(brief(r, "第三人称游戏视角，高速激烈对打，冲击帧要明显"))
            self.assertFalse(set(p["routes"]) & {"fast", "fight", "game_camera", "creative"})
            self.assertFalse(ids(p))
        for r in ("两人慢速拆招，不用冲击帧", "只换主角，动作不变", "只加冲击帧", "只打一拳",
                  "对打，只守不攻", "我只要一招定胜负"):
            p = workflow.plan(brief(r, "上一场高速对攻"))
            self.assertNotIn("tempo", p["checks"])
            self.assertFalse(ids(p))
        p = workflow.plan(brief("不要游戏视角，写一段对打", "上一场第三人称游戏视角"))
        self.assertNotIn("game_camera", p["routes"])

    def test_stage_boundaries(self):
        for stage in ("technical", "review", "generate"):
            p = workflow.plan(brief("检查高速激烈对打，冲击帧和打戏张力", stage=stage))
            self.assertFalse(ids(p))
            self.assertNotIn("tempo", p["checks"])
            self.assertNotIn("creative", p["routes"])
            self.assertEqual("permission" in p["checks"], stage == "generate")
        self.assertNotIn("fight", workflow.plan(brief("人物对战海报", stage="design"))["routes"])

    def test_character_pv_has_independent_choices(self):
        b = brief("做貂蝉的战斗PV")
        self.assertEqual(ids(workflow.plan(b)), ["pace", "impact", "view", "finish"])
        b["intent"].update(answers=dict(pace="extreme", impact="comic", view="long", finish="element"),
                           requirements=["对手两把戟始终各在一手"])
        p = workflow.plan(b)
        self.assertFalse(ids(p))
        self.assertTrue({"fast", "finisher", "vfx"} <= set(p["routes"]))
        self.assertTrue({"need_1", "finish", "impact_style", "continuous_view", "coverage"} <= p["checks"].keys())
        self.assertTrue(p["director"]["impact"]["policy"]["no_black"])
        self.assertTrue(acceptance.timing(b)["extreme"])

    def test_ambiguous_reference_has_multiple_readings(self):
        b = brief("我要张辽那种感觉")
        self.assertEqual(ids(workflow.plan(b)), ["branch"])
        b["intent"]["choice"] = "eye"
        p = workflow.plan(b)
        self.assertIn("game_camera", p["routes"])
        self.assertNotIn("fast", p["routes"])
        b["intent"]["choice"] = "exchange"
        p = workflow.plan(b)
        self.assertIn("fast", p["routes"])
        self.assertNotIn("game_camera", p["routes"])
        self.assertEqual(ids(workflow.plan(brief("做貂蝉的部分吧"))), ["branch"])
        self.assertNotIn("branch", ids(workflow.plan(brief("做貂蝉的部分吧", "这场交手要高速激烈对打"))))

    def test_weak_feedback_and_review_do_not_start_generation(self):
        p = workflow.plan(brief("这版打得不够爽"))
        self.assertEqual(ids(p), ["pace", "impact", "opponent"])
        p = workflow.plan(brief("这版不够爽", "上一场是两人对打", answers=dict(opponent="overwhelmed")))
        self.assertIn("pressure", p["checks"])
        self.assertNotIn("fast", p["routes"])
        p = workflow.plan(brief("你自己看看什么问题", "打斗要有压迫感", "review"))
        self.assertIn("combat_review", p["routes"])
        self.assertNotIn("generate", p["routes"])
        self.assertFalse(ids(p))

    def test_stale_and_invalid_answers(self):
        for intent in [dict(answers={"impact":"strong"}), dict(goals=["generate"]),
                       dict(guides=["../../other.md"]), dict(answers={"pace":"append_budget"})]:
            with self.assertRaises(ValueError):
                workflow.plan(brief("打斗，不要冲击帧", **intent))
        old = brief("两人对打", answers={"pace":"heavy", "impact":"natural"})
        plan = workflow.plan(old)
        old["intent"]["answers"]["pace"] = "fast"
        with self.assertRaises(ValueError):
            workflow.restore(old, plan)
        with self.assertRaises(ValueError):
            workflow.snapshot(old, plan, self.dir)

    def test_noncombat_questions(self):
        self.assertIn("focus", ids(workflow.plan(brief("做个人物PV"))))
        self.assertFalse(ids(workflow.plan(brief("人物展示PV"))))
        self.assertIn("design", ids(workflow.plan(brief("画面不够好看", stage="design"))))
        p = workflow.plan(brief("画面不够好看", stage="design", answers={"design":"visual"}))
        self.assertIn("visual", p["routes"])
        self.assertIn("priority", p["checks"])
        self.assertIn("ad", ids(workflow.plan(brief("给这个广告想个开头"))))
        p = workflow.plan(brief("给这个广告想个开头", answers={"ad":"motion"}))
        self.assertIn("motion", p["routes"])
        self.assertNotIn("fight", p["routes"])

    def test_preserved_specialties_and_engine_scope(self):
        expected = {"ad-analysis", "ae", "ai-production", "ai-video", "art-direction", "bingchuan",
                    "design-review", "director", "fight", "jimeng", "motion-design", "openmontage"}
        self.assertTrue({"subskills/zsq-"+s+"/SKILL.md" for s in expected}
                        <= {row["guide"] for row in capabilities.search()})
        for name in ("engine", "unreal", "ue-implementation", "blender", "cocos", "vision-pass"):
            self.assertTrue((ROOT/"references"/(name+".md")).is_file())
        for name in ("sound", "models", "delivery", "shot-workflow", "playable-ad", "review-checklist"):
            self.assertTrue((ROOT/"subskills/zsq-ai-production/references"/(name+".md")).is_file())
        preferences.update("pace", "fast")
        b = brief("调整 Cocos 试玩摄像机", "旧素材是打斗人物PV", stage="task")
        b["extra"] = {"camera":dict(rule="检查引擎相机", guide="references/cocos.md")}
        p = workflow.plan(b)
        self.assertFalse(ids(p))
        self.assertFalse({"fight", "media", "creative"} & set(p["routes"]))
        self.assertIn("references/cocos.md", p["guides"])

    def test_numbered_hits_are_not_seven_effects(self):
        import impact_score
        text = "第一处冲击帧，枪箍撞刀。第二处冲击帧，压杆。第三处冲击帧，破甲。第四处冲击帧，挑枪。终击两帧，裂鼓。"
        errors = impact_score.inspect_accents({}, [{} for _ in range(7)], [], text)
        self.assertIn("正文标出的冲击帧与记录数量不一致", errors)
        self.assertNotIn("正文标出的冲击帧与记录数量不一致",
                         impact_score.inspect_accents({}, [{} for _ in range(5)], [], text))

    def test_index_live_and_complete(self):
        rows = capabilities.search()
        self.assertTrue(set(capabilities.ROUTES.values()) <= {item["route"] for item in rows})
        paths = {r["guide"] for r in rows}
        self.assertTrue({f.relative_to(ROOT).as_posix() for f in (ROOT/"subskills").rglob("*.md")} <= paths)
        fresh = self.dir/"subskills/zsq-new/references/topic.md"
        fresh.parent.mkdir(parents=True)
        fresh.write_text("# 霜花折射\n## 六角冰晶", "utf8")
        self.assertEqual(capabilities.search("霜花折射", self.dir)[0]["skill"], "zsq-new")
        fresh.write_text("# 漆面裂纹与描金\n", "utf8")
        self.assertFalse(capabilities.search("霜花折射", self.dir))

    def test_arbitrary_branch_binds_only_the_selected_guide(self):
        guide = "subskills/zsq-art-direction/SKILL.md"
        branch = dict(title="镜头先让人看到哪一点？", options=[
            dict(id="material", label="光从漆面滑到金边", guides=[guide], goals=["art"]),
            dict(id="cut", label="形状匹配进入下一景", goals=["transition"])])
        b = brief("开头再精致点", branch=branch)
        self.assertEqual(ids(workflow.plan(b)), ["branch"])
        b["intent"]["choice"] = "material"
        p = workflow.plan(b)
        self.assertIn("guide:"+guide, p["checks"])
        self.assertIn("art", p["routes"])
        self.assertNotIn("transition", p["routes"])
        b["intent"]["choice"] = "cut"
        p = workflow.plan(b)
        self.assertIn("transition", p["routes"])
        self.assertNotIn("guide:"+guide, p["checks"])
        b["intent"]["choice"] = "bogus"
        with self.assertRaises(ValueError):
            workflow.plan(b)

    def test_cadence_proves_content_and_coverage(self):
        b = brief("4秒登场16秒打斗，紧凑高速，不用冲击帧")
        p = workflow.plan(b)
        events, lines = [], []
        for i in range(32):
            event = dict(at=4+i*.5, attack=f"第{i+1}次挑枪", reply=f"第{i+1}次压腕")
            events.append(event)
            lines.append(event["attack"]+"，"+event["reply"]+"。")
        text = "0-4秒 亮相。\n4-20秒 "+"".join(lines)
        (self.dir/"body.txt").write_text(text, "utf8")
        record = workflow.snapshot(b, p, self.dir)
        self.assertEqual(record["tempo"], dict(start=4, end=20, events=[]))
        record["tempo"]["events"] = events
        self.assertFalse(acceptance.examine(b, p, record, self.dir))
        record["tempo"]["events"] = events[::4]
        self.assertIn("密度不足", str(acceptance.examine(b, p, record, self.dir)))
        record["tempo"] = dict(start=4, end=7, events=events[:6])
        self.assertIn("整段", str(acceptance.examine(b, p, record, self.dir)))
        for invalid in (events[:1]*3, [dict(events[0], at=2), events[1]],
                        [dict(events[0], reply="没有写进文稿"), events[1]], events[::-1]):
            with self.assertRaises(ValueError):
                acceptance.cadence(dict(start=0, end=20, events=invalid), text, 20)

    def test_check_rejects_fake_pass_and_glow(self):
        b = brief("高速激烈对打，冲击帧要明显")
        p = workflow.plan(b)
        (self.dir/"body.txt").write_text("0-20秒 两人各退一步，火星四溅。", "utf8")
        record = workflow.snapshot(b, p, self.dir)
        record["checks"]["fast"].update(status="pass", result="仅有约八次有效交锋，未达到高速高频对攻要求。")
        problems = str(workflow.verify(b, record, self.dir))
        for phrase in ("结论与通过状态矛盾", "tempo", "火星"):
            self.assertIn(phrase, problems)

    def test_cli_stops_before_production_and_resumes(self):
        b = brief("两人交手")
        def call(mode, filename):
            (self.dir/"brief.json").write_text(json.dumps(b), "utf8")
            return subprocess.run([sys.executable, "-B", "-X", "utf8", str(ROOT/"scripts/workflow.py"),
                                   mode, "brief.json", filename], cwd=self.dir, capture_output=True)
        self.assertEqual(call("intake","ask.json").returncode, 0)
        self.assertEqual(call("plan","pending.json").returncode, 3)
        b["intent"]["answers"] = dict(pace="fast", impact="strong")
        self.assertEqual(call("plan","ready.json").returncode, 0)
        ready = workflow.load(self.dir/"ready.json")
        self.assertFalse(ids(ready))
        self.assertIn("visible_impact", ready["checks"])
        self.assertIn("tempo", ready["checks"])


if __name__ == "__main__":
    unittest.main()
