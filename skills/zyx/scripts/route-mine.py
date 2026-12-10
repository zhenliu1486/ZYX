#!/usr/bin/env python3
"""route-mine.py — 从路由日志里挖"黑话候选"。

逻辑：置信度长期偏低、但实际有明确落点的请求，说明用户的说法和技能词表之间缺一层映射
（"该先走" ↔ "止损"、"扒一下" ↔ "蒸馏"）。这些映射不该由作者拍脑袋写，应该从真实
日志里长出来：人工确认一次，追加进 deps/aliases.json，下次就认得。

用法：
  route-mine.py                 # 打印低置信请求（默认阈值 60，前 20 条）
  route-mine.py --max-conf 70 --top 40
  route-mine.py --json          # 机器可读
退出码：0 正常（无论是否有候选）；2 日志不存在。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(os.path.dirname(HERE), "state", "route-log.jsonl")


def main() -> int:
    ap = argparse.ArgumentParser(description="从 route-log 挖黑话候选")
    ap.add_argument("--max-conf", type=int, default=60)
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(LOG):
        print(f"还没有日志：{LOG}\n（route.py 默认就会写；跑几次真实请求再回来）", file=sys.stderr)
        return 2

    rows, cnt = [], Counter()
    for line in open(LOG, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        q = (r.get("query") or "").strip()
        if not q or r.get("confidence", 100) >= args.max_conf:
            continue
        cnt[q] += 1
        rows.append(r)

    if not rows:
        print(f"没有低于 {args.max_conf} 分的请求——要么样本太少，要么词表够用。")
        return 0

    picked = []
    for q, n in cnt.most_common(args.top):
        last = next((r for r in reversed(rows) if r.get("query") == q), {})
        picked.append({"query": q, "times": n, "top1": last.get("top1"),
                       "src": last.get("src"),
                       "confidence": last.get("confidence")})

    if args.json:
        print(json.dumps(picked, ensure_ascii=False, indent=2))
        return 0

    print(f"低于 {args.max_conf} 分的请求 {len(rows)} 条，去重 {len(cnt)} 条，列出前 {len(picked)}：\n")
    print("| 次数 | 置信度 | 当时落到 | 原话 | 建议 |")
    print("|---|---|---|---|---|")
    for x in picked:
        act = "确认为 aliases 条目" if x["times"] >= 2 else "再看一次上下文"
        print(f"| {x['times']} | {x['confidence']} | {x['top1'] or '无候选'} | {x['query'][:40]} | {act} |")
    print("\n确认后把「原话关键词 → 标准说法」写进 deps/aliases.json 的 expand 字段。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
