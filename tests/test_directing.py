"""Check the public skill as installed, without original documents or remote services."""
from pathlib import Path
from unittest.mock import patch
import os
import sys
import tempfile
import unittest

ROOT = Path(os.environ.get("ZSQ_ROOT", Path(__file__).resolve().parents[1] / "zsq"))
sys.path.insert(0, str(ROOT / "scripts"))
import workflow as gate
import fight_library as library


class DirectorTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        private = patch.object(library, "HOME", self.dir / "uninstalled")
        missing = patch.object(library, "BUNDLE", self.dir / "no-bundle")
        missing.start()
        self.addCleanup(missing.stop)
        private.start()
        self.addCleanup(private.stop)

    def plan(self, request, stage="script", **kwargs):
        self.brief = dict(request=request, stage=stage, files=["scene.md"], **kwargs)
        return gate.plan(self.brief)

    def draft(self, request, body, **opts):
        plan = self.plan(request, **opts)
        (self.dir/"scene.md").write_text(body, encoding="utf8")
        self.record = gate.snapshot(self.brief, plan, self.dir)
        # Synthetic checks isolate the narrative evidence from general citation checks.
        for i, (key, row) in enumerate(self.record["checks"].items()):
            row.update(status="pass", file="scene.md", quote=body[:5] if i else body[-5:],
                       result="隔离测试的检查项 " + key)
        self.direction = self.record["direction"]
        if "fallback" in self.direction:
            self.direction["fallback"] = "沿用当场道具和地形，原创转折与反馈"
        return self.direction

    def errors(self):
        issues = gate.verify(self.brief, self.record, self.dir)
        # This fixture explicitly removes the embedded library. Its missing-library diagnostic
        # must be present, independently of the narrative checks under test.
        if self.record.get("creative", self.record.get("director",{}).get("sources",{})).get("state") == "local-guides":
            self.assertTrue(any("内置知识库校验失败" in e for e in issues))
            issues = [e for e in issues if "内置知识库校验失败" not in e]
        return "\n".join(issues)

    def test_subtext_without_dialogue_or_private_sources(self):
        d = self.draft("只写无对白剧情，假装不认识同伴，最后才让观众明白",
                       "她摇头关门。脚尖留住门缝。门外的人将信封推进去。")
        self.assertEqual(self.record["director"]["mode"], "subtext")
        self.assertNotIn("战场", self.record["director"]["load"])
        self.assertNotIn("fight", self.record["routes"])
        d["moments"].update(mask="摇头关门", leak="留住门缝", response="信封推进去")
        self.assertFalse(self.errors())
        d["moments"].update(mask="留住门缝", leak="摇头关门")
        self.assertIn("moments.leak", self.errors())

    def test_arrow_block_preserves_single_contact(self):
        q = "固定机位，弓手射一箭，一面木盾挡下，水墨冲击帧只要一次，不能再添招"
        d = self.draft(q, "弓弦弹回，箭掠过前柱，箭尖触盾，冲击帧局部黑白水墨，墨线缩向钉头成放射，短挫回彩，盾底压入土中。", stage="prompt")
        spec = self.record["director"]
        self.assertEqual(spec["mode"], "projectile")
        self.assertNotIn("variation", self.record["routes"])
        self.assertEqual(spec["impact"]["beats"][0]["tool"], "弓弩")
        d["moments"].update(release="弓弦弹回", path="箭掠过前柱", result="盾底压入土中")
        self.assertIn("impacts", self.errors())
        d["impacts"] = [dict(hit="箭尖触盾", look="墨线缩向钉头", after="盾底压入土中")]
        self.assertFalse(self.errors())
        d["impacts"] *= 2
        self.assertIn("只允许一处", self.errors())
        rows = [dict(group=g, doc="x", id=str(i), title=name, text=name) for i,(g,name) in enumerate(
            [("impact","箭雨"),("move","剑法"),("camera","跟远程弹道"),("impact","箭道"),("impact","弓形波")])]
        self.assertEqual([r["title"] for r in library.choose(rows, q, ["fight","vfx"])], ["箭道"])

    def test_impact_only_preserves_locked_action(self):
        q = "只给这段双刀打斗加水墨冲击帧，保留原动作"
        body = "双刀抵住木棍，冲击帧半幅黑白水墨，墨弧收拢，短挫后震，回彩木棍弯下。"
        d = self.draft(q, body, preserve=["双刀抵住木棍", "木棍弯下"])
        self.assertNotIn("creative", self.record)
        self.assertNotIn("beats", d)
        d["impacts"] = [dict(hit="双刀抵住", look="墨弧收拢", after="木棍弯下")]
        self.assertFalse(self.errors())
        other = self.draft(q, body, preserve=["双刀抵住铁尺"])
        other["impacts"] = d["impacts"]
        self.assertIn("preserve", self.errors())

    def test_pressure_and_non_repeating_beats(self):
        d = self.draft("单方压制，连续来回砍杀，不用特效，不能反击",
                       "短刀压腕，守方松开栏杆。再次下压，守方跪到石阶。第三次下压，石阶裂开一道缝。")
        self.assertEqual(self.record["director"]["mode"], "pressure")
        self.assertFalse(self.record["director"]["impact"])
        d["moments"].update(entry="短刀压腕", cost="跪到石阶", result="石阶裂开")
        d["beats"] = [dict(actor="甲", move="压", action="短刀压腕", effect="松开栏杆", state="失握"),
                      dict(actor="甲", move="压", action="再次下压", effect="跪到石阶", state="失衡")]
        self.assertIn("同招重复", self.errors())
        d["beats"][1]["change"] = "撤掉手部支撑后压力转到膝部"
        self.assertFalse(self.errors())
        d["beats"][1]["state"] = "失握"
        self.assertIn("同招重复", self.errors())

    def test_magic_staging_and_distinct_order(self):
        d = self.draft("两人各自放大招，剑阵和法相对轰",
                       "双方蹬碎石阶，借反力拉开距离。甲起手蓄力，剑阵错层合拢成型。乙结印聚气，法相撑开两臂凝实。两股力量相抵，地面裂开。")
        self.assertEqual(self.record["director"]["mode"], "duel_cast")
        d["moments"].update(first="剑阵错层", second="法相撑开", contact="力量相抵", result="地面裂开")
        self.assertFalse(self.errors())
        d["moments"]["second"] = "地面裂开"
        self.assertIn("moments.contact", self.errors())
        sync = self.plan("双方同步施法对轰")
        self.assertEqual(sync["director"]["moments"][0]["key"], "pair")

    def test_command_and_wave(self):
        p = self.plan("将军挥手后持续对地面打击，万剑归宗，各路分批转向")
        self.assertEqual(p["director"]["mode"], "command")
        self.assertTrue(any("转" in x for x in p["director"]["craft"]))
        p = self.plan("母子在车站挥手告别，无对白")
        self.assertNotIn("command", p["routes"])
        self.assertNotIn("fight", p["routes"])

    def test_match_stage_and_lock(self):
        for q, stage in [("只换人","prompt"),("原位换角","script"),("只改特效","prompt"),
                         ("照稿执行","prompt"),("只改机位","prompt"),("去掉冲击帧","prompt"),("只换人，保留原冲击帧","prompt"),
                         ("持枪设定","design"),("检查速度","review"),("转码","technical"),("提交","generate")]:
            with self.subTest(q=q):
                self.assertNotIn("director", self.plan(q, stage, context="双人长枪快打，地空连击"))
        self.assertEqual(self.plan("父子对话时不打斗")["director"]["mode"], "performance")

    def test_no_cross_stage_creative_override(self):
        for stage in ["design","generate","review","technical"]:
            with self.assertRaises(ValueError):
                self.plan("双人打斗", stage, features=["creative"])

    def test_multiline_current_request(self):
        p = self.plan("近身攻防\n刀尖命中，要水墨冲击帧", context="雨天\n夜色")
        self.assertTrue(p["director"]["impact"]["required"])
        p = self.plan("改写近身攻防", context="之前写过\n带水墨冲击帧的碰撞")
        self.assertFalse(p["director"]["impact"]["required"])

    def test_tampered_director_and_missing_choices(self):
        d = self.draft("双将地空连击", "将军借力起跳，空中折身，落到墙头。")
        self.assertEqual(self.record["director"]["mode"], "vertical_exchange")
        self.record["director"]["moments"].clear()
        self.assertIn("director", self.errors())
        with self.assertRaises(ValueError):
            gate.restore(self.brief, self.record)
        self.assertIn("至少比较", self.errors())

    def test_no_extraneous_flash(self):
        for deny in ("禁用特效","不要冲击帧","不要黑白闪"):
            p = self.plan("双人长枪来回对打，重击命中，" + deny)
            self.assertFalse(p["director"]["impact"])
            self.assertNotIn("impact_only", p["routes"])

    def test_single_no_second_strike(self):
        p = self.plan("快打只拍一击，双人长枪突刺")
        self.assertNotIn("variation", p["routes"])
        self.assertEqual(p["director"]["mode"], "single")

    def test_private_cannot_replace_missing_builtin(self):
        query = "弓手射一箭，穿盾，重击命中"
        plain = self.plan(query)
        row = dict(group="impact", id="x", title="箭尖穿盾", doc="fixture", line=1, text="箭尖穿盾")
        import json
        library.HOME.mkdir()
        (library.HOME/"index.json").write_text(json.dumps(dict(version=2, rows=[row])), encoding="utf8")
        d = self.draft(query, "弓弦骤松，箭越旗边，盾牌穿孔。")
        self.assertEqual(plain["director"], self.record["director"])
        d["moments"].update(release="弓弦骤松", path="箭越旗边", result="盾牌穿孔")
        self.assertEqual(self.record["creative"]["state"], "local-guides")
        self.assertFalse(self.errors())
        d["uses"] = [dict(id="x",quote="盾牌穿孔",reason="用盾面透光的缺口表示箭锋方向")]
        self.assertIn("取舍引用不在计划内", self.errors())
