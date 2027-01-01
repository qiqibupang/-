"""Player-camera integration, counterexamples and compatibility with other lenses."""
import copy
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(os.environ.get("ZSQ_ROOT", Path(__file__).resolve().parents[1] / "zsq"))
sys.path.insert(0, str(ROOT / "scripts"))
import workflow
from scene_direction import inspect_shots
from scene_studio import template, render
from impact_design import verify
from workflow_rules import expand


REQUEST = "按张辽式第三人称游戏镜头，3D近战压进，五处高反差冲击帧。"
ACTIONS = ["正脸登场", "长刀硬碰枪箍，敌人退到战鼓前", "刀背反砸枪杆，压低枪架",
           "肩撞破甲，敌人撞上战鼓", "刀背挑飞长枪", "沉身蓄力，战鼓如一轮落日",
           "终结一刀斜劈击中胸甲，战鼓裂开", "收刀，尘埃落下"]


def plan(r=REQUEST, seq=ACTIONS, **opts):
    b = dict(request=r, stage="prompt", files=["send.txt"], seconds=len(seq),
             timelines=["send.txt"], context="\n".join(f"{i}–{i+1}秒 {s}。" for i,s in enumerate(seq)))
    return workflow.plan(dict(b, **opts))


TAKE = """0–1秒 正脸特写，主角登场。
1–2秒 相机从右后跟随腰胯，目标在右肩外。战鼓在敌人背后，铜甲掠过高光。长刀硬碰枪箍，冲击帧①黑底白边木刻半幅，白色十字交错，短挫回弹，镜头向后震，回彩手腕弹回。敌人退向战鼓。
2–3秒 刀背反砸枪杆，冲击帧②黑底白边木刻半幅，蓝色折线向下压，短挫回弹，镜头向后震，回彩双肘下沉。
3–4秒 肩撞破甲，冲击帧③黑底白边木刻半幅，金色裂纹放射，短挫回弹，镜头向后震，回彩残甲飞出，敌人撞上战鼓。
4–5秒 刀背挑飞长枪，冲击帧④黑底白边木刻半幅，银色斜线上挑，短挫回弹，镜头向后震，回彩长枪脱手。
5–6秒 沉身蓄力，战鼓占满退路。
6–7秒 终结一刀斜劈击中胸甲，冲击帧⑤黑底白边版画，全幅雪白斜痕切过圆鼓，短挫回弹，镜头向后震，回彩胸甲塌陷，战鼓裂开。
7–8秒 收刀，尘埃落下。"""
MARKS = [dict(hit=h,look=l,after=a) for h,l,a in [
    ("长刀硬碰枪箍","白色十字交错","手腕弹回"),
    ("刀背反砸枪杆","蓝色折线向下压","双肘下沉"),
    ("肩撞破甲","金色裂纹放射","残甲飞出"),
    ("刀背挑飞长枪","银色斜线上挑","长枪脱手"),
    ("终结一刀斜劈击中胸甲","全幅雪白斜痕切过圆鼓","胸甲塌陷")]]


class Camera(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = plan(game_camera={"anchor":"战鼓","side":"右"})
        cls.scene = cls.plan["director"]["scene_plan"]
        cls.fx = cls.plan["director"]["impact"]

    def test_real_pipeline(self):
        p = plan()
        self.assertIn("game_camera", p["routes"])
        self.assertIn("film-act", p["director"]["scene_plan"]["shots"][1]["camera_ids"])
        draft = template(self.plan)
        self.assertEqual(draft["game_camera"]["profile"],"advance")
        self.assertNotIn("game", draft["shots"][0]["direction"])
        self.assertIn("终结", draft["shots"][-1]["direction"]["game"]["handoff"])
        self.assertEqual(draft["shots"][-2]["direction"]["game"]["stage"],"决胜")
        self.assertIn("战鼓",draft["shots"][-2]["direction"]["feedback"])
        self.assertEqual(inspect_shots(self.scene, TAKE), [])
        for i,row in enumerate(draft["shots"]):
            row["prose"] = TAKE.splitlines()[i].split("秒 ",1)[1]
            row["internal"] = dict.fromkeys(row["internal"],"读清交锋位置")
            row["reason"] = f"保持这一拍的主要信息 {i}"
        self.assertNotIn("game_camera",render(self.plan,draft))
        draft["shots"][3]["prose"] += "相机换到左肩后。"
        with self.assertRaisesRegex(ValueError,"换肩"):
            render(self.plan,draft)

    def test_independent_of_fighting_style(self):
        for keyword, profile, expected in [
                ("近战压进","advance","脚印"), ("远程退射","retreat","倒行"),
                ("高速游击","flank","横移"), ("重装强攻","heavy","沉髋"),
                ("大型首领战","boss","地影")]:
            with self.subTest(keyword=keyword):
                p=plan("第三人称游戏战斗，"+keyword+"，无特效。",["对手抢进逼近"])
                s=p["director"]["scene_plan"]
                self.assertEqual(s["game_camera"]["profile"],profile)
                self.assertIn(expected,s["shots"][0]["camera"]["movement"])
                self.assertFalse(p["director"].get("impact"))
                self.assertNotIn("战鼓",str(s["shots"][0]["direction"]))

    def test_structured_without_keywords(self):
        p=plan("原创双人对打，左肩跟拍。",["双方交换位置"],game_camera={"profile":"flank","side":"左","anchor":"塔门"})
        self.assertIn("左肩",p["director"]["scene_plan"]["shots"][0]["camera"]["frame"])
        self.assertIn("film-act",p["director"]["scene_plan"]["shots"][0]["camera_ids"])
        for cfg in [{"profile":"ghost"},{"side":"上"},{"anchor":""},{"typo":1},None]:
            with self.assertRaises(ValueError):
                plan(game_camera=cfg)

    def test_opt_out_and_scope(self):
        for req in ("第一人称对打","固定机位战斗","只给原稿补冲击帧","只改角色，原动作不变",
                    "纯文戏","不要第三人称，改用自由运镜","不要游戏镜头，旁观视角打斗"):
            self.assertNotIn("game_camera",expand(dict(request=req,context=REQUEST,stage="prompt"))[0],req)
        for req in ("第三人称散步看街道","游戏镜头看装备界面","张辽持刀登场","日漫打斗","电影分镜对决"):
            self.assertNotIn("game_camera",expand(dict(request=req,stage="prompt"))[0],req)
        for stage in ("script","technical","generate"):
            self.assertNotIn("game_camera",expand(dict(request="第三人称游戏战斗",stage=stage))[0])
        self.assertIn("game_camera",expand(dict(request="第三人称游戏战斗",stage="review"))[0])
        self.assertNotIn("game_camera",expand(dict(request="第三人称游戏战斗，固定机位",stage="prompt"))[0])
        self.assertFalse(plan("不要第三人称，改用第一人称战斗")["director"]["scene_plan"]["constraints"]["act"])

    def test_stale_view_and_normal_examples(self):
        for old,bad,why in [
                ("从右后","从左后","侧别"), ("压，短挫","压，镜头追着刀尖飞，短挫","兵器"),
                ("双肘下沉","双肘下沉，换肩跟拍","换肩"),
                ("白色十字交错","黑屏一秒","空屏"),("回彩残甲","回彩瞬移，残甲","接续"),
                ("战鼓在敌人背后","对手站定","开场"),
                ("战鼓裂开","突然切成特写","中途"),("战鼓裂开","地砖裂开","地标"),
                ("铜甲掠过高光","次世代3D大作","材质"),("沉身蓄力","站定","蓄"),
                ("胸甲塌陷，战鼓裂开","战鼓仍在","后果")]:
            with self.subTest(bad=bad):
                errs=inspect_shots(self.scene,TAKE.replace(old,bad))
                if why:
                    self.assertIn(why," ".join(errs))
                else:
                    self.assertFalse(errs)
        self.assertFalse(inspect_shots(self.scene,TAKE+"不换肩，不追弹，无黑屏。"))

    def test_meaningful_accent_selection(self):
        self.assertEqual([a["frame"]["game"]["change"] for a in self.fx["accents"]],
                         ["交锋","压架","破防","挑开","斩切"])
        self.assertEqual(verify(self.fx,{"impacts":MARKS},TAKE),[])
        for i,bad in [(1,"亮白上挑斜线"),(3,"向下压的斜线"),(2,"金色十字交错")]:
            events=copy.deepcopy(MARKS)
            events[i]["look"]=bad
            self.assertTrue(verify(self.fx,{"impacts":events},TAKE.replace(MARKS[i]["look"],bad)))
        self.assertTrue(verify(self.fx,{"impacts":MARKS},TAKE.replace("回彩双肘","双肘")))

    def test_switch_scene_and_respect_style(self):
        p=plan("水彩第三人称战斗，固定距离，不破坏场地，无冲击帧",["双方对峙","收刀"],
               game_camera={"anchor":"石桥"})
        s=p["director"]["scene_plan"]
        good="0–1秒 过肩跟拍，石桥横在远处。双方对峙。\n1–2秒 桥下水纹散开，石桥仍在，收刀。"
        self.assertFalse(s["game_camera"]["render3d"])
        self.assertFalse(inspect_shots(s,good))
        for item in ["石桥炸碎","镜头推近石桥","石桥闪出冲击帧","突然出现战鼓"]:
            self.assertTrue(inspect_shots(s,good.replace("石桥仍在",item)))
        self.assertNotIn("战鼓",str(template(p)))

    def test_handoff_once_and_direction(self):
        entry = TAKE.replace("相机从右后","切到第三人称，相机从右后")
        self.assertEqual(inspect_shots(self.scene, entry), [])
        for bad in ("绕到正前方","镜头切回侧面","镜头追着墨锋飞","主角站定，镜头不断推近",
                    "回彩后破损消失","全屏纯黑","先炸开一道冲击波"):
            with self.subTest(bad=bad):
                self.assertTrue(inspect_shots(self.scene, entry.replace("终结一刀",bad+"，终结一刀")))
        self.assertFalse(inspect_shots(self.scene,entry.replace("白色十字交错","暗底保留轮廓，白色十字交错")))

    def test_state_survives_windup_and_resets_only_on_recovery(self):
        d=self.scene["shots"][6]["direction"]["game"]
        self.assertIn("肩撞破甲",d["inherited"]["guard"])
        self.assertIn("刀背挑飞长枪",d["inherited"]["grip"])
        p=plan("第三人称近战战斗",["长枪脱手","重新握住长枪","继续交锋"])
        state=p["director"]["scene_plan"]["shots"][2]["direction"]["game"]["inherited"]
        self.assertNotIn("grip",state)

    def test_rain_retreat_transfer(self):
        seq=["主角倒退连射，追兵斜冲", "主角面敌斜退，锁链锁住双臂", "提笔蓄力", "终结天雷击中敌人，双膝砸地"]
        p=plan("雨夜第三人称游戏战斗，边退边打，敌人不能近身，场地保持完好。",seq,
               game_camera={"profile":"retreat","anchor":"铜莲"})
        scene=p["director"]["scene_plan"]
        take="""0–1秒 从右后跟腰倒退，面朝敌人，铜莲在远处。主角倒退连射，追兵斜冲。
1–2秒 主角面敌斜退，挥笔以锁链锁住双臂。
2–3秒 提笔蓄力，水珠升起。
3–4秒 终结天雷击中敌人，双膝砸地，铜莲上的倒影被水浪掀开。"""
        self.assertEqual(inspect_shots(scene,take),[])
        self.assertIn("倒影",scene["game_camera"]["surface"]["light"])
        self.assertNotIn("战鼓",str(template(p)))
        for old,bad in [("追兵斜冲","追兵斜冲到主角面前"),("主角面敌斜退","主角站定"),
                        ("提笔蓄力","忽然爆发"),("提笔蓄力","提笔蓄力，冲击波先扩散")]:
            with self.subTest(bad=bad):
                self.assertTrue(inspect_shots(scene,take.replace(old,bad)))

    def test_board_and_ordinary_lens(self):
        p=plan("分镜，第三人称游戏对战，左肩后跟拍",["两人交锋"],stage="board")
        self.assertEqual(p["director"]["scene_plan"]["game_camera"]["side"],"左")
        p=plan("固定机位决斗",["两人交锋"])
        self.assertNotIn("game_camera",template(p))
        self.assertTrue(p["director"]["scene_plan"]["fixed"])

    def test_natural_language_retreat_and_wave_order(self):
        req = ("雨夜第三人称游戏视角战斗，入场后连续跟拍，主角面对敌人倒退甩笔，"
               "敌人不能近身。用铜莲地砖做地标，先锁敌，再蓄力引雷，冲击波掀起水墙，无黑屏。")
        seq = ["入场后连续跟拍，主角面对敌人倒退甩笔，借铜莲地砖锁敌",
               "敌人不能近身，主角蓄力引雷", "落雷击中敌人，冲击波掀起水墙，露出铜莲地砖"]
        scene = plan(req,seq)["director"]["scene_plan"]
        cfg = scene["game_camera"]
        self.assertEqual((cfg["profile"],cfg["anchor"],cfg["finish_index"]),("retreat","铜莲地砖",2))
        body = """0–1秒 主角右肩后跟着腰胯退，面对敌人倒退甩笔，铜莲地砖上锁链绷直。
1–2秒 主角提笔蓄力，追兵被锁住。
2–3秒 落雷击中敌人，双膝砸地，冲击波掀起水墙，露出铜莲地砖。"""
        self.assertEqual(inspect_shots(scene,body),[])
        for bad in ("敌人近身，落雷击中敌人，双膝砸地，冲击波掀起水墙",
                    "冲击波先掀起水墙，落雷击中敌人，双膝砸地",
                    "落雷击中敌人，双膝砸地", "落雷击中敌人，双膝砸地，冲击波掀起灰尘"):
            with self.subTest(bad=bad):
                self.assertTrue(inspect_shots(scene,body.replace("落雷击中敌人，双膝砸地，冲击波掀起水墙",bad)))
        self.assertTrue(inspect_shots(scene,body.replace("铜莲地砖","灰色岩石")))

    def test_untimed_brief_to_timed_entrance(self):
        b = dict(request="第三人称游戏战斗，连续退战，敌人不能近身。",stage="prompt",files=["a.txt"])
        scene = workflow.plan(b)["director"]["scene_plan"]
        self.assertEqual(scene["game_camera"]["profile"],"retreat")
        body = ("0–2秒 正脸特写，主角亮相。\n第2秒起 唯一一次切镜，转入第三人称游戏视角，"
                "右后跟腰，面向敌人倒退甩笔。\n2–4秒 贴肩跟拍，退过石阶边缘。")
        self.assertFalse(inspect_shots(scene,body))
        self.assertTrue(inspect_shots(scene,body+"切回敌方视角。"))

    def test_untimed_camera_is_checked(self):
        p=workflow.plan(dict(request="按张辽式游戏镜头近战压进，不换肩",stage="prompt",files=["f.txt"]))
        scene=p["director"]["scene_plan"]
        self.assertTrue(inspect_shots(scene,"第三人称跟拍，很有游戏感。"))
        self.assertFalse(inspect_shots(scene,"右肩后跟随腰胯，逆光勾亮盾面金属，冲上石桥。"))


if __name__ == "__main__":
    unittest.main()
