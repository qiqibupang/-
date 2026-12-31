"""Contract fixtures only. Run with numpy, opencv-python, ffmpeg and ffprobe."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

SCRIPTS = Path(os.environ.get('ZSQ_ROOT', Path(__file__).resolve().parents[1] / 'zsq')) / 'scripts'
sys.path.insert(0, str(SCRIPTS))
try:
    import cv2 as cv
    import numpy as np
    import vision_pass as vp
except ImportError as e:
    raise unittest.SkipTest(f'Optional video tools unavailable: {e}')


class Sam:
    closed = False

    def handle_request(self, request):
        if request['type'] == 'start_session':
            self.count = len(list(Path(request['resource_path']).glob('*.jpg')))
            return {'session_id': 'fixture'}
        if request['type'] == 'close_session':
            self.closed = True

    def handle_stream_request(self, request):
        for i in range(self.count):
            ids = [4, 9] if i != 2 else [4]
            masks = np.zeros((len(ids), 64, 96), bool)
            masks[0, 10:40, 10:30] = True
            if len(ids) == 2:
                masks[1, 15:45, (25 if i == 1 else 55):70] = True
            yield dict(frame_index=i, outputs=dict(out_obj_ids=ids, out_binary_masks=masks))


class Da:
    calls = 0

    def inference(self, image, **kwargs):
        self.calls += 1
        n = len(image)
        z = np.tile(np.linspace(1, 3, 48), (n, 32, 1))
        return SimpleNamespace(depth=z*self.calls, intrinsics=np.tile(np.eye(3),(n,1,1)))


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'Requires FFmpeg')
class VideoTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.src = self.root/'src.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                        'testsrc2=size=96x64:rate=10:duration=0.9',
                        '-c:v','libx264',self.src], check=True)
        self.info = vp.inspect(self.src)
        self.masks, self.out, self.cache = (self.root/k for k in ['masks','out','da3'])
        for folder in self.masks, self.out, self.cache:
            folder.mkdir()

    def test_mask_id_color_and_untouched_background(self):
        model = Sam()
        vp.track(model, self.src, self.masks, self.info, 'person')
        self.assertTrue(model.closed)
        vp.paint(self.src, self.out, self.info, self.masks, ['4=FF0000','9=0000FF'])
        with vp.video(self.src) as cap:
            for i in range(9):
                src = vp.frame(cap)
                out = cv.imread(str(self.out / f'{i:06}.png'))
                np.testing.assert_array_equal(src[:10], out[:10])
                self.assertEqual(out[15, 15].tolist(), [0,0,255])
                if i == 1:
                    np.testing.assert_array_equal(src[20,26],out[20,26])
                elif i != 2:
                    self.assertEqual(out[20, 60].tolist(), [255,0,0])
        alerts = json.loads((self.out/'manifest.json').read_text())['review']
        self.assertEqual([a['frame'] for a in alerts], [1,2])
        self.assertEqual(alerts[1]['missing'], ['9'])

    def test_unselected_person_and_wrong_source(self):
        vp.track(Sam(), self.src, self.masks, self.info, 'person')
        with self.assertRaises(ValueError):
            vp.paint(self.src, self.out, dict(self.info,sha256='bad'), self.masks, ['4=FF0000'])
        vp.paint(self.src, self.out, self.info, self.masks, ['4=FF0000'])
        with vp.video(self.src) as cap:
            np.testing.assert_array_equal(vp.frame(cap)[:,55:],cv.imread(str(self.out/'000000.png'))[:,55:])
            np.testing.assert_array_equal(vp.frame(cap)[20,26], cv.imread(str(self.out/'000001.png'))[20,26])

    def test_incomplete_session_not_accepted(self):
        model = Sam()
        model.handle_stream_request = lambda request: iter(())
        with self.assertRaises(ValueError):
            vp.track(model, self.src, self.masks, self.info, 'person')
        self.assertTrue(model.closed)
        self.assertFalse((self.masks/'manifest.json').exists())

    def test_da3_to_clay_to_color(self):
        model = Da()
        vp.depth(model, self.src, self.cache, self.info, 4)
        self.assertEqual(model.calls, 4)
        self.assertEqual(len(list(self.cache.glob('camera_*.npz'))),4)
        first = np.load(self.cache/'0000.npy')
        self.assertGreater(first[0,0], first[0,-1])
        for i in range(1,9):
            np.testing.assert_allclose(first, np.load(self.cache/f'{i:04}.npy'),rtol=1e-5)
        clay = self.root/'clay.mp4'
        subprocess.run([sys.executable,SCRIPTS/'rain_clay.py',self.src,clay,'--cache',
                        self.cache,'--cuts','--long-side','96'], check=True)
        self.assertEqual(vp.inspect(clay)['frames'],9)
        vp.track(Sam(), self.src, self.masks, self.info, 'person')
        subprocess.run([sys.executable,SCRIPTS/'vision_pass.py','paint',self.src,self.root/'color',
                        '--masks',self.masks,'--colors','4=FF0000','--clay',clay],check=True)
        self.assertEqual(len(list((self.root/'color').glob('*.png'))),9)

    def test_invalid_depth(self):
        bad = SimpleNamespace(inference=lambda **kw: SimpleNamespace(depth=np.zeros((4,32,48))))
        with self.assertRaises(ValueError):
            vp.depth(bad, self.src, self.cache, self.info, 4)
        self.assertFalse((self.cache/'manifest.json').exists())
        self.assertTrue((self.cache/'da3.pending').exists())

    def test_legacy_v2_cache(self):
        for i in range(9):
            np.save(self.cache/f'{i:04}.npy', np.ones((32,48), np.float16))
        out = self.root/'legacy.mp4'
        subprocess.run([sys.executable, SCRIPTS/'rain_clay.py', self.src, out, '--cache',
                        self.cache, '--cuts', '4', '--long-side', '96'], check=True)
        self.assertEqual(vp.inspect(out)['frames'],9)

    def test_reject_wrong_da3_source_and_mixed_v2(self):
        vp.depth(Da(), self.src, self.cache, self.info, 4)
        out = self.root/'rejected.mp4'
        cmd = [sys.executable, SCRIPTS/'rain_clay.py', self.src, out, '--cache',
               self.cache, '--cuts']
        for args in [['--model', 'other.onnx'], []]:
            if not args:
                manifest = self.cache/'manifest.json'
                data = json.loads(manifest.read_text())
                data['sha256'] = 'different'
                manifest.write_text(json.dumps(data))
            result = subprocess.run(cmd + args, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'Use the same source', result.stderr)
            self.assertFalse(out.exists())

    def test_nonexistent_id_and_duplicate_colors(self):
        vp.track(Sam(), self.src, self.masks, self.info, 'person')
        for colors in [['77=00FF00'], ['4=00FF00','9=00FF00']]:
            with self.assertRaises(ValueError):
                vp.paint(self.src, self.out, self.info, self.masks, colors)
        self.assertFalse(list(self.out.iterdir()))
