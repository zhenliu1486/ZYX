#!/usr/bin/env python3
"""route-log.py — 路由遥测的查看与清理。

为什么要它：路由日志默认开着（route.py 每次决策写一行），但日志堆着没人看就等于没记。
这个脚本回答三个问题：攒了多少条、有多少是"没把握"的、接下来该拿哪些去改进问法。

它不改任何词表——挖掘黑话是 route-mine.py 的活，这里只做体检式统计。

用法：
  route-log.py                     # 概览
  route-log.py --top 20            # 追问最多的原话
  route-log.py --by src            # 按来源拆分（cli / skill / eval 泄漏）
  route-log.py --clear             # 清空（会备份成 .bak）
退出码：0 正常；2 日志不存在。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(os.path.dirname(HERE), "state", "route-log.jsonl")
LOW = 60


def load() -> list[dict]:
    rows = []
    for path in (LOG, LOG + ".1"):
        if not os.path.exists(path):
            continue
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    rows.sort(key=lambda r: r.get("ts") or "")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description="路由遥测概览")
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--by", choices=["src", "picked", "conf"], default="")
    ap.add_argument("--clear", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(LOG):
        print(f"还没有日志：{LOG}\n（正常跑一次 route.py 就会生成，默认开启）", file=sys.stderr)
        return 2

    if args.clear:
        rows = load()
        os.replace(LOG, LOG + ".bak")
        print(f"已清空 {len(rows)} 条，备份到 {LOG}.bak")
        return 0

    rows = load()
    if not rows:
        print("日志是空的。", file=sys.stderr)
        return 2

    n = len(rows)
    days = len({(r.get("ts") or "")[:10] for r in rows})
    low = [r for r in rows if (r.get("confidence") or 0) < LOW]
    no_pick = [r for r in rows if not r.get("picked")]
    sem = [r for r in rows if r.get("semantic_top")]

    print(f"日志：{LOG}")
    print(f"  条数 {n}｜跨度 {rows[0].get('ts','?')[:10]} → {rows[-1].get('ts','?')[:10]}（{days} 天）")
    print(f"  低置信（<{LOW}）：{len(low)} 条（{len(low)/n:.0%}）")
    print(f"  无候选（只能追问）：{len(no_pick)} 条（{len(no_pick)/n:.0%}）")
    print(f"  语义层出过候选：{len(sem)} 条（{len(sem)/n:.0%}）")

    src = Counter(r.get("src") or "cli" for r in rows)
    print("  来源：" + "｜".join(f"{k} {v}" for k, v in src.most_common()))
    if (src.get("eval") or 0) > 0:
        print("  ⚠ 有 eval 来源的记录：评测请求可能混进了真实数据，检查批量脚本是否带 --no-log")

    if args.by == "picked" or args.by == "":
        picked = Counter(d for r in rows for d in (r.get("picked") or []))
        if picked:
            print("\n  去得最多的技能：")
            for d, c in picked.most_common(8):
                print(f"    {c:4d}  {d}")

    if args.by == "conf" or args.by == "":
        buckets = Counter("≥80 直接做" if (r.get("confidence") or 0) >= 80 else
                          "60–79 告知后做" if (r.get("confidence") or 0) >= 60 else "追问"
                          for r in rows)
        print("\n  置信度分布：" + "｜".join(f"{k} {v}" for k, v in buckets.most_common()))

    ask = Counter((r.get("query") or "").strip() for r in low if (r.get("query") or "").strip())
    if ask:
        print(f"\n  最常被追问的原话（改进问法的第一批素材，前 {args.top}）：")
        for q, c in ask.most_common(args.top):
            print(f"    {c:3d}×  {q}")
    print("\n下一步：拿上面这些原话补 deps/utterances.json 对应技能的问法，再跑")
    print("  python3 scripts/route-proto-eval.py --suite evals/routing-rerank-holdout.jsonl")
    return 0


if __name__ == "__main__":
    sys.exit(main())