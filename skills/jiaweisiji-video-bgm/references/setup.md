# 安装（第一次用时做一次）

本 Skill 的渲染引擎是 [music-skill](https://github.com/owoevan-dev/music-skill)（MIT 协议，owoevan-dev）。它负责把谱子用真实乐器采样渲染成音频。下面的步骤会把它和需要的音色库装到 `~/.music-skill/`，放在 Skill 目录之外。

## 1. 系统工具

- macOS：`brew install fluid-synth ffmpeg`
- Ubuntu / Debian：`sudo apt install fluidsynth ffmpeg libarchive-tools`
- Windows：不用另装，第 3 步的 bootstrap 会下载固定版本的 FluidSynth 和 FFmpeg。

Python 3.10 以上。

## 2. 取得 music-skill

```
git clone https://github.com/owoevan-dev/music-skill ~/.music-skill/music-skill
python3 -m venv ~/.music-skill/.venv
~/.music-skill/.venv/bin/pip install -r ~/.music-skill/music-skill/skills/music-production/requirements.txt
~/.music-skill/.venv/bin/pip install soundfile scipy pillow
```

（Windows 把 `.venv/bin/` 换成 `.venv\Scripts\`。）

## 3. 运行环境和基础音色

```
M=~/.music-skill/music-skill/skills/music-production/scripts
~/.music-skill/.venv/bin/python $M/bootstrap.py --system --no-surge --runtime ~/.music-skill/runtime --config ~/.music-skill/local-config.json
```

Windows 去掉 `--system`。

## 4. 本 Skill 用到的音色库（约 1.5–2 GB）

```
~/.music-skill/.venv/bin/python $M/fetch_soundbanks.py --config ~/.music-skill/local-config.json --runtime ~/.music-skill/runtime \
  --output ~/.music-skill/local-config.studio.json \
  --only vsco,vsco_strings,vsco_extra,iowa_brass,vcsl,vcsl_keys,rusty,bass_finger,bass_pick,fsbs_clean,fsbs_dist2,iowa_guitar,piano_osiris
```

每个文件都会按锁定的 SHA-256 校验，全部是 CC0 或同等授权的开源采样，见 `CREDITS.md`。

## 5. 自检

```
~/.music-skill/.venv/bin/python $M/studio.py doctor --config ~/.music-skill/local-config.studio.json
```

通过后，用 `~/.music-skill/.venv/bin/python` 运行本 Skill 的所有脚本。

## 路径约定

- music-skill 的 scripts 目录默认是 `~/.music-skill/music-skill/skills/music-production/scripts`，装在别处就设环境变量 `MUSIC_SKILL_SCRIPTS`。
- 配置文件默认 `~/.music-skill/local-config.studio.json`，也可以用 `MUSIC_SKILL_CONFIG` 或 `--config` 指定。
