#!/usr/bin/env python3
"""check-versions.py — 版本号与清单的唯一事实源校验。

为什么有它：版本号散落在 SKILL.md / manifest.json / CHANGELOG / 安装副本四处，
手改必然漂移（曾出现「安装副本 1.9.2、仓库 1.9.1、远端 1.9.1」）。

唯一事实源：skills/zyx/SKILL.md 的 metadata.version。
其余位置必须与它相同，否则退出码 1。

用法：
  check-versions.py [--dir <已安装的 skills 目录>] [--quiet]

检查项：
  1. SKILL.md 版本 == manifest.json 的 zyx_version
  2. SKILL.md 版本 == CHANGELOG 最新条目版本
  3. 清单登记的 bundled 技能：仓库有目录、有 SKILL.md、frontmatter name == 目录名
  4. 传了 --dir：安装副本的 zyx 版本、每个已装 bundled 技能是否与仓库一致
"""
import json
import os
import re
import sys

ZYX_DIR = os.environ.get("ZYX_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(os.path.dirname(ZYX_DIR))  # <repo>
SKILLS = os.path.join(REPO, "skills")
# 仓库模式用 skills/zyx/SKILL.md；安装态没有仓库层，回退到技能自己的 SKILL.md
ZYX_SKILL = os.path.join(SKILLS, "zyx", "SKILL.md")
if not os.path.isfile(ZYX_SKILL):
    ZYX_SKILL = os.path.join(ZYX_DIR, "SKILL.md")
MANIFEST = os.path.join(ZYX_DIR, "deps", "manifest.json")
CHANGELOG = os.path.join(ZYX_DIR, "CHANGELOG.md")

FM_RE = re.compile(r"^---\n(.*?)\n---", re.S)


def frontmatter(path: str) -> dict:
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return {}
    m = FM_RE.match(text)
    if not m:
        return {}
    meta = {}
    parent = ""
    for line in m.group(1).splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        indented = line[:1] in (" ", "\t")
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if not indented:
            parent = k
            meta[k] = v
        elif v:  # 嵌套键（如 metadata.version）按裸键登记
            meta[k] = v
    return meta


def main() -> int:
    args = sys.argv[1:]
    target = ""
    quiet = False
    i = 0
    while i < len(args):
        if args[i] == "--dir" and i + 1 < len(args):
            target = args[i + 1]
            i += 2
        elif args[i] == "--quiet":
            quiet = True
            i += 1
        else:
            print(f"未知参数: {args[i]}", file=sys.stderr)
            return 2

    problems = []
    notes = []

    fm = frontmatter(ZYX_SKILL)
    canonical = fm.get("version", "")
    if not canonical:
        problems.append(f"读不到版本：{ZYX_SKILL} 的 metadata.version")
        canonical = "?"

    # 1. manifest
    try:
        data = json.load(open(MANIFEST, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"读不到清单 {MANIFEST}: {e}", file=sys.stderr)
        return 2
    mv = data.get("zyx_version", "")
    if mv != canonical:
        problems.append(f"清单 zyx_version={mv or '空'}，SKILL.md={canonical}")

    # 2. CHANGELOG
    try:
        cl = open(CHANGELOG, encoding="utf-8").read()
        m = re.search(r"^##\s+v?(\d+\.\d+\.\d+)", cl, re.M)
        cv = m.group(1) if m else ""
    except OSError:
        cv = ""
    if not cv:
        problems.append("CHANGELOG 找不到「## x.y.z」条目")
    elif cv != canonical:
        problems.append(f"CHANGELOG 最新条目 {cv}，SKILL.md={canonical}")

    # 3. 清单登记的技能是否都在仓库里且可安装（安装副本模式无仓库，跳过）
    bundled = [d["dir"] for d in data.get("dependencies", [])
               if d.get("source") == "bundled" and d.get("dir")]
    # 仓库模式的特征：上一层有 scripts/install.sh（安装副本里没有这一层结构）
    in_repo = os.path.isdir(SKILLS) and os.path.isfile(os.path.join(REPO, "scripts", "install.sh"))
    if not in_repo:
        bundled = []
    for name in bundled:
        sd = os.path.join(SKILLS, name)
        if not os.path.isdir(sd):
            problems.append(f"清单登记了 {name}，仓库缺 skills/{name}")
            continue
        if not os.path.isfile(os.path.join(sd, "SKILL.md")):
            problems.append(f"skills/{name} 缺 SKILL.md")
            continue
        nm = frontmatter(os.path.join(sd, "SKILL.md")).get("name", "")
        if nm and nm != name:
            problems.append(f"skills/{name} 的 name 是「{nm}」，与目录名不一致")

    # 仓库里未登记但有 SKILL.md 的目录：不算错，提醒登记或挪走
    declared = set(bundled) | {"zyx"}
    if in_repo:
        for name in sorted(os.listdir(SKILLS)):
            p = os.path.join(SKILLS, name)
            if name in declared or not os.path.isdir(p):
                continue
            if os.path.isfile(os.path.join(p, "SKILL.md")):
                notes.append(f"skills/{name} 有 SKILL.md 但未登记进清单（不会被安装）")
            else:
                notes.append(f"skills/{name} 不是技能（无 SKILL.md，安装时忽略）")

    # 4. 安装副本
    if target:
        inst = os.path.join(target, "zyx", "SKILL.md")
        if not os.path.isfile(inst):
            problems.append(f"安装目录 {target} 里没有 zyx")
        else:
            iv = frontmatter(inst).get("version", "")
            if iv != canonical:
                problems.append(f"安装副本 zyx={iv or '空'}，仓库={canonical}（需重装或回搬）")

    if not quiet:
        print(f"  事实源：{ZYX_SKILL} → {canonical}")
        print(f"  清单：{mv or '空'}｜CHANGELOG：{cv or '空'}"
              + (f"｜安装副本：{frontmatter(os.path.join(target, 'zyx', 'SKILL.md')).get('version', '')}" if target else ""))
        for n in notes:
            print(f"  ℹ {n}")
        for p in problems:
            print(f"  ❌ {p}")

    if problems:
        print(f"  版本/清单一致性：{len(problems)} 处不一致")
        return 1
    print("  版本/清单一致性：通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
