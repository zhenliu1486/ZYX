#!/usr/bin/env python3
"""semantic.py — 本地语义向量（可选加速层）。

为什么要有它：前两轮证明了 BM25 和"手写概念表"是同一件事——都在匹配写过的字。
真正能覆盖"没见过的说法"的只有向量。这里用最小的组合做到可落地：
  bge-small-zh-v1.5（量化 ONNX，23MB）+ onnxruntime + tokenizers，全 CPU，无需 torch。

模型放在 ~/.zyx-models/ 而不是仓库里：仓库要能只装几十 KB 就跑起来，模型是可选加速项。
没装模型时调用方应退回词表层（route-rerank.py --backend lexical）。

用法：
  semantic.py --status                 # 装了没有、能不能用
  semantic.py --sim "句子A" "句子B"     # 相似度
  semantic.py --embed "..."            # 打印向量维度与前 5 维
"""
from __future__ import annotations

import argparse
import json
import os
import sys

MODEL_DIR = os.path.expanduser(os.environ.get("ZYX_EMBED_DIR", "~/.zyx-models/bge-small-zh-v1.5"))
ONNX = os.path.join(MODEL_DIR, "model_quantized.onnx")
TOKENIZER = os.path.join(MODEL_DIR, "tokenizer.json")
INSTRUCTION = "为这个句子生成表示以用于检索相关文章："

_S = None  # 惰性单例：(session, tokenizer, input_names)


def available() -> tuple[bool, str]:
    if not (os.path.isfile(ONNX) and os.path.isfile(TOKENIZER)):
        return False, f"未找到模型（{MODEL_DIR}）"
    try:
        import onnxruntime  # noqa: F401
        import tokenizers  # noqa: F401
    except ImportError as e:
        return False, f"缺依赖：{e.name}（pip install onnxruntime tokenizers）"
    return True, "ok"


def _load():
    global _S
    if _S is not None:
        return _S
    import onnxruntime as ort
    from tokenizers import Tokenizer
    so = ort.SessionOptions()
    so.intra_op_num_threads = max(1, min(4, os.cpu_count() or 1))
    sess = ort.InferenceSession(ONNX, so, providers=["CPUExecutionProvider"])
    tok = Tokenizer.from_file(TOKENIZER)
    tok.enable_truncation(max_length=256)
    tok.enable_padding(pad_id=0, pad_token="[PAD]")
    _S = (sess, tok, [i.name for i in sess.get_inputs()])
    return _S


def embed(texts: list[str], is_query: bool = False) -> list[list[float]]:
    """返回 L2 归一化后的向量。bge 用 CLS pooling。"""
    import numpy as np
    sess, tok, names = _load()
    payload = [(INSTRUCTION + t) if is_query else t for t in texts]
    encs = tok.encode_batch(payload)
    ids = np.array([e.ids for e in encs], dtype=np.int64)
    mask = np.array([e.attention_mask for e in encs], dtype=np.int64)
    feed = {"input_ids": ids, "attention_mask": mask}
    if "token_type_ids" in names:
        feed["token_type_ids"] = np.zeros_like(ids)
    out = sess.run(None, {k: v for k, v in feed.items() if k in names})
    # 有的导出把 sentence_embedding 放第二个输出；没有就自己对 last_hidden_state 做 CLS
    vec = out[0]
    if vec.ndim == 3:
        vec = vec[:, 0]
    norm = np.linalg.norm(vec, axis=1, keepdims=True)
    norm[norm == 0] = 1.0
    return (vec / norm).tolist()


def main() -> int:
    ap = argparse.ArgumentParser(description="zyx 本地语义向量")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--sim", nargs=2)
    ap.add_argument("--embed")
    args = ap.parse_args()

    ok, why = available()
    if args.status or not (args.sim or args.embed):
        print(json.dumps({"available": ok, "reason": why, "model_dir": MODEL_DIR},
                         ensure_ascii=False, indent=2))
        return 0 if ok else 1
    if not ok:
        print(why, file=sys.stderr)
        return 1

    if args.embed:
        v = embed([args.embed])[0]
        print(f"dim={len(v)}  head={[round(x, 4) for x in v[:5]]}")
        return 0

    a, b = embed([args.sim[0]], is_query=True)[0], embed([args.sim[1]])[0]
    dot = sum(x * y for x, y in zip(a, b))
    print(f"cosine = {dot:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())