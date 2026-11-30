#!/usr/bin/env python3
"""drift-check.py — 仓库技能 ↔ 安装副本 漂移检测。

为什么有它：同一份技能会在「git 仓库 / GitHub 远端 / 本机安装目录」三处同时存在，
靠人眼比对必然漏（曾出现安装副本比仓库新两个版本、旧目录 persona-hub 复活）。

用法：
  drift-check.py [--dir <skills 目录>] [--quiet]
  （不给 --dir 时检查全部已装 zyx 的宿主目录，逐一报告）

判定：
  一致          内容相同
  仓库较新      差异文件里仓库侧 mtime 更晚 → 应该重装
  安装副本较新  差异文件里安装侧 mtime 更晚 → 有改动没回搬进仓库（最危险，先回搬再推）
  未安装        仓库有、目标没有
  多出          目标里有一份仓库没有的同名技能

退出码：0 全部一致；1 存在需要处理的情况；2 用法/环境错误。
"""
import filecmp
import json
import os
import sys

ZYX_DIR = os.environ.get("ZYX_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(os.path.dirname(ZYX_DIR))
SKILLS = os.path.join(REPO, "skills")
MANIFEST = os.path.join(ZYX_DIR, "deps", "manifest.json")
IGNORE = {"state", "__pycache__", ".git", ".DS_Store"}


def declared() -> tuple[list[str], list[str], dict[str, list[str]]]:
    """返回 (安装清单, 退役清单, 每个技能要忽略的镜像子路径)。"""
    data = json.load(open(MANIFEST, encoding="utf-8"))
    bundled = [d["dir"] for d in data.get("dependencies", [])
               if d.get("source") == "bundled" and d.get("dir")]
    retired = [r.get("dir") for r in data.get("retired", []) if r.get("dir")]
    mirrors: dict[str, list[str]] = {}
    for dep in data.get("dependencies", []):
        m = dep.get("mirror") or {}
        if dep.get("dir") and m.get("from") and m.get("to"):
            mirrors.setdefault(dep["dir"], []).append(m["to"])
    return ["zyx"] + bundled, retired, mirrors


def newest_mtime(root: str) -> float:
    m = 0.0
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in IGNORE]
        for f in files:
            try:
                m = max(m, os.path.getmtime(os.path.join(base, f)))
            except OSError:
                pass
    return m


def differing_dirs(a: str, b: str) -> list[str]:
    out: list[str] = []
    cmp = filecmp.dircmp(a, b, ignore=list(IGNORE))
    stack = [cmp]
    while stack:
        c = stack.pop()
        for name in c.left_only:
            p = os.path.join(c.left, name)
            if os.path.isdir(p):
                out.append(os.path.relpath(p, a) + "/")
            else:
                out.append(os.path.relpath(p, a))
        for name in c.right_only:
            p = os.path.join(c.right, name)
            if os.path.isdir(p):
                out.append(os.path.relpath(p, b) + "/")
            else:
                out.append(os.path.relpath(p, b))
        for name in c.diff_files:
            out.append(os.path.relpath(os.path.join(c.left, name), a))
        for name in c.funny_files:
            out.append(os.path.relpath(os.path.join(c.left, name), a))
        stack.extend(c.subdirs.values())
    return sorted(set(out))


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

    skills, retired, mirrors = declared()

    targets = [target] if target else []
    if not targets:
        import subprocess
        res = subprocess.run([sys.executable, os.path.join(ZYX_DIR, "scripts", "deps.py"), "host-dirs"],
                             capture_output=True, text=True)
        targets = [d for d in res.stdout.split() if os.path.isdir(os.path.join(d, "zyx"))]
    if not targets:
        print("  找不到已安装的 skills 目录，用 --dir 指定", file=sys.stderr)
        return 2

    total = 0
    if not quiet:
        print(f"  仓库：{SKILLS}")
    for t_dir in targets:
        if not quiet:
            print(f"  安装：{t_dir}")
        total += check_one(t_dir, skills, retired, mirrors, quiet)
        if not quiet:
            print()
    if total:
        print(f"  漂移检查：{total} 项需处理（{len(targets)} 个宿主目录）")
        return 1
    print(f"  漂移检查：{len(targets)} 个宿主目录与仓库一致")
    return 0


def check_one(target: str, skills: list[str], retired: list[str],
              mirrors: dict[str, list[str]], quiet: bool) -> int:
    need_action = 0

    for name in skills:
        src = os.path.join(SKILLS, name)
        dst = os.path.join(target, name)
        if not os.path.isdir(dst):
            print(f"  ⚠ {name}：未安装")
            need_action += 1
            continue
        diffs = differing_dirs(src, dst)
        skip = mirrors.get(name, [])
        if skip:
            diffs = [d for d in diffs if not any(d == s or d.startswith(s + "/") for s in skip)]
        if not diffs:
            print(f"  ✅ {name}：一致")
            continue
        repo_newer = newest_mtime(src) > newest_mtime(dst)
        side = "仓库较新 → 重装" if repo_newer else "安装副本较新 → 先回搬进仓库"
        print(f"  ❌ {name}：{len(diffs)} 处差异（{side}）")
        for d in diffs[:6]:
            print(f"       · {d}")
        if len(diffs) > 6:
            print(f"       · 其余 {len(diffs) - 6} 处略")
        need_action += 1

    # 退役目录残留
    for name in retired:
        if os.path.isdir(os.path.join(target, name)):
            print(f"  ❌ 退役目录 {name} 仍在安装目录（会与接任者抢触发词）")
            need_action += 1

    # 同名技能重复：不同目录里 frontmatter name 相同
    seen: dict[str, list[str]] = {}
    for entry in sorted(os.listdir(target)):
        p = os.path.join(target, entry, "SKILL.md")
        if not os.path.isfile(p):
            continue
        try:
            text = open(p, encoding="utf-8").read(2000)
        except OSError:
            continue
        for line in text.splitlines():
            if line.startswith("name:"):
                nm = line.split(":", 1)[1].strip().strip('"').strip("'")
                seen.setdefault(nm, []).append(entry)
                break
    for nm, dirs in seen.items():
        if len(dirs) > 1:
            print(f"  ❌ 同名技能重复：{nm} 出现在 {', '.join(dirs)}")
            need_action += 1

    return need_action


if __name__ == "__main__":
    sys.exit(main())
