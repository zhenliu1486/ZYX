#!/usr/bin/env python3
"""Mix a voice (from a video or audio file) over a music bed, ducking the bed while anyone speaks.

python voice_duck.py --voice talk.mkv --music r1/render/master.wav --out mix.wav --length 72.5 \
    --seg 2.0:16.5@3.0 --seg 18.8:34.0@17.9   [--duck 11 --voice-rms -19 --hold 0.8]
Each --seg is SRC_START:SRC_END@TIMELINE_START (seconds). Voice is normalised to --voice-rms dBFS while active;
the bed drops --duck dB while speech is active and for --hold seconds after it, with a smooth 0.25 s ramp."""
import argparse, subprocess
import numpy as np, soundfile as sf
from scipy.ndimage import uniform_filter1d
ap = argparse.ArgumentParser()
ap.add_argument('--voice', required=True); ap.add_argument('--music', required=True); ap.add_argument('--out', required=True)
ap.add_argument('--length', type=float, required=True); ap.add_argument('--seg', action='append', required=True)
ap.add_argument('--duck', type=float, default=11); ap.add_argument('--voice-rms', type=float, default=-19); ap.add_argument('--hold', type=float, default=0.8)
ap.add_argument('--fadeout', type=float, default=2.5)
a = ap.parse_args(); sr = 48000; N = int(a.length * sr)
def load(f):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '2', '-ar', str(sr), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
v, m = load(a.voice), load(a.music)
voice = np.zeros((N, 2))
for s in a.seg:
    src, at = s.split('@'); s0, s1 = map(float, src.split(':')); seg = v[int(s0 * sr):int(s1 * sr)].copy()
    f = int(0.04 * sr); seg[:f] *= np.linspace(0, 1, f)[:, None]; seg[-f:] *= np.linspace(1, 0, f)[:, None]
    i0 = int(float(at) * sr); n = min(len(seg), N - i0); voice[i0:i0 + n] += seg[:n]
w = int(0.05 * sr); n = N // w; frames = voice[:n * w].mean(1).reshape(n, w)
act = np.sqrt((frames ** 2).mean(1)) > 10 ** (-42 / 20)
voice *= 10 ** (a.voice_rms / 20) / np.sqrt((frames[act] ** 2).mean())
hold = np.convolve(act.astype(float), np.ones(max(1, int(a.hold / 0.05))), 'full')[:n] > 0
g = np.repeat(np.where(hold, 10 ** (-a.duck / 20), 1.0), w); g = np.concatenate([g, np.ones(N - len(g))]); g = uniform_filter1d(g, int(0.25 * sr))
music = np.zeros((N, 2)); L = min(N, len(m)); music[:L] = m[:L]
mix = voice + music * g[:, None] * 10 ** (-1 / 20)
fo = int(a.fadeout * sr); mix[-fo:] *= np.linspace(1, 0, fo)[:, None]; mix /= max(1, np.abs(mix).max() / 0.89)
sf.write(a.out, mix, sr, subtype='PCM_24'); print('wrote', a.out)
