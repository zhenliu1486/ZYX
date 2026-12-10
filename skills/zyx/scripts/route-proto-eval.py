#!/usr/bin/env python3
"""route-proto-eval.py — 纯语义检索评测（不掺 BM25，也不掺"追问"）。

为什么单独评测：route.py 的 --semantic 只在低置信时给建议，混在整条链路里看不出
语义层自己有多准。这个脚本只问一件事：把全库技能按语义相似度排序，第一条对不对。

两种模式：
  proto  语义卡原型（deps/utterances.json 里该技能若干问法的向量平均）
  card   整张技能卡（上一版的做法）

用法：
  route-proto-eval.py --suite evals/routing-vector-holdout.jsonl --mode proto
  route-proto-eval.py --suite evals/routing-rerank-holdout.jsonl --mode card
退出码：0 正常；2 脚本/用例错误。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


route = _load("zyx_route", os.path.join(HERE, "route.py"))


def main() -> int:
    ap = argparse.ArgumentParser(description="纯语义检索评测")
    ap.add_argument("--suite", required=True)
    ap.add_argument("--mode", choices=["proto", "card"], default="proto")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    if args.mode == "card":
        os.environ["ZYX_NO_UTTER"] = "1"
    rr = _load("zyx_rerank", os.path.join(HERE, "route-rerank.py"))

    docs = route.build_index(route.candidate_roots([]))
    total = hit1 = hit3 = 0
    misses = []
    for line in open(args.suite, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        c = json.loads(line)
        exp = c.get("expect") or c.get("skill") or []
        exp = exp if isinstance(exp, list) else [exp]
        q = c.get("query") or c.get("q")
        if not exp or not q:
            continue  # 弃权用例在纯检索里没有意义，跳过
        expect = exp[0]
        vecs = rr.vector_scores(q, docs)
        if not vecs:
            print("模型不可用，先跑 python3 scripts/semantic.py --status", file=sys.stderr)
            return 2
        ranked = sorted(vecs.items(), key=lambda kv: kv[1], reverse=True)
        dirs = [d for d, _ in ranked]
        total += 1
        ok1 = dirs[0] in (exp if isinstance(exp, list) else [exp])
        hit1 += ok1
        ok3 = any(x in dirs[:3] for x in (exp if isinstance(exp, list) else [exp]))
        if ok3:
            hit3 += 1
        if not ok1:
            misses.append((c.get("id", "?"), q, expect, dirs[0], round(ranked[0][1], 3)))
            if args.verbose:
                print(f"  ✗ {c.get('id','?')} 期望 {expect} 实得 {dirs[0]}  《{q}》")

    if not total:
        print("没有可用用例", file=sys.stderr)
        return 2
    print(f"模式 {args.mode}｜{os.path.basename(args.suite)}｜n={total}")
    print(f"  hit@1 {hit1}/{total} = {hit1/total:.1%}    hit@3 {hit3}/{total} = {hit3/total:.1%}")
    if misses:
        print("  未命中：")
        for cid, q, e, g, s in misses:
            print(f"    {cid} 期望 {e:<26} 实得 {g:<26} {s}  《{q}》")
    return 0


if __name__ == "__main__":
    sys.exit(main())