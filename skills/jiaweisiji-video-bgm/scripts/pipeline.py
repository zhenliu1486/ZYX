#!/usr/bin/env python3
"""Build, review and render one piece with music-skill.

python pipeline.py review  PIECE_DIR            # run compose.py, validate, print the review's open questions
python pipeline.py render  PIECE_DIR [--name r1] # render a round; then run sync_check.py on PIECE_DIR/r1/render
Answer review questions by adding 'id: reason' lines to decisions in compose.py (or by fixing the notes), then review again.
Config: --config, else $MUSIC_SKILL_CONFIG, else ~/.music-skill/local-config.studio.json (with the orchestra/band banks)."""
import argparse, os, shutil, subprocess, sys
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['review', 'render']); ap.add_argument('piece'); ap.add_argument('--name', default='r1'); ap.add_argument('--config')
a = ap.parse_args()
S = Path(os.environ.get('MUSIC_SKILL_SCRIPTS', str(Path.home() / '.music-skill' / 'music-skill' / 'skills' / 'music-production' / 'scripts'))).expanduser()
cfg = a.config or os.environ.get('MUSIC_SKILL_CONFIG') or str(Path.home() / '.music-skill' / 'local-config.studio.json')
d = Path(a.piece).resolve(); py = sys.executable
ENV = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parent) + os.pathsep + os.environ.get('PYTHONPATH', ''))
def run(*c): return subprocess.run([str(x) for x in c], cwd=d, text=True, capture_output=True, env=ENV)
r = run(py, 'compose.py'); print(r.stdout.strip() or r.stderr.strip())
if r.returncode: sys.exit(1)
r = run(py, S / 'studio.py', 'validate', 'song.json'); print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr)
if 'ERROR' in r.stdout + r.stderr: sys.exit(1)
if a.cmd == 'review':
    shutil.rmtree(d / 'rv', ignore_errors=True)
    r = run(py, S / 'studio.py', 'review', 'song.json', '--output', 'rv', '--config', cfg); out = r.stdout
    print(out[out.find('Plan:'):out.find('Style')] if 'Plan:' in out else out[-3000:])
else:
    shutil.rmtree(d / a.name, ignore_errors=True)
    r = run(py, S / 'studio.py', 'round', 'song.json', '--config', cfg, '--output', a.name)
    print('\n'.join(l for l in (r.stdout + r.stderr).splitlines() if 'PASS' in l or 'FAIL' in l or 'ERROR' in l) or (r.stdout + r.stderr)[-2000:])
    print('master:', d / a.name / 'render' / 'master.wav')
