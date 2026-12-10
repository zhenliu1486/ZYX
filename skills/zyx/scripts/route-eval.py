#!/usr/bin/env python3
"""route-eval.py — 路由回归评测（可执行版）。

两套用例：
  evals/routing-cases.jsonl        基础集：一条原话对应一个明确技能，检查"能不能命中"
  evals/routing-adversarial.jsonl  对抗集：近似技能对，检查"能不能分辨"

为什么分两套：基础集饱和之后（全对）就失去信号了，任何改动都还是 100%。真正会出错的
是 R8 五件套之间、R5 十个子技能之间、douyin-open-cli vs douyin-ops 这种"说法只差一个词、
答案必须不同"的场景。对抗集的分辨准确率才是这个路由器的真实水平。

同时输出「可分辨度」指标：top1 与 top2 的相对分差。分差越小，说明模型虽然在这次被判对，
但实际是蒙对的——下一次换个说法就错。

用法：
  route-eval.py                          # 两套全跑，只评本机已安装技能
  route-eval.py --suite adversarial      # 只跑对抗集
  route-eval.py --include-missing        # 把未安装的外部蒸馏器也纳入
  route-eval.py --verbose                # 打印每条候选
  route-eval.py --min-hit1 0.85 --min-adv 0.75

退出码：0 达标；1 未达标；2 用例/脚本错误。
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EVALS = os.path.join(os.path.dirname(HERE), "evals")
ROUTE = os.path.join(HERE, "route.py")

SUITES = {
    "basic": os.path.join(EVALS, "routing-cases.jsonl"),
    "adversarial": os.path.join(EVALS, "routing-adversarial.jsonl"),
    # probe：真实使用中踩到的失败，修完留作守卫。不设达标线——它是"别再坏一次"，
    # 不是成绩单；把它当验收指标等于用自己踩过的坑给自己打分。
    "probe": os.path.join(EVALS, "routing-probe.jsonl"),
}


def load_cases(suite: str) -> list[dict]:
    out = []
    for name, path in SUITES.items():
        if suite not in ("all", name) or not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    c = json.loads(line)
                    c["_suite"] = name
                    out.append(c)
    return out


def run_route(query: str, include_missing: bool, top: int = 3) -> dict:
    cmd = [sys.executable, ROUTE, "--json", "--no-log", "--top", str(top), query]
    if include_missing:
        cmd.insert(2, "--include-missing")
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if p.returncode not in (0, 1):
        raise RuntimeError(f"route.py 失败 rc={p.returncode}: {p.stderr[:400]}")
    if not p.stdout.strip():
        raise RuntimeError(f"route.py 无输出: {p.stderr[:400]}")
    return json.loads(p.stdout)


def installed_dirs() -> set:
    p = subprocess.run([sys.executable, ROUTE, "--list"], capture_output=True, text=True, timeout=60)
    out = set()
    for line in p.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and (parts[0].startswith("R") or parts[0] == "-"):
            out.add(parts[1])
    return out


def margin_of(r: dict) -> float | None:
    """top1 与 top2 的相对分差：(s1-s2)/s1。只有一个候选时返回 None。"""
    scores = [x["score"] for x in r.get("candidates", [])]
    if len(scores) < 2 or scores[0] <= 0:
        return None
    return round((scores[0] - scores[1]) / scores[0], 3)


def main() -> int:
    ap = argparse.ArgumentParser(description="zyx 路由回归评测")
    ap.add_argument("--suite", choices=["all", "basic", "adversarial", "probe"], default="all")
    ap.add_argument("--include-missing", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--min-hit1", type=float, default=0.85)
    ap.add_argument("--min-hit3", type=float, default=0.90)
    ap.add_argument("--min-adv", type=float, default=0.75,
                    help="对抗集分辨准确率阈值（只在跑对抗集时生效）")
    ap.add_argument("--margin-warn", type=float, default=0.15,
                    help="分差低于此值视为「蒙对」，计入警戒")
    ap.add_argument("--case", default="", help="只跑某条（id）")
    ap.add_argument("--json-out", default="", help="把逐条结果写成 JSON，供校准脚本复用")
    args = ap.parse_args()

    cases = load_cases(args.suite)
    if args.case:
        cases = [c for c in cases if c["id"] == args.case]
    if not cases:
        print("没有可跑的用例", file=sys.stderr)
        return 2

    have = installed_dirs() if not args.include_missing else set()
    stats = {s: {"n": 0, "hit1": 0, "hit3": 0, "margins": [], "low": 0} for s in SUITES}
    violations, failures, skipped, rows = [], [], [], []

    for c in cases:
        r = run_route(c["query"], args.include_missing)
        cands = [x["dir"] for x in r["candidates"]]
        picked = [x["dir"] for x in r["candidates"] if x["picked"]]
        expect = c.get("expect") or []
        if expect and have and not any(d in have for d in expect):
            skipped.append(c["id"])
            print(f"— {c['id']:5s} 跳过（目标技能未安装：{expect}）")
            continue
        top1, top3 = (cands[0] if cands else None), cands[:3]
        st = stats[c["_suite"]]
        st["n"] += 1
        if r["confidence"] < 60:
            st["low"] += 1

        forbid = set(c.get("forbid") or [])
        # 禁用项只看"主路由"：次要候选并存是允许的（"入口清单 vs 内容库"本来就相邻）
        bad = [d for d in [top1] if d in forbid]
        if bad:
            violations.append((c["id"], bad, r["confidence"]))

        m = margin_of(r)
        if m is not None:
            st["margins"].append(m)

        if not expect:
            # 弃权口径：必须真的没有候选才算对。"低置信但仍给了候选"是硬塞，算错。
            ok = not picked
            st["hit1"] += ok
            st["hit3"] += ok
            status = "✅" if ok else "❌"
            if not ok:
                failures.append(f"{c['id']}: 无匹配请求却路由到 {picked}（置信度 {r['confidence']}）")
        else:
            if top1 in expect:
                st["hit1"] += 1
                st["hit3"] += 1
                status = "✅"
            elif any(d in expect for d in top3):
                st["hit3"] += 1
                status = "◐"
                failures.append(f"{c['id']}: 命中在 3 名内但非第一（top1={top1}，期望 {expect}）")
            else:
                status = "❌"
                failures.append(f"{c['id']}: 未命中，top3={top3}，期望 {expect}")

        rows.append({"id": c["id"], "suite": c["_suite"], "query": c["query"],
                     "confidence": r["confidence"], "top1": top1, "margin": m,
                     "ok": bool(status == "✅"), "expect": expect})

        if args.verbose or status == "❌":
            print(f"{status} {c['id']:5s} conf={r['confidence']:3d} margin={m if m is not None else '-':>5} "
                  f"top1={str(top1):24s} {c['query'][:30]}")
            if args.verbose:
                print(f"      候选: {cands}")

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)

    print()
    rc = 0
    for name, st in stats.items():
        if not st["n"]:
            continue
        h1, h3 = st["hit1"] / st["n"], st["hit3"] / st["n"]
        med = statistics.median(st["margins"]) if st["margins"] else None
        thin = sum(1 for x in st["margins"] if x < args.margin_warn)
        label = {"basic": "基础集", "adversarial": "对抗集", "probe": "真实探测（仅守卫，不设线）"}[name]
        print(f"[{label}] {st['n']} 条  Hit@1={h1:.1%}  Hit@3={h3:.1%}  "
              f"分差中位数={med if med is not None else '-'}  低分差(<{args.margin_warn})={thin}  "
              f"低置信(<60)={st['low']}")
        if name == "basic" and (h1 < args.min_hit1 or h3 < args.min_hit3):
            rc = 1
        if name == "adversarial" and h1 < args.min_adv:
            rc = 1

    print(f"\n跳过 {len(skipped)} 条（未安装）；禁用命中 {len(violations)} 处")
    for cid, bad, conf in violations:
        print(f"  ❌ {cid} 命中了禁用项 {bad}（置信度 {conf}）")
        rc = 1
    if failures:
        print("\n未通过明细：")
        for f in failures:
            print(f"  - {f}")

    if args.suite == "probe":
        print("\nℹ️ probe 集只做守卫：不达标不代表路由器坏，只说明这条真实说法又退回去了。")
        return 0
    print("\n" + ("✅ 路由回归通过" if rc == 0 else "❌ 路由回归未达标"))
    return rc


if __name__ == "__main__":
    sys.exit(main())