"""Behavioural tests for movement, contact semantics, and authored impact frames."""
import copy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(os.environ.get("ZSQ_ROOT", Path(__file__).resolve().parents[1] / "zsq"))
sys.path.insert(0, str(ROOT / "scripts"))
import fight_library as lib
import workflow
from impact_design import contacts, design, verify
from scene_direction import inspect_shots
from scene_studio import template


BRIEF = dict(request="平地，第三人称游戏战斗，一镜到底。面对追兵边后退边打，敌人主动追击，"
                     "四处高反差冲击帧，不要黑屏。", stage="prompt", seconds=10,
             files=["take.txt"], timelines=["take.txt"],
             context="""0–3秒 弓手面敌退射，追兵冲刺，重箭震开右戟。
3–5秒 弓手斜退，锁链收腰截住前冲，敌将撬开锁链。
5–8秒 弓手继续倒退连射，敌将再冲锋，破防击退。
8–10秒 金刚落掌压垮双戟，弓手收势。""")

TAKE = """同一片平地，镜头从弓手右后跟着腰胯后退，始终背对镜头、正对追兵。高反差靛蓝、亮金和纯白硬边色块，下一帧回彩。
0–3秒 弓手退步连射，身后跟拍，砖缝向远处移动。追兵冲刺，挥戟拨箭，重箭掀开右戟，冲击帧①靛蓝底纯白木刻，白色斜楔上挑占右侧三分之一，卡肉2帧，向上震2像素。回彩，右臂弹起。
3–5秒 弓手继续斜退，追兵顶着箭雨抢进。金链锁腰，冲击帧②靛蓝底纯白木刻，半屏金链向心收紧成白扣，卡肉3帧，后震4像素。回彩，腰甲猛停，追兵用力撬开锁链。
5–8秒 弓手再退两步，敌将斜冲，双戟硬架。重箭撞凹胸甲，冲击帧③靛蓝底纯白木刻，白色裂纹撕开半屏金甲，卡肉6帧，后震6像素。回彩，双脚倒滑。
8–10秒 弓手收势，金刚巨掌压垮双戟，终结冲击帧④靛蓝底纯白木刻，全画面金色掌纹下压，卡肉8帧，下震8像素。回彩，双膝砸地，肩后镜头回稳。"""

MARKS = [dict(hit=h, look=l, after=a) for h, l, a in [
    ("重箭掀开右戟", "白色斜楔上挑", "右臂弹起"),
    ("金链锁腰", "金链向心收紧成白扣", "腰甲猛停"),
    ("重箭撞凹胸甲", "白色裂纹撕开半屏金甲", "双脚倒滑"),
    ("巨掌压垮双戟", "金色掌纹下压", "双膝砸地")]]


class Semantics(unittest.TestCase):
    def test_motion_is_not_a_stab(self):
        for cue in ["持戟冲刺", "最后一次冲刺", "朝前突进", "举枪冲刺", "长枪刺空", "挥剑落空"]:
            with self.subTest(cue=cue):
                self.assertEqual(contacts(cue), [])
        self.assertEqual(len(contacts("枪手冲刺后直刺盾面")), 1)

    def test_force_does_not_come_from_target(self):
        for cue, tool, family in [
            ("锁链锁住对手", "软兵", "封锁生长"), ("腰间最后一环咬死", "软兵", "封锁生长"),
            ("锁链收腰截住前冲", "软兵", "封锁生长"), ("金锋撞凹护心甲", "飞锋", "爆碎"),
            ("巨掌压垮戟架", "拳脚", "爆碎"), ("金刚落掌压垮双戟", "拳脚", "爆碎"),
            ("重箭撞凹盾面", "弓弩", "爆碎")]:
            with self.subTest(cue=cue):
                hit, = contacts(cue)
                self.assertEqual((hit["tool"], hit["family"]), (tool, family))
                self.assertTrue(hit["target"])
        self.assertFalse(contacts("没有命中，未击中目标"))
        self.assertEqual(len(contacts("铁掌压垮戟架，金链锁住对手")), 2)

    def test_living_constraint_not_history(self):
        self.assertTrue(design("改运镜\n沿用两处冲击帧，金链锁腰", ["fight"])["required"])
        self.assertFalse(design("重做打斗\n上次用过冲击帧，金链锁腰", ["fight"])["required"])
        self.assertFalse(design("不要冲击帧\n沿用两处冲击帧，金链锁腰", ["fight"]))
        self.assertEqual(contacts("冲刺，绕侧，再冲刺"), [])


class Fusion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sandbox = tempfile.TemporaryDirectory()
        cls.addClassCleanup(sandbox.cleanup)
        home = Path(sandbox.name) / "empty"
        ctx = patch.multiple(lib, HOME=home, DEFAULT_HOME=home)
        ctx.start()
        cls.addClassCleanup(ctx.stop)
        cls.plan = workflow.plan(BRIEF)
        cls.scene = cls.plan["director"]["scene_plan"]
        cls.fx = cls.plan["director"]["impact"]

    def test_direct_methods_reach_studio(self):
        ids = {x["id"] for x in self.plan["creative"]["items"]}
        self.assertTrue({"hui-3588", "film-6066", "TD", "F4-27", "F1-42"} <= ids)
        guidance = template(self.plan)["shots"]
        self.assertEqual(len({x["direction"]["exchange"] for x in guidance}), 4)
        self.assertTrue(all("hui-3588" in s["camera_ids"] for s in self.scene["shots"]))
        self.assertIn("回弹", guidance[0]["direction"]["camera"]["timing"])
        self.assertNotEqual(guidance[0]["direction"]["staging"], guidance[-1]["direction"]["staging"])
        self.assertEqual([x["frame"]["hold"] for x in self.fx["accents"]], [2, 3, 6, 8])
        self.assertTrue(all(x["references"] for x in self.fx["accents"]))
        self.assertTrue(guidance[-1]["direction"]["impacts"])

    def test_retreat_and_axis(self):
        self.assertEqual(inspect_shots(self.scene, TAKE), [])
        for old, bad in [("再退两步", "原地站定不动"), ("再退两步", "转身背对敌人逃跑"),
                         ("再退两步", "站桩施法"), ("再退两步", "连射"),
                         ("同一片平地", "两人隔着断崖"), ("身后跟拍", "切到敌人正脸"),
                         ("身后跟拍", "绕到正前方"), ("敌将斜冲", "敌将原地挨打"),
                         ("敌将斜冲", "敌将只格挡"), ("追兵冲刺", "追兵贴身近战")]:
            with self.subTest(bad=bad):
                changed = TAKE.replace(old, bad)
                scene = self.scene
                if "近战" in bad:
                    scene = workflow.plan(dict(BRIEF,request=BRIEF["request"]+"敌人不能近身。"))["director"]["scene_plan"]
                self.assertTrue(inspect_shots(scene, changed))
        self.assertEqual(inspect_shots(self.scene, TAKE+"\n不转身逃跑，不原地站桩，无断崖。"), [])

    def test_accent_counterexamples(self):
        self.assertEqual(verify(self.fx, {"impacts": MARKS}, TAKE), [])
        for evidence in [MARKS[:1], MARKS[:-1], MARKS[::-1], [dict(hit="弓手", look="镜头", after="追兵")]*4]:
            self.assertTrue(verify(self.fx, {"impacts":evidence}, TAKE))
        for old, new in [("白色斜楔上挑","一点火星"), ("卡肉6帧","卡肉1帧"),
                         ("下震8像素","静止"), ("金色掌纹下压","整屏纯黑"),
                         ("金色掌纹下压","黑屏一秒"), ("全画面","局部")]:
            evidence = [{k:v.replace(old,new) for k,v in item.items()} for item in MARKS]
            with self.subTest(new=new):
                self.assertTrue(verify(self.fx, {"impacts":evidence}, TAKE.replace(old,new)))

    def test_single_bad_binding(self):
        spec = design("战斗只要一次冲击帧，掌击命中", ["fight"])
        bogus = dict(hit="弓手",look="镜头",after="追兵")
        self.assertTrue(verify(spec, {"impacts":[bogus]}, TAKE.split("0–3")[0]))

    def test_fixed_and_disabled(self):
        other = workflow.plan(dict(BRIEF,request="固定机位看两人打斗，禁止特效。"))
        self.assertFalse(other["director"]["impact"])
        self.assertFalse(any(s["camera_ids"] for s in other["director"]["scene_plan"]["shots"]))

    def test_full_gate_rejects_unrelated_or_incomplete_quotes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/"take.txt").write_text(TAKE, encoding="utf8")
            rec = workflow.snapshot(BRIEF, self.plan, folder)
            for ix, (key, row) in enumerate(rec["checks"].items()):
                quote = TAKE[4*ix:4*ix+7].strip()
                row.update(status="pass", file="take.txt", quote=quote, result="复核该段落点与正文 "+key)
            review = rec["direction"]
            review["moments"] = dict(release="弓手退步连射", path="追兵冲刺", result="右臂弹起")
            review["impacts"] = copy.deepcopy(MARKS)
            sources = [
                ("film-6066", "重箭撞凹胸甲", "把形变先于支撑脚倒滑写入同一动作"),
                ("hui-3588", "右后跟着腰胯后退", "跟住弓手的退势并在接触点回稳"),
                ("TD", "追兵用力撬开锁链", "借锁链改变追兵的下一步选择"),
                ("F4-27", "半屏金链向心收紧成白扣", "让最后一枚锁扣说明腰部失去自由"),
                ("impact/frames-24", "卡肉8帧", "把最长的压停放在支点失效时"),
            ]
            move = next(x for x in self.plan["creative"]["items"] if x["group"] == "move")
            sources.append((move["id"], "重箭掀开右戟", "舍弃夸张招式，仅保留借力换线"))
            review["uses"] = [dict(id=k, quote=q, reason=r) for k,q,r in sources]
            self.assertEqual(workflow.verify(BRIEF,rec,folder), [])
            for bad in [[], MARKS[:1], [dict(hit="弓手",look="镜头",after="追兵")]]:
                review["impacts"] = bad
                self.assertTrue(workflow.verify(BRIEF,rec,folder))
            review["impacts"] = MARKS
            review["uses"] = [x for x in review["uses"] if x["id"]!="hui-3588"]
            self.assertTrue(workflow.verify(BRIEF,rec,folder))

    def test_all_seven_families_reach_the_contact(self):
        for i, cue in enumerate(["巨锤砸碎石板", "长枪直刺木盾", "能量冲击波扩散", "法阵封锁",
                                 "空间折叠", "法相显形", "水面结冰"], 1):
            with self.subTest(cue=cue):
                brief = dict(request="战斗，"+cue+"，加强冲击帧", stage="prompt", files=["a"])
                plan = workflow.plan(brief)["director"]
                beat, = plan["impact"]["beats"]
                self.assertTrue(any(k.startswith(f"F{i}-") for k in beat["references"]))
                self.assertEqual(beat["references"], plan["impact"]["accents"][0]["references"])

    def test_direct_act_retrieval_and_unrelated_camera(self):
        db = lib.bundled_data()
        keys = lambda q: {x["id"] for x in lib.choose(db["rows"],q,["fight","creative"],db["texts"])}
        self.assertIn("hui-3588", keys("ACT战斗跟随运镜，第三人称玩家视角"))
        self.assertNotIn("hui-3588", keys("固定机位，第三人称决斗"))
        self.assertNotIn("hui-3588", keys("侧面远景弓手对决"))

    def test_weak_look_and_wrong_role_are_not_reusable(self):
        for wrong in ["金色火星", "一帧金色裂光", "一道微光", "右手"]:
            sample = TAKE.replace("白色斜楔上挑", wrong)
            events = copy.deepcopy(MARKS)
            events[0]["look"] = wrong
            self.assertTrue(verify(self.fx, {"impacts":events}, sample))
        self.assertEqual(contacts("弓手射出重箭打碎盾牌")[0]["actor"], "弓手")
        self.assertEqual(contacts("巨掌压垮双戟")[0]["target"], "双戟")

    def test_enumeration_is_not_a_single_hit(self):
        req = "第三人称战斗，两处高反差冲击帧，第一处弩箭砸歪盾缘，第二处收尾重箭打碎盾牌，无黑屏。"
        b = dict(request=req, stage="prompt", files=["one.txt"])
        spec = workflow.plan(b)["director"]["impact"]
        self.assertFalse(spec["unique"])
        self.assertEqual(spec["policy"]["count"], 2)
        self.assertEqual([a["key"] for a in spec["accents"]], ["deflect", "breach"])
        self.assertTrue(design("冲击帧只要一次，命中", ["fight"])["unique"])

    def test_fighter_changing_lanes_is_not_an_edit(self):
        step = TAKE.replace("敌将斜冲", "敌将斜冲，借势变线切回街心")
        self.assertEqual(inspect_shots(self.scene, step), [])
        self.assertTrue(inspect_shots(self.scene, step.replace("变线切回街心", "镜头切回街心")))

    def test_no_vfx_and_static_overrides(self):
        q = "固定机位，单箭穿盾，强调高反差冲击帧，禁止卡肉，不要震屏"
        b = dict(request=q, stage="prompt", files=["one.txt"])
        spec = workflow.plan(b)["director"]["impact"]
        self.assertTrue(spec["policy"]["no_shake"])
        self.assertTrue(spec["policy"]["no_hold"])
        self.assertFalse(design("取消冲击帧，双人近战", ["fight"]))
