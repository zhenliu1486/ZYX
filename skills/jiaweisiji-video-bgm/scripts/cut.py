#!/usr/bin/env python3
"""Cut shots into one 1080p30 edit: python cut.py OUT.mp4 SRC:IN:DUR [SRC:IN:DUR ...]"""
import subprocess, sys, tempfile, os
out, shots = sys.argv[1], sys.argv[2:]
tmp = tempfile.mkdtemp(); parts = []; cum = 0.0
for k, s in enumerate(shots):
    src, t0, d = s.rsplit(':', 2)
    n = round((cum + float(d)) * 30) - round(cum * 30); cum += float(d)
    p = f'{tmp}/{k}.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', t0, '-i', src, '-frames:v', str(n), '-an', '-vf',
                    'scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,format=yuv420p',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', p], check=True)
    parts.append(p)
lst = f'{tmp}/l.txt'; open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', out], check=True)
print(out, subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', out], capture_output=True, text=True).stdout.strip())
