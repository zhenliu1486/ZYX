#!/usr/bin/env python3
"""card-drift.py — 技能卡漂移检测：上游描述改了，卡片就该复核。

为什么需要：技能卡是本仓库里唯一"手工维护、又被路由依赖"的东西。上游技能改一次
description，卡片里写的"做什么 / 不做什么"就可能过期；卡片过期比没有卡片更糟——
它会让路由自信地走错路，而且没有任何报错。

做法：发卡片时记录一次指纹（上游 name+description 的哈希 + 卡片文本的哈希），
之后每次检查都重算。两类信号：
  upstream  上游描述变了 → 卡片可能过期，需要人工复核
  card      卡片文本变了但没更新指纹 → 说明改过卡片，记得 --update

用法：
  card-drift.py              # 检查（有漂移退出码 1）
  card-drift.py --update     # 建立/更新指纹基线（发版前跑一次）
  card-drift.py --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ZYX = os.path.dirname(HERE)
MANIFEST = os.path.join(ZYX, "deps", "manifest.json")
LOCK = os.path.join(ZYX, "deps", "cards.lock.json")


def sha(s: str, n: int = 12) -> str:
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:n]


def installed_dirs() -> list[str]:
    """沿用宿主探测，但不依赖 route.py（避免循环导入）。"""
    roots = []
    home = os.path.expanduser("~")
    for rel in (".doubao/agent_mode/workspace/.user_skills", ".doubao/agent_mode/workspace/.skills",
                ".claude/skills", ".codex/skills"):
        p = os.path.join(home, rel)
        if os.path.isdir(p):
            roots.append(p)
    return roots


def read_meta(dirname: str) -> tuple[str, str] | None:
    for root in installed_dirs():
        sp = os.path.join(root, dirname, "SKILL.md")
        if not os.path.isfile(sp):
            continue
        raw = open(sp, encoding="utf-8", errors="replace").read()
        name, desc = dirname, ""
        if raw.startswith("---"):
            end = raw.find("\n---", 3)
            head = raw[3:end] if end > 0 else ""
            for line in head.splitlines():
                if line.startswith("name:"):
                    name = line.split(":", 1)[1].strip().strip('"').strip("'")
                elif line.startswith("description:"):
                    desc = line.split(":", 1)[1].strip().strip('"').strip("'")
        return name, desc
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="技能卡漂移检测")
    ap.add_argument("--update", action="store_true", help="重写指纹基线")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    deps = json.load(open(MANIFEST, encoding="utf-8")).get("dependencies", [])
    cards = {d["dir"]: d.get("card", "") for d in deps if d.get("card")}
    old = {}
    if os.path.exists(LOCK):
        try:
            old = json.load(open(LOCK, encoding="utf-8")).get("entries", {})
        except ValueError:
            old = {}

    entries, drift = {}, []
    for dirname, card in sorted(cards.items()):
        meta = read_meta(dirname)
        if meta is None:
            entries[dirname] = {"desc_sha": None, "card_sha": sha(card), "note": "not installed"}
            continue
        name, desc = meta
        d_sha = sha(name + "\n" + desc)
        entries[dirname] = {"desc_sha": d_sha, "card_sha": sha(card),
                            "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        prev = old.get(dirname)
        if prev and prev.get("desc_sha") and prev["desc_sha"] != d_sha:
            drift.append((dirname, "upstream", "上游描述已变更，卡片需复核"))
        elif prev and prev.get("card_sha") and prev["card_sha"] != sha(card):
            drift.append((dirname, "card", "卡片已改动，指纹未更新（--update）"))

    if args.update:
        json.dump({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "entries": entries},
                  open(LOCK, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"已更新指纹基线：{len(entries)} 张卡片 → {LOCK}")
        return 0

    if not old:
        print("还没有基线，先跑 card-drift.py --update")
        return 1

    if args.json:
        print(json.dumps({"drift": [{"dir": d, "kind": k, "why": w} for d, k, w in drift]},
                         ensure_ascii=False, indent=2))
    else:
        print(f"卡片 {len(entries)} 张，基线 {len(old)} 条")
        if drift:
            for d, k, w in drift:
                print(f"  ⚠ {d:28s} [{k}] {w}")
        else:
            print("  ✅ 无漂移")
    return 1 if drift else 0


if __name__ == "__main__":
    sys.exit(main())