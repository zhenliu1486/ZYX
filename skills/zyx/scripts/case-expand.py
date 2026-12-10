#!/usr/bin/env python3
"""case-expand.py — 把一个标准问法扩成多种口语变体，用来暴露路由缺口。

用途不是"让分数好看"，而是反过来的：**找出同一件事换个说法就路由错的地方**。
生成的变体默认只写成候选文件（status=candidate），不自动并入评测集；人工挑过、
确认语义没变，再决定要不要采纳。

为什么要人工挑：机械替换会造出病句或改变语义（"把这本书拆成方法" → "把这书本拆成方法"），
未经确认的变体进了评测集，等于往尺子里掺沙子。

用法：
  case-expand.py                         # 基础集 + 对抗集，输出 candidates.jsonl
  case-expand.py --suite holdout3 --out /tmp/c.jsonl
  case-expand.py --dry-run               # 只打印不写文件
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EVALS = os.path.join(os.path.dirname(HERE), "evals")

SUITES = {
    "basic": "routing-cases.jsonl",
    "adversarial": "routing-adversarial.jsonl",
    "holdout3": "routing-holdout-3.jsonl",
}

PREFIX = ["那个，", "我想问下，", "帮我看看，", ""]
SUFFIX = ["", "，谢谢", "，方便的话"]
SWAPS = [
    ("看看", "瞧一眼"), ("整理", "归置"), ("怎么做", "咋弄"),
    ("要不要", "该不该"), ("能不能", "行不行"), ("帮我", "给我"),
    ("一下", ""), ("这个", "这"), ("那个", "那"),
]


def variants(q: str) -> list[str]:
    out = []
    for p in PREFIX:
        for s in SUFFIX:
            v = (p + q + s).strip()
            if v and v != q:
                out.append(v)
    for a, b in SWAPS:
        if a in q:
            out.append(q.replace(a, b, 1))
    # 去重保序
    seen, uniq = set(), []
    for v in out:
        if v not in seen:
            seen.add(v)
            uniq.append(v)
    return uniq[:6]


def main() -> int:
    ap = argparse.ArgumentParser(description="问句变体扩展（产出候选用例）")
    ap.add_argument("--suite", choices=["all"] + list(SUITES), default="all")
    ap.add_argument("--out", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    names = list(SUITES) if args.suite == "all" else [args.suite]
    rows = []
    for name in names:
        path = os.path.join(EVALS, SUITES[name])
        if not os.path.exists(path):
            continue
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            c = json.loads(line)
            for i, v in enumerate(variants(c["query"])):
                rows.append({"id": f'{c["id"]}-v{i + 1}', "query": v,
                             "expect": c.get("expect", []), "forbid": c.get("forbid", []),
                             "origin": c["id"], "status": "candidate",
                             "note": "机械变体，采纳前请确认语义未变"})

    if args.dry_run:
        for r in rows[:20]:
            print(f'{r["id"]:10s} {r["query"]}')
        print(f"... 共 {len(rows)} 条")
        return 0

    out = args.out or os.path.join(EVALS, f'candidates-{time.strftime("%Y%m%d")}.jsonl')
    with open(out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"生成候选 {len(rows)} 条 → {out}")
    print("下一步：人工挑出语义没变的，改 status 为 accepted，移进正式评测集。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
