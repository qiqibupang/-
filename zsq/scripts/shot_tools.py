"""Local shot planning helpers. No uploads, provider calls or media writes."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess

PITFALLS = Path(__file__).resolve().parents[1] / 'subskills/zsq-ai-production/references/pitfalls.md'


def detect(path, threshold, ffmpeg):
    if not 0.000001 <= threshold < 1:
        raise ValueError('expected 0.000001 <= threshold < 1')
    video = Path(path).resolve(strict=True)
    if not video.is_file():
        raise ValueError('expected local video file')
    filters = ("setpts=PTS-STARTPTS,scale=320:-2,format=rgb24,"
               f"select='gt(scene,{threshold:.10f})',metadata=print:file=-")
    result = subprocess.run(
        [ffmpeg, '-nostdin', '-v', 'error', '-xerror', '-i', str(video),
         '-map', '0:v:0', '-an', '-vf', filters, '-f', 'null', '-'],
        capture_output=True, text=True, errors='replace')
    if result.returncode:
        raise ValueError(result.stderr[-500:] or 'video decode failed')
    cuts = []
    for line in result.stdout.splitlines():
        if 'pts_time:' in line:
            cuts.append({'seconds': float(line.split('pts_time:')[1].split()[0])})
        elif line.startswith('lavfi.scene_score='):
            cuts[-1]['score'] = float(line.split('=')[1])
    for i, item in enumerate(cuts):
        t = item['seconds']
        item['close_pair'] = any(abs(t - other['seconds']) <= .20
                                 for other in cuts[max(i-1, 0):i+2] if other is not item)
    return {'candidate_cuts': cuts, 'confirmed': False}


def recall(words, project=None):
    terms = {word.strip().casefold() for word in words if word.strip()}
    if not terms:
        raise ValueError('provide search terms')
    hits = {}
    for source in [PITFALLS] + ([Path(project)] if project else []):
        for line in source.read_text(encoding='utf-8-sig').splitlines():
            if not line.startswith('- [') or '→' not in line or '待验证' in line:
                continue
            score = sum(term in line.casefold() for term in terms)
            if score:
                hits.setdefault(line, (source == PITFALLS, score))
    return sorted(hits, key=hits.get, reverse=True)[:3]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def plan(data):
    """Group consecutive eligible shots. A group is a proposal, never authorization."""
    assets, shots = data['assets'], data['shots']
    require(isinstance(assets, dict) and isinstance(shots, list) and shots, 'invalid assets/shots')
    limit = data.get('max_seconds')
    multi = data.get('multi', False)
    require(type(multi) is bool and (limit is None or positive(limit)), 'invalid limits')
    require(not multi or limit is not None, 'multi requires max_seconds')
    groups, keep, issues, seen = [], [], [], set()
    previous = None
    for shot in shots:
        sid, status = shot['id'], shot['status']
        require(isinstance(sid, str) and sid.strip() and sid not in seen, 'missing or duplicate id')
        seen.add(sid)
        require(status in ('locked', 'reuse', 'pending', 'review', 'new', 'retake'), sid + ': status')
        if status not in ('new', 'retake'):
            keep.append({'id': sid, 'status': status})
            previous = None
            continue
        duration, refs, scene = shot['seconds'], shot['refs'], shot['scene']
        require(positive(duration) and isinstance(refs, list) and isinstance(scene, str)
                and scene.strip(), sid + ': invalid shot')
        require(type(shot.get('join', False)) is bool, sid + ': invalid join')
        require(all(isinstance(r, str) and r.strip() for r in refs), sid + ': invalid asset id')
        needs = shot.get('needs', [])
        require(isinstance(needs, list) and all(isinstance(n, str) and n.strip() for n in needs),
                sid + ': invalid needs')
        required = {n.strip().casefold() for n in needs}
        roles, errors, chosen = {}, [], []
        for ref in dict.fromkeys(refs):
            assigned = assets.get(ref)
            if not isinstance(assigned, list) or not assigned:
                errors.append(f'{ref}: outside allowed assets or missing role')
                continue
            require(all(isinstance(r, str) and r.strip() for r in assigned), sid + ': empty role')
            usable = {r.strip().casefold() for r in assigned}
            if required:
                usable &= required
            if not usable:
                continue
            chosen.append(ref)
            for role in sorted(usable):
                if roles.setdefault(role, ref) != ref:
                    errors.append(f'{role}: {roles[role]} vs {ref}')
        for missing in sorted(required - roles.keys()):
            errors.append(f'missing role: {missing}')
        if limit and duration > limit:
            errors.append('over duration limit')
        if errors:
            issues.append({'id': sid, 'issues': errors})
            previous = None
            continue
        key = (scene, tuple(chosen), tuple(sorted(roles.items())))
        if (multi and status == 'new' and shot.get('join') and key == previous
                and groups[-1]['seconds'] + duration <= limit):
            groups[-1]['ids'].append(sid)
            groups[-1]['seconds'] += duration
        else:
            groups.append({'ids': [sid], 'seconds': duration, 'refs': chosen, 'roles': roles})
        previous = key if status == 'new' else None
    return {'proposals': groups, 'excluded': keep, 'review': issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    cuts = modes.add_parser('cuts')
    cuts.add_argument('video')
    cuts.add_argument('--threshold', type=float, default=.30)
    cuts.add_argument('--ffmpeg', default='ffmpeg')
    search = modes.add_parser('recall')
    search.add_argument('words', nargs='+')
    search.add_argument('--project')
    modes.add_parser('plan').add_argument('ledger', type=Path)
    args = parser.parse_args()
    try:
        if args.mode == 'cuts':
            out = detect(args.video, args.threshold, args.ffmpeg)
        elif args.mode == 'recall':
            out = recall(args.words, args.project)
        else:
            out = plan(json.loads(args.ledger.read_text(encoding='utf-8-sig')))
        print(json.dumps(out, ensure_ascii=False, indent=2))
        if args.mode == 'plan' and out['review']:
            raise SystemExit(2)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
