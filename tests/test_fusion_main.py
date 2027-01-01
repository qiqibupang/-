"""Regression checks for the unified fight pipeline and both install profiles."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(os.environ.get("ZSQ_ROOT", Path(__file__).resolve().parents[1] / "zsq"))
sys.path.insert(0, str(ROOT / "scripts"))
import workflow
from workflow_rules import expand


class FusionRoutes(unittest.TestCase):
    def routes(self, request, stage='prompt'):
        return set(expand(dict(request=request, stage=stage))[0])

    def test_casual_requests(self):
        for request in ["两人高速互砍", "双方快速拼刀", "高频对砍"]:
            self.assertTrue({"creative", "fight", "fast", "variation"} <= self.routes(request), request)
        for request in ["剑客冲刺后斩击", "拔剑斩", "双人近身肉搏", "剑客挥斩"]:
            self.assertTrue({"creative", "fight"} <= self.routes(request), request)

    def test_do_not_expand_edit_scope(self):
        for request in ["只换人，两人高速互砍", "不改原动作，只换人物", "两人互砍，只加冲击帧"]:
            self.assertNotIn("creative", self.routes(request))
        self.assertIn("impact_only", self.routes("两人互砍，只加冲击帧"))
        self.assertIn("impact_only", self.routes("只加强两人互砍的冲击帧"))
        self.assertNotIn("vfx", self.routes("高速互砍，不使用特效"))
        self.assertNotIn("creative", self.routes("剑客斩击", "review"))
        for request in ["角色展示，不要斩击", "不安排两人高速互砍", "静态剑客四视图", "只展示剑，不拼刀"]:
            self.assertNotIn("fight", self.routes(request), request)
        self.assertIn("fight", self.routes("不要斩击，改成徒手对练"))

    def test_fusion_is_the_only_entry(self):
        for mode in (None, "fusion"):
            brief = dict(request="固定镜头，两人高速互砍", stage="prompt", files=["out.md"])
            if mode:
                brief["approach"] = mode
            plan = workflow.plan(brief)
            self.assertTrue(plan["director"]["scene_plan"]["fixed"])
            self.assertNotIn("external", plan["routes"])
        self.assertFalse((ROOT/"subskills/zsq-fight/references/independent.md").exists())
        out = subprocess.check_output([sys.executable, "-B", str(ROOT/"scripts/scene_studio.py"), "--help"])
        self.assertNotIn(b"--external", out)
        self.assertNotIn(b"packet", out)


class InstallProfiles(unittest.TestCase):
    def test_install_repeat_and_local_links(self):
        for flags in ([], ["--media-only"]):
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as directory:
                home = Path(directory)
                args = [sys.executable, "-B", str(ROOT/"scripts/install.py"),
                        "--target", "codex", "--skip-openmontage", *flags]
                for _ in range(2):
                    subprocess.run(args, check=True, env=dict(os.environ, CODEX_HOME=directory),
                                   stdout=subprocess.DEVNULL)
                self.assertEqual((home/"AGENTS.md").read_text(encoding="utf8").count("<!-- zsq:begin -->"), 1)
                skill = home/"skills/zsq"
                self.assertEqual((skill/"references/blender.md").exists(), not flags)
                for f in skill.rglob("*.md"):
                    for link in re.findall(r'\]\(([^()\s:#]+\.md)(?:#[^)]*)?\)', f.read_text(encoding="utf8")):
                        self.assertTrue((f.parent / link).is_file(), (str(f), link))
                subprocess.run([sys.executable, "-B", str(skill/"scripts/fight_library.py"),
                                "status", "--bundled"], check=True, stdout=subprocess.DEVNULL)
