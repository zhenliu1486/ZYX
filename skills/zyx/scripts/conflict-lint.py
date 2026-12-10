#!/usr/bin/env python3
"""conflict-lint.py — 技能冲突体检：谁的触发面在互相抢。

两类冲突：
1. 语义重叠：两个技能的 name+description 的 TF-IDF 余弦过高（默认 >0.55），
   用户一句话会同时命中两边，路由在它们之间摇摆。
2. 触发词重复：同一段触发语（≥3 字，按「、，；/」切分）出现在两个以上技能里。

为什么需要：manifest 的 retired 只处理"改名的旧目录"，处理不了"两个都在、领域重叠"
（例：douyin-open-cli 与 douyin-ops、五个 ashare 子技能与四维总控）。

用法：
  conflict-lint.py                  # 体检，发现重叠即退出码 1
  conflict-lint.py --warn-only      # 只报告不改退出码（doctor 里用）
  conflict-lint.py --threshold 0.6
"""
from __future__ import annotations

import argparse
import importlib.util
import math
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("zyx_route", os.path.join(HERE, "route.py"))
route = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(route)  # type: ignore[union-attr]

TRIGGER_SPLIT = re.compile(r"[、，,；;/｜|]")
TRIGGER_MIN_LEN = 3


def tfidf_vectors(docs: list[dict]) -> list[dict[str, float]]:
    vecs, df = [], Counter()
    for d in docs:
        toks = set(route.tokenize(d["description"] + " " + d["name"]))
        vecs.append(toks)
        for t in toks:
            df[t] += 1
    n = len(docs)
    idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
    out = []
    for toks in vecs:
        v = {t: idf.get(t, 0.0) for t in toks}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        out.append({t: x / norm for t, x in v.items()})
    return out


def cosine(a: dict, b: dict) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(t, 0.0) for t, x in a.items())


NOISE_WORDS = ("用户", "必须", "即使", "只要", "本轮", "前一步", "功能", "问题",
               "上下文", "使用", "回复", "场景", "情况", "时候", "以及", "如果")


def trigger_phrases(desc: str) -> set[str]:
    """只收「像触发语」的片段：引号内的短语，或按标点切出的短句。

    早期版本把长句碎片也算进来（"即使本轮只有简短回复"），跨库扫描时会报出几十条
    假冲突。这里加长度上限与说明性措辞过滤。
    """
    out = set()
    text = desc or ""
    for quoted in re.findall(r'["“]([^"”]{3,16})["”]', text):
        out.add(quoted.strip())
    for part in TRIGGER_SPLIT.split(text):
        p = re.sub(r'^[（(\s"“”]+|[）)\s"“”。.]+$', "", part.strip())
        if not (TRIGGER_MIN_LEN <= len(p) <= 12):
            continue
        if any(w in p for w in NOISE_WORDS):
            continue
        if p.endswith("的") or p.endswith("等"):
            continue
        out.add(p)
    return out


def suggest(a: str, b: str, hubs: set, kids: dict) -> str:
    """裁决建议：聚合层留大类词，子技能只留细节词——这是唯一不会互相抢的分法。"""
    if a in hubs and kids.get(b) == a:
        return f"{b} 只保留细节词（如具体的景别/机位/情绪），「{a}」保留整体统筹类说法"
    if b in hubs and kids.get(a) == b:
        return f"{a} 只保留细节词，「{b}」保留整体统筹类说法"
    if kids.get(a) == kids.get(b) and kids.get(a):
        return "同一聚合层下的兄弟技能：按各自的产出物区分（谁产出什么交付），不要按话题区分"
    return "两者领域相邻：把其中一个的触发语改成更具体的说法，或明确写进对方的『不做什么』"


def main() -> int:
    ap = argparse.ArgumentParser(description="zyx 技能冲突体检")
    ap.add_argument("--threshold", type=float, default=0.55)
    ap.add_argument("--warn-only", action="store_true")
    ap.add_argument("--skills-dir", action="append", default=[])
    ap.add_argument("--all-hosts", action="store_true",
                    help="连同宿主里其他技能（.skills / .user_skills）一起只读扫描，不修改任何外部技能")
    ap.add_argument("--suggest", action="store_true", help="给出裁决建议（默认开着）")
    args = ap.parse_args()

    roots = route.candidate_roots(args.skills_dir)
    if args.all_hosts:
        home = os.path.expanduser("~")
        for extra in (".doubao/agent_mode/workspace/.skills",
                      ".doubao/agent_mode/workspace/.user_skills",
                      ".claude/skills", ".codex/skills"):
            p = os.path.join(home, extra)
            if os.path.isdir(p) and p not in roots:
                roots.append(p)
    docs = route.build_index(roots)
    if not docs:
        print("未索引到任何技能", file=sys.stderr)
        return 2
    vecs = tfidf_vectors(docs)

    overlaps = []
    for i in range(len(docs)):
        for j in range(i + 1, len(docs)):
            c = cosine(vecs[i], vecs[j])
            if c >= args.threshold:
                overlaps.append((c, docs[i]["dir"], docs[j]["dir"]))

    by_phrase: dict[str, list[str]] = defaultdict(list)
    for d in docs:
        for ph in trigger_phrases(d["description"]):
            by_phrase[ph].append(d["dir"])
    dup_phrases = {p: v for p, v in by_phrase.items() if len(set(v)) > 1}

    man = route.load_manifest()
    hubs = {d.get("dir") for d in man.get("dependencies", []) if d.get("hub")}
    kids = {d.get("dir"): d.get("parent") for d in man.get("dependencies", [])}

    zyx_dirs = {d.get("dir") for d in man.get("dependencies", [])} | {"zyx"}
    if args.all_hosts:
        # 只报"至少一方是 ZYX 技能"的冲突：外部技能之间的恩怨不归这里管
        overlaps = [x for x in overlaps if x[1] in zyx_dirs or x[2] in zyx_dirs]
        dup_phrases = {p: v for p, v in dup_phrases.items()
                       if any(o in zyx_dirs for o in v)}

    print(f"技能 {len(docs)} 个；重叠阈值 {args.threshold}"
          + ("；含宿主全部技能（只读）" if args.all_hosts else ""))
    if overlaps:
        print("\n## 语义重叠（同一句话可能同时命中）")
        for c, a, b in sorted(overlaps, reverse=True):
            print(f"  ⚠ {c:.2f}  {a}  ↔  {b}")
            print(f"      建议：{suggest(a, b, hubs, kids)}")
    else:
        print("\n## 语义重叠：无")

    if dup_phrases:
        print("\n## 重复触发语")
        for ph, owners in sorted(dup_phrases.items(), key=lambda kv: len(set(kv[1])), reverse=True):
            uniq = sorted(set(owners))
            print(f"  ⚠ 「{ph}」 → {', '.join(uniq)}")
            if len(uniq) == 2:
                print(f"      建议：{suggest(uniq[0], uniq[1], hubs, kids)}")
    else:
        print("\n## 重复触发语：无")

    bad = len(overlaps) + len(dup_phrases)
    if not bad:
        print("\n✅ 未发现冲突")
        return 0
    print(f"\n共 {bad} 处需要人工裁决：合并、改描述，或在 manifest.retired 里退役其中一个。")
    return 0 if args.warn_only else 1


if __name__ == "__main__":
    sys.exit(main())