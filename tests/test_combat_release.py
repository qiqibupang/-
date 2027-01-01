"""Offline checks of the four fighting references, including the last transport boundary."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(os.environ.get("ZSQ_ROOT", Path(__file__).resolve().parents[1] / "zsq"))
sys.path.insert(0, str(ROOT / "scripts"))
import workflow
from combat_release import events, inspect


TAKE = """0–2秒 右肩后跟拍甲，乙在前方。火剑横斩，乙架住，换向火焰即灭。两刃撞实，冲击帧①半屏黑金木刻白边十字，卡肉2帧，镜头后震，回彩乙压低手腕。
2–4秒 暗刀横扫，甲折腰让过，火剑反刺，乙拨开。
4–6秒 甲反手火剑斜斩击中胸甲，冲击帧②全幅紫黑版画，白色斜线，卡肉6帧，镜头下震，回彩乙倒飞。"""
BRIEF = dict(request="按定稿生成打斗，第三人称右肩后一镜到底，高速对攻，一招一式都要跟随武器释放特效，两处明显冲击帧，最后一击决胜。",
             stage="generate", files=["send.txt"], submission="send.txt", timelines=["send.txt"], seconds=6)


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = workflow.plan(BRIEF)["combat"]

    def test_each_component_of_each_contact(self):
        self.assertFalse(inspect(self.spec, TAKE))
        for part in ("木刻","版画","黑金木刻白边","紫黑","十字","斜线","半屏","全幅","卡肉2帧","卡肉6帧",
                     "镜头下震","镜头后震","回彩乙压低手腕","回彩乙倒飞","两刃撞实","击中"):
            with self.subTest(part=part):
                self.assertTrue(inspect(self.spec, TAKE.replace(part, "")))
        self.assertTrue(inspect(self.spec, "统一采用黑白木刻。\n"+TAKE.replace("木刻","高反差")))
        self.assertTrue(inspect(self.spec, TAKE.replace("卡肉6帧","卡肉9帧，顿住")))
        self.assertTrue(inspect(self.spec, TAKE.replace("镜头后震","镜头回稳")))

    def test_cues_after_rewrite(self):
        old = """0–2秒 两刃撞实短挫，一帧高反差竖刃与金色斜线。回彩，退步。
2–4秒 一剑反砸刀背，两刃骤停一帧金紫十字。回彩，双臂弹起。
4–6秒 斩中胸甲连续两帧冲击，首帧白色斜线，次帧定住双色剪影。回彩乙倒飞。
每招附带火焰，冲击帧不黑屏，回彩接动作。"""
        self.assertEqual(len(list(events(old))), 3)
        self.assertGreaterEqual(sum("缺" in e for e in inspect(self.spec, old)),3)

    def test_shots_not_summary(self):
        for old, new, reason in [
            ("火剑反刺","长剑反刺","电影"), ("暗刀横扫","长刀横扫","电影"),
            ("右肩后跟拍甲","左肩后跟拍甲","运镜"), ("甲折腰","换肩，甲折腰","运镜"),
            ("甲折腰","切到反打，甲折腰","运镜"), ("甲折腰让过，火剑反刺，乙拨开","暗刀下劈、暗刀横斩、暗刀反撩","日漫")]:
            with self.subTest(old=old,new=new):
                body = TAKE.replace(old,new)+"\n全局说明 火焰沿剑，右肩后跟拍甲，甲格挡。"
                self.assertIn(reason, str(inspect(self.spec, body)))
        self.assertFalse(inspect(self.spec, TAKE.replace("甲折腰","不换肩不切镜，甲折腰")))

    def test_an_adjacent_strike_does_not_supply_color(self):
        swing = "暗刀回撩，她贴身以火剑削肩，横杆架住，接点迸火"
        text = TAKE.replace("暗刀横扫", swing)
        self.assertFalse(inspect(self.spec, text))
        self.assertIn("此招",str(inspect(self.spec, text.replace("火剑削肩", "细剑削肩"))))

    def test_front_and_landing(self):
        b = dict(stage="generate", request="打斗，正面三次瞬移，力劈华山，不要冲击帧", files=["send.txt"])
        spec = workflow.plan(b)["combat"]
        good = "正面第一闪落在十米，第二闪到四米，第三闪到身前一步，力劈华山。"
        self.assertFalse(inspect(spec,good))
        for bad in (good.replace("第二闪","绕后"),good.replace("十米","原地不动"),good.replace("四米","侧面入场四米")):
            self.assertTrue(inspect(spec,bad))

    def test_dont_add_unrequested_effects(self):
        b = dict(stage="generate", request="固定机位，打斗，保留原色，不要卡肉",files=["send.txt"])
        spec = workflow.plan(b)["combat"]
        self.assertFalse(inspect(spec,"甲刺腰，乙格挡后退。"))
        self.assertTrue(inspect(spec,"甲斩中胸甲，冲击帧全屏黑白版画十字，卡肉4帧，镜头后震，回彩乙跌倒。"))
        self.assertFalse(workflow.plan(dict(b, request="生成花海空镜")).get("combat"))

    def test_transport_never_called_on_stale_review(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root/"send.txt"
            path.write_text(TAKE, encoding="utf-8")
            sent = []
            p = dict(prompt=TAKE, options={"quality":"low"})
            receipt = workflow.preflight(BRIEF, root, p)
            for k, val in (("prompt",TAKE+"改写"),("options",{"quality":"high"})):
                with self.assertRaises(ValueError):
                    workflow.submit_checked(BRIEF, root, dict(p, **{k:val}), receipt, sent.append)
            for altered in (TAKE.replace("版画","高反差"), TAKE+"新的描述"):
                path.write_text(altered,encoding="utf-8")
                with self.assertRaises(ValueError):
                    workflow.submit_checked(BRIEF,root,dict(p,prompt=altered),receipt,sent.append)
            self.assertEqual(sent,[])
            path.write_text(TAKE,encoding="utf-8")
            workflow.submit_checked(BRIEF,root,p,receipt,sent.append)
            self.assertEqual(sent,[p])
