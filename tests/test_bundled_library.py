"""Bundled fight references and legacy library selection. No user files required."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(os.environ.get('ZSQ_ROOT', Path(__file__).resolve().parents[1] / 'zsq'))
sys.path.insert(0, str(ROOT / 'scripts'))
import fight_library as library
import workflow


class BundledLibraryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        home = self.root / 'private'
        ctx = patch.multiple(library, HOME=home, DEFAULT_HOME=home)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.brief = dict(request='双刀对长枪，竖屏高速追击打斗，最后一击带冲击帧',
                          stage='prompt', files=['out.md'])

    def test_sources_and_legacy_ids(self):
        files = [p for p in library.BUNDLE.rglob('*') if p.is_file()]
        self.assertFalse(any(p.name == 'SKILL.md' or p.suffix in {'.zip', '.docx'} for p in files))
        db = library.data()
        self.assertEqual(len(db['texts']), 22)
        self.assertEqual(len(db['texts']['film']), 6788)
        self.assertEqual(len(db['rows']), 1725)
        self.assertEqual(db['stats']['impact'], 907)
        rows = {row['id']: row for row in db['rows']}
        for key, word in [('M5007', '裂地'), ('X5564', '黑金雷龙'), ('F1-30', '上挑'),
                          ('TD', '打斗动作设计'), ('hui-1865', '机位被动')]:
            self.assertIn(word, rows[key]['title'])
        self.assertFalse(library.HOME.exists())

    def test_fusion_from_clean_install(self):
        plan = workflow.plan(self.brief)
        sources = plan['creative']
        self.assertEqual(sources['library'], library.BUNDLE_SHA256)
        self.assertEqual({i['doc'].split('/')[0] for i in sources['items']}, set(library.FILES))
        for group in ('move', 'extension'):
            kinds = [i.get('discipline', i['title']) for i in sources['items'] if i['group'] == group]
            for weapon in ('枪', '刀'):
                self.assertTrue(any(weapon in kind for kind in kinds))
        self.assertIn("director", plan)
        self.assertNotIn("originals", sources)
        db = library.data()
        for key, name in library.BUNDLED.items():
            self.assertEqual(library.bundle_digest(library.BUNDLE/name), db["sources"][key])
        self.assertFalse(library.HOME.exists())

    def test_private_index_keeps_priority(self):
        library.HOME.mkdir()
        index = library.HOME / 'index.json'
        index.write_text(json.dumps(dict(version=2, rows=[])), encoding='utf8')
        self.assertEqual(library.select('长枪', [])['library'], library.fingerprint(index))
        self.assertEqual(library.bundled_data()['archive'], 'bundled')
        with patch.object(library, 'HOME', self.root / 'other'):
            self.assertEqual(library.select('长枪', [])['state'], 'local-guides')

    def test_line_endings_and_missing_file(self):
        dest = self.root / 'library'
        shutil.copytree(library.BUNDLE, dest)
        hui = dest / 'hui.md'
        hui.write_bytes(hui.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))
        with patch.object(library, 'BUNDLE', dest):
            self.assertEqual(library.data()['archive'], 'bundled')
            (dest / 'film/04-combat.md').unlink()
            with self.assertRaisesRegex(ValueError, '内置知识库'):
                library.data()
            self.assertEqual(library.select('长枪', [])['state'], 'local-guides')
            self.assertEqual(workflow.plan(self.brief)["creative"]["state"], "local-guides")

    def test_local_additions_do_not_corrupt_or_extend_sealed_sources(self):
        dest = self.root / "library"
        shutil.copytree(library.BUNDLE, dest)
        with patch.object(library, "BUNDLE", dest):
            (dest / "film/16-extra.md").write_text("本地心得", encoding="utf8")
            self.assertEqual(len(library.data()["rows"]), 1725)
            (dest / "film/04-combat.md").write_text("变更原文", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "内置知识库"):
                library.data()

    def test_personal_notes_do_not_replace_library_or_appear_in_unrelated_shots(self):
        folder = library.HOME/"notes"
        folder.mkdir(parents=True)
        sample = folder/"tempo.md"
        sample.write_text("# 重音规则\n关键词：高速互砍、连续攻防\n轻触后不重置。", encoding="utf8")
        self.assertNotIn("personal_notes", workflow.plan(self.brief)["creative"])
        brief = dict(self.brief, request="两人高速互砍")
        p = workflow.plan(brief)
        self.assertEqual(p["creative"]["library"], library.BUNDLE_SHA256)
        self.assertEqual(p["creative"]["personal_notes"][0]["excerpt"], "轻触后不重置。")
        self.assertFalse((library.HOME/"index.json").exists())
        self.assertNotIn("轻触后不重置", str(p["director"]["scene_plan"]))
        sample.write_bytes(b"\xff")
        self.assertNotIn("personal_notes", workflow.plan(brief)["creative"])
