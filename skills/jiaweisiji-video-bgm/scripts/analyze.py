#!/usr/bin/env python3
"""Turn a video into what a language model can read before scoring it.

    python analyze.py VIDEO OUTDIR [--fps 2]

Writes OUTDIR/analysis.json   duration, cut times, per-0.25 s motion and brightness, peaks of motion
       OUTDIR/frames/t_XX.XX.jpg  frames every 1/fps s (look at them)
       OUTDIR/strip.jpg        all frames on one sheet, time-stamped
"""
import argparse, json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=width,height,r_frame_rate',
                          '-select_streams', 'v:0', '-of', 'json', path], capture_output=True, text=True).stdout
    j = json.loads(out)
    return float(j['format']['duration'])


def gray_stream(path, w=96, h=54, fps=8):
    cmd = ['ffmpeg', '-v', 'error', '-i', path, '-vf', f'fps={fps},scale={w}:{h},format=gray', '-f', 'rawvideo', '-']
    raw = subprocess.run(cmd, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32), fps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video'); ap.add_argument('outdir'); ap.add_argument('--fps', type=float, default=2.0)
    a = ap.parse_args()
    os.makedirs(f'{a.outdir}/frames', exist_ok=True)
    dur = probe(a.video)

    g, gf = gray_stream(a.video)
    diff = np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))                      # motion between frames
    hist = [np.histogram(f, 32, (0, 255))[0] / f.size for f in g]
    hd = np.array([np.abs(hist[i + 1] - hist[i]).sum() for i in range(len(hist) - 1)])
    cuts = [round((i + 1) / gf, 2) for i in range(len(hd)) if hd[i] > 0.5 and diff[i] > 12]
    motion = [round(float(x), 2) for x in diff]
    bright = [round(float(f.mean()), 1) for f in g]
    # peaks of motion (smoothed), at least 1.5 s apart
    sm = np.convolve(diff, np.ones(4) / 4, 'same')
    peaks = []
    for i in np.argsort(-sm):
        t = (i + 1) / gf
        if sm[i] < np.median(sm) * 1.6:
            break
        if all(abs(t - p) >= 1.5 for p in peaks):
            peaks.append(round(t, 2))
        if len(peaks) >= 8:
            break

    step = 1.0 / a.fps
    times = list(np.arange(0, dur - 0.05, step))
    for t in times:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', a.video, '-frames:v', '1',
                        '-vf', 'scale=480:-2', f'{a.outdir}/frames/t_{t:05.2f}.jpg'])
    # contact strip
    font = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', 18)
    tw, th, cols = 240, 135, 8
    rows = (len(times) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (tw + 4) + 4, rows * (th + 4) + 4), 'black')
    d = ImageDraw.Draw(sheet)
    for k, t in enumerate(times):
        im = Image.open(f'{a.outdir}/frames/t_{t:05.2f}.jpg').resize((tw, th))
        x, y = 4 + (k % cols) * (tw + 4), 4 + (k // cols) * (th + 4)
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + 62, y + 22], fill='black'); d.text((x + 4, y), f'{t:.1f}s', fill='white', font=font)
    sheet.save(f'{a.outdir}/strip.jpg', quality=85)
    res = {'video': os.path.abspath(a.video), 'duration': round(dur, 3), 'cuts': cuts, 'motion_peaks': sorted(peaks),
           'motion_8fps': motion, 'brightness_8fps': bright, 'frame_step_s': step}
    json.dump(res, open(f'{a.outdir}/analysis.json', 'w'), indent=1)
    print(json.dumps({k: res[k] for k in ('duration', 'cuts', 'motion_peaks')}))
    m = np.array(motion)
    print('motion per second:', [round(float(m[int(i * gf):int((i + 1) * gf)].mean()), 1) for i in range(int(dur))])


if __name__ == '__main__':
    main()
