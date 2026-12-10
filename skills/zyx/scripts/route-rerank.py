#!/usr/bin/env python3
"""route-rerank.py — 第二阶段语义重排。

为什么需要它：第一阶段 BM25 只认字面。用户说"庄家在出货"，词表里没有"出货"，
BM25 就给了"风口"。概念层不匹配字面，而匹配"这句话在说哪件事"。

三段信号，按可解释的方式融合：
  concept   查询命中的概念 → 技能声明的概念（deps/concepts.json），覆盖率
  card_cov  查询实词在技能卡里的覆盖率（卡片是人工蒸馏过的路由摘要）
  char3     查询与技能卡的字符 3-gram Jaccard（抗错字、抗语序）

融合：hybrid = 0.5 × 归一化 BM25 + 0.5 × 语义分。
只在"第一阶段没把握"时才值得付这个代价（route.py --rerank auto 的触发条件）。

用法：
  route-rerank.py "庄家在出货吗"                  # 只看重排后 top5
  route-rerank.py --json "..."                    # 机读
  route-rerank.py --force "..."                   # 不用 BM25 候选，直接全库重排
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.dirname(HERE), "state", "embed-cache.json")
ZYX = os.path.dirname(HERE)
CONCEPTS = os.path.join(ZYX, "deps", "concepts.json")
UTTER_FILE = os.path.join(ZYX, "deps", "utterances.json")
ROUTE = os.path.join(HERE, "route.py")

_spec = importlib.util.spec_from_file_location("zyx_route", ROUTE)
route = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(route)  # type: ignore[union-attr]


def load_concepts() -> list[dict]:
    try:
        return json.load(open(CONCEPTS, encoding="utf-8")).get("concepts", [])
    except (OSError, ValueError):
        return []


def ngrams(text: str, n: int = 3) -> set[str]:
    t = "".join(ch for ch in (text or "") if ch.strip())
    return {t[i:i + n] for i in range(max(0, len(t) - n + 1))}


def concept_sets(query: str, concepts: list[dict]) -> tuple[set[str], dict[str, set[str]]]:
    """返回：查询命中的概念名集合；以及每个技能声明的概念集合。"""
    q_hit = set()
    for c in concepts:
        if any(t in query for t in c.get("terms", [])):
            q_hit.add(c["name"])
    per_skill: dict[str, set[str]] = {}
    for c in concepts:
        for s in c.get("skills", []):
            per_skill.setdefault(s, set()).add(c["name"])
    return q_hit, per_skill


def semantic_score(query: str, doc: dict, q_hit: set[str], per_skill: dict[str, set[str]],
                   q_tokens: set[str]) -> tuple[float, dict]:
    card = doc.get("card") or doc.get("description") or ""
    skills = per_skill.get(doc["dir"], set())
    concept = (len(q_hit & skills) / len(q_hit)) if q_hit else 0.0

    card_tokens = set(route.tokenize(card))
    card_cov = (len(q_tokens & card_tokens) / len(q_tokens)) if q_tokens else 0.0

    a, b = ngrams(query), ngrams(card)
    char3 = (len(a & b) / len(a | b)) if (a and b) else 0.0

    score = 0.55 * concept + 0.25 * card_cov + 0.20 * char3
    return score, {"concept": round(concept, 3), "card_cov": round(card_cov, 3),
                   "char3": round(char3, 3)}


BM25_SAT = 12.0  # BM25 绝对饱和分：超过它就算"字面非常强"


def _semantic():
    spec = importlib.util.spec_from_file_location("zyx_semantic", os.path.join(HERE, "semantic.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _cache_load() -> dict:
    try:
        return json.load(open(CACHE, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _utterances() -> dict:
    try:
        return json.load(open(UTTER_FILE, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def vector_scores(query: str, docs: list[dict]) -> dict[str, float] | None:
    """技能向量与查询向量的余弦。模型不可用时返回 None（调用方退回词表层）。

    优先级：语义卡（该技能若干条真实问法的向量平均，即"原型"）> 整张技能卡。
    原型比整卡更接近"人会怎么问"，因为它平均掉了卡片那种说明书口吻。
    """
    try:
        import hashlib
        sem = _semantic()
        ok, _ = sem.available()
        if not ok:
            return None
        cache = _cache_load()
        utter = {} if os.environ.get("ZYX_NO_UTTER") == "1" else _utterances()
        keys, miss = [], []  # miss: [(cache_key, [待编码文本...])]
        for d in docs:
            utts = [u for u in (utter.get(d["dir"]) or []) if isinstance(u, str) and u.strip()]
            if utts:
                k = "u:" + hashlib.sha1("\n".join(utts).encode("utf-8")).hexdigest()[:16]
                if k not in cache:
                    miss.append((k, utts))
            else:
                text = (d.get("card") or d.get("description") or "").strip()
                k = "c:" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]
                if k not in cache:
                    miss.append((k, [text]))
            keys.append(k)
        if miss:
            flat = [t for _, ts in miss for t in ts]
            vecs = sem.embed(flat)
            off = 0
            for k, ts in miss:
                grp = vecs[off:off + len(ts)]
                off += len(ts)
                acc = [0.0] * len(grp[0])
                for v in grp:
                    for i, x in enumerate(v):
                        acc[i] += x
                n = math.sqrt(sum(x * x for x in acc)) or 1.0
                cache[k] = [round(x / n, 5) for x in acc]
            try:
                os.makedirs(os.path.dirname(CACHE), exist_ok=True)
                json.dump(cache, open(CACHE, "w", encoding="utf-8"))
            except OSError:
                pass
        qv = sem.embed([query], is_query=True)[0]
        out = {}
        for i, d in enumerate(docs):
            v = cache.get(keys[i])
            if not v:
                continue
            out[d["dir"]] = max(0.0, sum(a * b for a, b in zip(qv, v)))
        return out
    except Exception:
        return None


def rerank(query: str, results: list[dict], w_bm25: float = 0.45,
           backend: str = "lexical") -> list[dict]:
    """results 是 route.score_query 的输出（含 doc/score/matched）。"""
    if not results:
        return results
    concepts = load_concepts()
    q_hit, per_skill = concept_sets(query, concepts)
    q_tokens = set(route.tokenize(query))
    vecs = vector_scores(query, [r["doc"] for r in results]) if backend in ("auto", "vector") else None
    for r in results:
        if vecs is not None:
            # 余弦通常在 0.2–0.7，线性拉回 0–1 便于和 BM25 融合
            raw = vecs.get(r["doc"]["dir"], 0.0)
            sem, why = max(0.0, min(1.0, (raw - 0.15) / 0.55)), {"vector": round(raw, 3)}
        else:
            sem, why = semantic_score(query, r["doc"], q_hit, per_skill, q_tokens)
        # 用绝对强度而不是"相对 top1"：只有一个弱命中时相对归一也会拿满分，那是假象
        bnorm = min(1.0, r["score"] / BM25_SAT)
        r["sem"] = sem
        r["sem_why"] = why
        r["hybrid"] = w_bm25 * bnorm + (1 - w_bm25) * sem
    results.sort(key=lambda r: r["hybrid"], reverse=True)
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="zyx 二阶段语义重排")
    ap.add_argument("query")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--force", action="store_true", help="不用 BM25 候选，直接重排全部技能")
    ap.add_argument("--backend", choices=["auto", "lexical", "vector"], default="auto",
                    help="auto=有模型用向量，否则概念层")
    ap.add_argument("--min-hybrid", type=float, default=0.30,
                    help="综合分低于此值视为弃权（输出空），默认 0.30")
    args = ap.parse_args()

    docs = route.build_index(route.candidate_roots([]))
    idx = route.fit(docs)
    if args.force:
        results = [{"doc": d, "score": 1.0, "matched": []} for d in docs]
    else:
        # 关键：BM25 没召回的技能也要进重排，否则"字面全不命中但概念命中"的情况永远没机会
        hit = {r["doc"]["dir"]: r for r in route.score_query(args.query, docs, idx)}
        results = [hit.get(d["dir"]) or {"doc": d, "score": 0.0, "matched": []} for d in docs]
    ranked = rerank(args.query, results, backend=args.backend)
    ranked = [r for r in ranked if r["hybrid"] >= args.min_hybrid][: args.top]

    if args.json:
        print(json.dumps([{"dir": r["doc"]["dir"], "hybrid": round(r["hybrid"], 4),
                           "bm25": round(r["score"], 2), **r["sem_why"]} for r in ranked],
                         ensure_ascii=False, indent=1))
        return 0
    for i, r in enumerate(ranked, 1):
        w = r["sem_why"]
        detail = (f"向量 {w['vector']:.2f}" if "vector" in w
                  else f"概念 {w.get('concept', 0):.2f} / 卡片 {w.get('card_cov', 0):.2f} / 字面 {w.get('char3', 0):.2f}")
        print(f"{i}. {r['doc']['dir']:28s} 综合 {r['hybrid']:.3f}  ({detail})")
    return 0


if __name__ == "__main__":
    sys.exit(main())