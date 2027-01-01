"""Run with python -m unittest discover -s tests. No API calls."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(os.environ.get('ZSQ_ROOT', Path(__file__).resolve().parents[1] / 'zsq'))
sys.path.insert(0, str(ROOT / 'scripts'))
import shot_tools as tool


class TestShotTools(unittest.TestCase):
    def setUp(self):
        self.shots = [dict(id=str(n), scene='桥', seconds=2, status='new',
                           refs=['actor', 'other', 'film'], needs=['甲', '机位'], join=True)
                      for n in range(1, 6)]
        self.board = dict(multi=True, max_seconds=8, shots=self.shots,
                          assets={'actor': ['甲'], 'other': ['乙'], 'film': ['机位']})

    def groups(self):
        return [g['ids'] for g in tool.plan(self.board)['proposals']]

    def test_filter_and_limit(self):
        self.assertEqual(self.groups(), [['1','2','3','4'], ['5']])
        self.assertEqual(tool.plan(self.board)['proposals'][0]['refs'], ['actor', 'film'])

    def test_barriers(self):
        for state in ('pending', 'locked', 'reuse', 'review'):
            self.shots[1]['status'] = state
            self.shots[3]['status'] = 'retake'
            self.assertEqual(self.groups(), [['1'], ['3'], ['4'], ['5']])

    def test_conflicts(self):
        self.board['assets']['other'].append('机位')
        self.assertEqual(len(tool.plan(self.board)['review']), 5)
        self.assertFalse(self.groups())

    def test_missing_and_unapproved(self):
        self.shots[0]['refs'] = ['film']
        self.shots[1]['refs'].append('unknown')
        self.shots[2]['seconds'] = 9
        self.assertEqual([s['id'] for s in tool.plan(self.board)['review']], ['1','2','3'])

    def test_no_multi_without_support(self):
        self.board.pop('multi')
        self.assertEqual(len(self.groups()), 5)

    def test_no_cross_scene_or_role_merge(self):
        self.shots[0]['scene'] = '岸'
        self.shots[1]['needs'] = ['乙']
        self.assertEqual(self.groups(), [['1'], ['2'], ['3', '4', '5']])

    def test_reject_duplicate_id(self):
        self.shots[1]['id'] = '1'
        with self.assertRaises(ValueError):
            self.groups()

    def test_recall(self):
        self.assertIn('僵硬', tool.recall(['人偶', '僵硬'])[0])
        self.assertEqual(tool.recall(['示例（不计入）']), [])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'project.md'
            p.write_text('- [视频] 样本 → 待验证\n- [视频] 样本 → 已验证', encoding='utf-8')
            self.assertEqual(tool.recall(['样本'], p), ['- [视频] 样本 → 已验证'])

    def test_builtin_precedes_more_keyword_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "project.md"
            p.write_text("- [视频] 僵硬 私人条目 额外命中 → 说明",encoding="utf8")
            hits = tool.recall(["僵硬","私人条目","额外命中"],p)
            self.assertNotIn("私人条目",hits[0])
            self.assertIn("僵硬",hits[0])

    def test_example_cli(self):
        guide = ROOT / 'subskills/zsq-ai-production/references/shot-workflow.md'
        data = re.search(r'```json\n(.*?)\n```', guide.read_text(encoding='utf-8'), re.S)[1]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'plan.json'
            p.write_text(data, encoding='utf-8')
            result = subprocess.check_output([sys.executable, '-X', 'utf8', tool.__file__, 'plan', p])
            self.assertEqual(json.loads(result)['proposals'][0]['ids'], ['01','02'])

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg required')
    def test_flash_and_hard_cut(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'flash.mkv'
            source = ('color=black:s=160x90:r=25:d=1[a];color=white:s=160x90:r=25:d=0.08[b];'
                      'color=black:s=160x90:r=25:d=1[c];color=red:s=160x90:r=25:d=1[d];'
                      '[a][b][c][d]concat=n=4:v=1:a=0')
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',source,'-c:v','ffv1',path], check=True)
            result = tool.detect(path, .30, 'ffmpeg')
            self.assertFalse(result['confirmed'])
            cuts = result['candidate_cuts']
            self.assertEqual([c['seconds'] for c in cuts], [1., 1.08, 2.08])
            self.assertEqual([c['close_pair'] for c in cuts], [True, True, False])
