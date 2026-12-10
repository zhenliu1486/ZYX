#!/usr/bin/env python3
"""route-calibrate.py — 置信度校准检查。

route.py 会输出 0–100 的置信度，并按 ≥80 / 60–79 / <60 分三档决定"直接做 / 告知后做 / 先追问"。
但那两条线是抄来的经验值，从没验证过：说 80 分的，实际真对了 80% 吗？

本脚本把全部用例跑一遍，按置信度分桶统计实际命中率，算 ECE（期望校准误差）。
ECE ≤ 0.10 表示"它说自己多有把握，实际就有多准"；ECE 大说明分档阈值需要重标。

用法：
  route-calibrate.py
  route-calibrate.py --bins 5
退出码：0 校准达标；1 未达标；2 错误。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EVALS = os.path.join(os.path.dirname(HERE), "evals")
ROUTE = os.path.join(HERE, "route.py")
FILES = ["routing-cases.jsonl", "routing-adversarial.jsonl",
         "routing-holdout-adversarial.jsonl", "routing-holdout-2.jsonl"]


def route(query: str) -> dict:
    p = subprocess.run([sys.executable, ROUTE, "--json", "--no-log", "--top", "3", query],
                       capture_output=True, text=True, timeout=60)
    return json.loads(p.stdout) if p.stdout.strip() else {"candidates": [], "confidence": 0}


def main() -> int:
    ap = argparse.ArgumentParser(description="zyx 置信度校准")
    ap.add_argument("--max-ece", type=float, default=0.10)
    args = ap.parse_args()

    rows, abstain = [], []
    for fn in FILES:
        path = os.path.join(EVALS, fn)
        if not os.path.exists(path):
            continue
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            c = json.loads(line)
            r = route(c["query"])
            cands = [x["dir"] for x in r["candidates"]]
            top1 = cands[0] if cands else None
            expect = c.get("expect") or []
            if not cands:
                # 无候选是"弃权"，不是"给 0 分"。把它混进分桶会让 0–39 桶出现
                # 100% 命中率这种假象（弃权本来就不会答错）。单独统计。
                abstain.append((c["id"], not expect))
                continue
            ok = (top1 in expect) if expect else False
            rows.append((r["confidence"], bool(ok), c["id"]))

    if not rows:
        print("没有可评的用例", file=sys.stderr)
        return 2

    edges = [(0, 39), (40, 59), (60, 69), (70, 79), (80, 89), (90, 100)]
    n = len(rows)
    ece, lines = 0.0, []
    for lo, hi in edges:
        b = [x for x in rows if lo <= x[0] <= hi]
        if not b:
            continue
        acc = sum(1 for x in b if x[1]) / len(b)
        conf = sum(x[0] for x in b) / len(b) / 100
        gap = abs(acc - conf)
        ece += len(b) / n * gap
        lines.append(f"  {lo:3d}–{hi:3d}  n={len(b):3d}  实际命中={acc:6.1%}  平均自评={conf:6.1%}  偏差={gap:5.1%}")

    print(f"用例 {n} 条，整体命中 {sum(1 for x in rows if x[1]) / n:.1%}")
    print("\n置信度分桶：")
    print("\n".join(lines))
    print(f"\nECE = {ece:.3f}（阈值 {args.max_ece}）")

    # 落到低分桶的比例：追问档在"简单例"上不该太多，在"难例"上不该太少
    low = sum(1 for x in rows if x[0] < 60) / n
    print(f"追问档（<60）占比 = {low:.1%}")
    if abstain:
        good = sum(1 for x in abstain if x[1])
        print(f"弃权（无候选）{len(abstain)} 条，其中本就不该匹配 {good} 条"
              f"（弃权正确率 {good / len(abstain):.0%}）")
    ok = ece <= args.max_ece
    print("✅ 校准达标" if ok else "❌ 校准偏差过大，分档阈值需要重标")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())