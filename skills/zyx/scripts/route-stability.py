#!/usr/bin/env python3
"""route-stability.py — 变体稳定性测试。

测的不是"答对没有"，而是"同一句话换个说法，路由会不会跳"。

为什么需要它：BM25 靠字面重合，用户把"复盘"说成"总结"、把"作品"说成"视频"、
加一句"那个，麻烦问下"，向量就变了。评测集里每条只写一种说法，测不出这个脆弱性。
一个只在原句上正确的路由器，在真实对话里的实际命中率远低于评测分数。

三种扰动（都不改变语义）：
  filler   去掉/加上口语填充词
  synonym  同义替换（维护在 SYNONYMS 里，可扩展）
  noise    前后加语气词、标点、谢谢

用法：
  route-stability.py                 # 基础集 + 对抗集
  route-stability.py --suite basic
  route-stability.py --min-stable 0.80
退出码：0 达标；1 未达标；2 错误。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EVALS = os.path.join(os.path.dirname(HERE), "evals")
ROUTE = os.path.join(HERE, "route.py")

SUITES = {
    "basic": "routing-cases.jsonl",
    "adversarial": "routing-adversarial.jsonl",
    "holdout": "routing-holdout-adversarial.jsonl",
    "holdout2": "routing-holdout-2.jsonl",
}

FILLERS = ["帮我", "请", "麻烦", "一下", "就是", "那个", "这个", "我想", "能不能", "可以", "稍微"]

# 只做"确实等价"的替换，避免把语义改掉后反过来冤枉路由器
SYNONYMS = [
    ("回一下", "回复一下"), ("看看", "看一下"), ("看下", "看一下"),
    ("整理成", "汇总成"), ("做个", "做一份"), ("弄个", "做一份"),
    ("作品", "视频"), ("短片", "短视频"), ("剧本", "脚本"),
    ("色调", "色彩"), ("跟我", "和我"), ("怎么", "如何"),
    ("要不要", "该不该"), ("能不能", "可不可以"), ("该", "应该"),
]


def variants(query: str) -> dict[str, str]:
    out = {}
    f = query
    for w in FILLERS:
        f = f.replace(w, "")
    out["filler"] = f if f.strip() else query

    s = query
    for a, b in SYNONYMS:
        if a in s:
            s = s.replace(a, b)
            break
    out["synonym"] = s if s != query else query.replace("我", "本人", 1)

    out["noise"] = "那个，" + query.rstrip("。？！") + "，谢谢"
    return out


def route(query: str) -> tuple[str | None, int]:
    p = subprocess.run([sys.executable, ROUTE, "--json", "--no-log", "--top", "3", query],
                       capture_output=True, text=True, timeout=60)
    if not p.stdout.strip():
        return None, 0
    r = json.loads(p.stdout)
    cands = [x["dir"] for x in r["candidates"]]
    return (cands[0] if cands else None), r["confidence"]


def main() -> int:
    ap = argparse.ArgumentParser(description="zyx 路由变体稳定性")
    ap.add_argument("--suite", choices=["all"] + list(SUITES), default="all")
    ap.add_argument("--min-stable", type=float, default=0.80)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    names = list(SUITES) if args.suite == "all" else [args.suite]
    total = same = 0
    drops = []

    for name in names:
        path = os.path.join(EVALS, SUITES[name])
        if not os.path.exists(path):
            continue
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            c = json.loads(line)
            base, _ = route(c["query"])
            for kind, v in variants(c["query"]).items():
                if v == c["query"]:
                    continue
                got, conf = route(v)
                total += 1
                ok = got == base
                same += ok
                if not ok:
                    drops.append((c["id"], kind, base, got, conf, v))
                    if args.verbose:
                        print(f"✗ {c['id']:5s} {kind:7s} {base} → {got} (conf {conf})  {v[:34]}")
                elif args.verbose:
                    print(f"✓ {c['id']:5s} {kind:7s} {base}")

    if not total:
        print("没有可测的变体", file=sys.stderr)
        return 2
    rate = same / total
    print(f"\n变体稳定性 = {same}/{total} = {rate:.1%}（阈值 {args.min_stable:.0%}）")
    if drops:
        print(f"不稳定 {len(drops)} 处，前 8 条：")
        for d in drops[:8]:
            print(f"  - {d[0]} [{d[1]}] {d[2]} → {d[3]}（conf {d[4]}）：{d[5][:30]}")
    ok = rate >= args.min_stable
    print("✅ 稳定性达标" if ok else "❌ 稳定性未达标")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())