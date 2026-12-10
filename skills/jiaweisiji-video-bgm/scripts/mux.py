#!/usr/bin/env python3
"""Put a rendered score under a video: loudness-matched, the last frame held while the music rings out, both faded.

    python mux.py VIDEO MUSIC OUT.mp4 [--end 20] [--fade 1.5] [--lufs -16] [--offset 0]
--end     total length of the result in seconds (default: the music's length, capped at video + 4 s)
--offset  seconds to delay the music against the picture (positive = later)
"""
import argparse, json, subprocess


def dur(p):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p],
                                capture_output=True, text=True).stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video'); ap.add_argument('music'); ap.add_argument('out')
    ap.add_argument('--end', type=float); ap.add_argument('--fade', type=float, default=1.5)
    ap.add_argument('--lufs', type=float, default=-16); ap.add_argument('--offset', type=float, default=0.0)
    ap.add_argument('--black', type=float, help='cut the picture to black at this second and let the music ring')
    a = ap.parse_args()
    vd, md = dur(a.video), dur(a.music)
    end = a.end or min(md + a.offset, vd + 4)
    hold = max(0.0, end - vd)
    # measure loudness for a linear two-pass normalisation
    m = subprocess.run(['ffmpeg', '-hide_banner', '-i', a.music, '-af', f'loudnorm=I={a.lufs}:TP=-1:LRA=20:print_format=json',
                        '-f', 'null', '-'], capture_output=True, text=True).stderr
    j = json.loads(m[m.rindex('{'):m.rindex('}') + 1])
    ln = (f"loudnorm=I={a.lufs}:TP=-1:LRA=20:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    delay = int(a.offset * 1000)
    af = (f"adelay={delay}|{delay}," if delay > 0 else '') + f"{ln},atrim=0:{end},afade=t=out:st={end - a.fade}:d={a.fade},aresample=48000"
    if a.black:
        vf = f"trim=0:{a.black},setpts=PTS-STARTPTS,tpad=stop_mode=add:stop_duration={end - a.black}:color=black,trim=0:{end},scale=1920:1080,fps=30,format=yuv420p"
    else:
        vf = (f"tpad=stop_mode=clone:stop_duration={hold}," if hold > 0 else '') + \
             f"trim=0:{end},fade=t=out:st={end - a.fade}:d={a.fade},scale=1920:1080,fps=30,format=yuv420p"
    cmd = ['ffmpeg', '-v', 'error', '-y', '-i', a.video, '-i', a.music, '-filter_complex',
           f'[0:v]{vf}[v];[1:a]{af}[a]', '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
           '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', a.out]
    subprocess.run(cmd, check=True)
    print(f'{a.out}: {end:.2f} s (picture {vd:.2f} s, held {hold:.2f} s)')


if __name__ == '__main__':
    main()
