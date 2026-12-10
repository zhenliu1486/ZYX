#!/usr/bin/env python3
"""handoff.py — 产物交接查询：这个技能的输出，下一步该交给谁。

为什么需要：多技能协作最容易丢东西的地方不是"谁做",而是"做完交给谁"。没有契约时
agent 会把上一环节的产物重新写一遍，或者干脆跳步。manifest 里的 produces/consumes
就是最小契约：只声明产出物与消耗物的名字，不引入工作流引擎。

用法：
  handoff.py                      # 打印全部交接关系
  handoff.py manju-production-pipeline   # 只看某个技能的上下游
退出码：0 正常；2 参数错误。
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(os.path.dirname(HERE), "deps", "manifest.json")


def load() -> list[dict]:
    d = json.load(open(MANIFEST, encoding="utf-8"))
    return [x for x in d.get("dependencies", []) if x.get("produces") or x.get("consumes")]


def main() -> int:
    deps = load()
    if not deps:
        print("清单里还没有 produces/consumes 声明")
        return 0
    target = sys.argv[1] if len(sys.argv) > 1 else ""
    if target:
        me = next((x for x in deps if x["dir"] == target), None)
        if not me:
            print(f"{target} 没有声明交接契约", file=sys.stderr)
            return 2
        print(f"# {target}")
        print(f"  输入：{'、'.join(me.get('consumes') or []) or '（无声明）'}")
        print(f"  输出：{'、'.join(me.get('produces') or []) or '（无声明）'}")
        ups = [x["dir"] for x in deps if set(x.get("produces") or []) & set(me.get("consumes") or [])]
        downs = [x["dir"] for x in deps if set(x.get("consumes") or []) & set(me.get("produces") or [])]
        print(f"  上游：{'、'.join(ups) or '（无）'}")
        print(f"  下游：{'、'.join(downs) or '（无）'}")
        return 0

    print(f"# 交接关系（{len(deps)} 个技能）\n")
    for x in deps:
        outs = "、".join(x.get("produces") or [])
        ins = "、".join(x.get("consumes") or [])
        downs = [y["dir"] for y in deps
                 if set(y.get("consumes") or []) & set(x.get("produces") or [])]
        print(f"{x['dir']}")
        print(f"  输入 {ins or '-'}  →  输出 {outs or '-'}")
        if downs:
            print(f"  交给：{'、'.join(downs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
