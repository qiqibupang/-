"""One confirmed shot per invocation. Local checkpoints only. No audio or uploads."""
import argparse
from contextlib import contextmanager, nullcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import cv2 as cv
import numpy as np


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def inspect(path):
    require(path.is_file(), 'Expected a local video')
    raw = subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'stream=avg_frame_rate,time_base:frame=best_effort_timestamp',
        '-of', 'json', str(path.resolve())])
    data = json.loads(raw)
    stream = data['streams'][0]
    fps = Fraction(stream['avg_frame_rate'])
    tick = Fraction(stream['time_base'])
    pts = [int(f['best_effort_timestamp']) for f in data['frames']]
    require(len(pts) > 0 and fps > 0 and tick > 0, 'Invalid timebase')
    step = 1 / (fps * tick)
    require(all(a < b for a, b in zip(pts, pts[1:])) and
            all(abs(t - pts[0] - i * step) <= 1 for i, t in enumerate(pts)),
            'Use a verified CFR copy with frame mapping')
    return {'sha256': digest(path), 'fps': str(fps), 'frames': len(pts)}


@contextmanager
def video(path):
    cap = cv.VideoCapture(str(path))
    try:
        require(cap.isOpened(), 'Cannot open video')
        yield cap
    finally:
        cap.release()


def frame(cap):
    ok, im = cap.read()
    require(ok, 'Unexpected end of video')
    return im


def image(path, im):
    require(cv.imwrite(str(path), im), f'Cannot write {path.name}')


def save(directory, metadata):
    (directory / 'manifest.json').write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding='utf-8')


def track(predictor, src, out, info, text):
    """Use SAM 3.0 video API. Keep IDs local to this session and shot."""
    with tempfile.TemporaryDirectory() as temp, video(src) as cap:
        for i in range(info['frames']):
            im = frame(cap)
            image(Path(temp) / f'{i:08}.jpg', im)
        shape = im.shape[:2]
        sid = predictor.handle_request(request=dict(
            type='start_session', resource_path=temp))['session_id']
        seen, tracks = set(), {}
        try:
            predictor.handle_request(request=dict(type='add_prompt', session_id=sid,
                                                   frame_index=0, text=text))
            for response in predictor.handle_stream_request(request=dict(
                    type='propagate_in_video', session_id=sid, propagation_direction='forward',
                    start_frame_index=0)):
                i, batch = int(response['frame_index']), response['outputs']
                require(i not in seen and 0 <= i < info['frames'], 'Invalid SAM frame order')
                seen.add(i)
                ids, masks = batch['out_obj_ids'], batch['out_binary_masks']
                require(len(ids) == len(masks), 'Unmatched mask count')
                for oid, mask in zip(ids, masks):
                    key = str(int(oid))
                    mask = np.asarray(mask)
                    if mask.ndim == 3 and mask.shape[0] == 1:
                        mask = mask[0]
                    require(mask.shape == shape and np.isfinite(mask).all(), 'Invalid SAM mask')
                    if not mask.any():
                        continue
                    folder = out / key
                    folder.mkdir(exist_ok=True)
                    image(folder / f'{i:06}.png', (mask != 0).astype('uint8') * 255)
                    tracks.setdefault(key, []).append(i)
        finally:
            predictor.handle_request(request=dict(type='close_session', session_id=sid))
    require(len(seen) == info['frames'], 'Incomplete tracking session')
    require(tracks, 'No foreground found for this prompt')
    save(out, dict(info, kind='sam3', prompt=text, tracks=tracks))


def depth(model, src, out, info, window):
    """Align overlapping DA3 windows by median depth ratio; store near-high maps."""
    marker = out / 'da3.pending'
    marker.touch(exist_ok=False)
    n = info['frames']
    samples = []
    images, prior, groups = [], None, []
    with video(src) as cap:
        start = 0
        while start < n:
            end = min(n, start + window)
            while len(images) < end - start:
                images.append(cv.cvtColor(frame(cap), cv.COLOR_BGR2RGB))
            pred = model.inference(image=images, process_res_method='upper_bound_resize')
            z = np.array(pred.depth, dtype=np.float32, copy=True)
            require(z.ndim == 3 and len(z) == len(images) and np.isfinite(z).all()
                    and np.all(z > 0), 'Expected positive finite DA3 depths')
            overlap = 0 if prior is None else len(prior)
            scale = 1.0
            if overlap:
                require(prior.shape == z[:overlap].shape, 'Depth size changed')
                scale = float(np.median(prior / z[:overlap]))
                z *= scale
            require(np.isfinite(z).all() and np.all(z > 0), 'Invalid aligned depth')
            h, w = images[0].shape[:2]
            groups.append(dict(start=start, end=end, scale=scale, overlap=overlap,
                               depth_size=list(z.shape[1:])))
            pose = {k: np.asarray(getattr(pred, k)) for k in ('intrinsics', 'extrinsics')
                    if getattr(pred, k, None) is not None}
            if pose:
                require(all(len(v) == len(z) and np.isfinite(v).all() for v in pose.values()),
                        'Invalid camera arrays')
                np.savez(out / f'camera_{start:06}.npz', **pose)
            for j in range(overlap, len(z)):
                # Store near-high depth near the network resolution, with source aspect.
                ratio = min(1., max(z.shape[1:]) / max(w, h))
                dims = (max(1, round(w * ratio)), max(1, round(h * ratio)))
                inv = cv.resize(1 / z[j], dims, interpolation=cv.INTER_LINEAR)
                samples.append(inv[::8, ::8].copy())
                require(np.isfinite(inv).all(), 'Nonfinite inverse depth')
                np.save(out / f'{start+j:04}.npy', inv)
            if end == n:
                break
            shared = min(2, window - 1)
            prior, images, start = z[-shared:].copy(), images[-shared:], end - shared
    limits = np.percentile(np.concatenate([a.ravel() for a in samples]), [1.5, 98.5])
    save(out, dict(info, kind='da3', windows=groups, format='inverse_depth',
                   limits=limits.tolist()))
    marker.unlink()


def paint(src, out, info, masks, colors, clay=None):
    meta = json.loads((masks / 'manifest.json').read_text(encoding='utf-8'))
    require(meta['kind'] == 'sam3' and all(meta[k] == v for k, v in info.items()),
            'Masks belong to another video or sequence')
    palette = {}
    for spec in colors:
        key, rgb = spec.split('=')
        require(key.isascii() and key.isdecimal() and key in meta['tracks'] and key not in palette,
                'Select a unique verified object ID')
        color = bytes.fromhex(rgb)
        require(len(color) == 3 and color not in palette.values(), 'Use distinct RRGGBB colors')
        palette[key] = color
    visible = {k: set(v) for k, v in meta['tracks'].items()}
    require(all(k.isascii() and k.isdecimal() for k in visible), 'Invalid object ID')
    if clay:
        ref = inspect(clay)
        require(all(ref[k] == info[k] for k in ('frames', 'fps')), 'Clay timing mismatch')
    review = []
    with video(src) as cap, (video(clay) if clay else nullcontext()) as light:
        for i in range(info['frames']):
            raw = frame(cap)
            result = raw.copy()
            shape = raw.shape[:2]
            shade = None
            if light is not None:
                gray = cv.cvtColor(frame(light), cv.COLOR_BGR2GRAY)
                require(abs(gray.shape[1] / gray.shape[0] * shape[0] / shape[1] - 1) < .02,
                        'Clay aspect mismatch')
                shade = cv.resize(gray, shape[::-1]).astype('float32') / 255
            occupied, conflict = np.zeros(shape, bool), np.zeros(shape, bool)
            missing = []
            for key, color in palette.items():
                if i not in visible[key]:
                    missing.append(key)
                    continue
                m = cv.imread(str(masks / key / f'{i:06}.png'), cv.IMREAD_GRAYSCALE)
                require(m is not None and m.shape == shape, 'Bad or missing mask')
                active = m > 127
                conflict |= occupied & active
                occupied |= active
                bgr = np.array(list(color)[::-1], dtype=np.uint8)
                result[active] = bgr if shade is None else bgr * (.25 + .75 * shade[active, None])
            # A protected ID wins even when its mask overlaps the target.
            for key in visible.keys() - palette.keys():
                if i in visible[key]:
                    other = cv.imread(str(masks / key / f'{i:06}.png'), cv.IMREAD_GRAYSCALE)
                    require(other is not None and other.shape == shape, 'Missing protected mask')
                    conflict |= occupied & (other > 127)
            result[conflict] = raw[conflict]
            if missing or conflict.any():
                review.append(dict(frame=i, missing=missing, overlap_pixels=int(conflict.sum())))
            image(out / f'{i:06}.png', result)
    save(out, dict(info, kind='preview', selected=colors, review=review))
    print('Review flagged frames:', len(review))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='mode', required=True)
    sam, da, color = [commands.add_parser(k) for k in ('sam3', 'da3', 'paint')]
    for cmd in (sam, da, color):
        cmd.add_argument('input', type=Path)
        cmd.add_argument('output', type=Path, help='new directory for one CFR shot')
    sam.add_argument('--checkpoint', type=Path, required=True)
    sam.add_argument('--text', default='person')
    da.add_argument('--model', type=Path, required=True, help='local DA3 model folder')
    da.add_argument('--window', type=int, default=8)
    da.add_argument('--device', choices=['cuda', 'cpu'], default='cuda')
    color.add_argument('--masks', type=Path, required=True)
    color.add_argument('--colors', nargs='+', required=True, help='ID=RRGGBB ...')
    color.add_argument('--clay', type=Path)
    a = p.parse_args()
    require(not a.output.exists(), 'Use a fresh directory')
    info = inspect(a.input)
    if a.mode == 'sam3':
        require(a.checkpoint.is_file() and a.text.strip(), 'Provide checkpoint and prompt')
        from sam3.model_builder import build_sam3_video_predictor
        pred = build_sam3_video_predictor(checkpoint_path=str(a.checkpoint.resolve()), gpus_to_use=[0])
        try:
            a.output.mkdir(parents=True)
            track(pred, a.input, a.output, info, a.text)
        finally:
            pred.shutdown()
    elif a.mode == 'da3':
        require(a.model.is_dir() and (a.model / 'config.json').is_file() and a.window >= 3,
                'Provide local DA3 directory and window >= 3')
        from depth_anything_3.api import DepthAnything3
        net = DepthAnything3.from_pretrained(str(a.model.resolve()), local_files_only=True)
        net = net.to(a.device).eval()
        a.output.mkdir(parents=True)
        depth(net, a.input, a.output, info, a.window)
    else:
        a.output.mkdir(parents=True)
        paint(a.input, a.output, info, a.masks, a.colors, a.clay)


if __name__ == '__main__':
    main()
