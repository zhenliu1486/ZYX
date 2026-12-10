#!/usr/bin/env python3
"""route-selftest.py — 验证 route.sh 的十二类路由映射与路径解析。

用临时目录伪造每个蒸馏器的 SKILL.md，通过环境变量覆盖路径，逐条断言：
- 返回码为 0；
- 输出包含被路由的 Skill 绝对路径；
- library（zyx 自身目录）不需要环境变量也能解析；
- 未知类型返回非零。
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROUTE = HERE / "route.sh"

CASES = [
    ("phone", "pinky", "PINKY_SKILL_DIR"),
    ("persona", "zhenliu", "ZHENLIU_DIR"),
    ("book", "zhenliu", "ZHENLIU_DIR"),
    ("person", "nuwa-skill", "NUWA_SKILL_DIR"),
    ("industry", "master-skill", "MASTER_SKILL_DIR"),
    ("content", "cangjie-skill", "CANGJIE_SKILL_DIR"),
    ("problem", "dbs", "DBS_SKILL_DIR"),
    ("production", "video-studio", "VIDEO_STUDIO_DIR"),
    ("iterate", "f2r-feedback-iteration", "F2R_SKILL_DIR"),
    ("wiki", "wiki-vault", "WIKI_VAULT_DIR"),
    ("invest", "ashare-four-dim-decision", "ASHARE_DECISION_DIR"),
    ("look", "look-preset-lab", "LOOK_PRESET_DIR"),
    ("douyin", "douyin-ops", "DOUYIN_OPS_DIR"),
]


def main() -> int:
    passed = 0
    failed = []
    with tempfile.TemporaryDirectory(prefix="zyx-route-") as tmp:
        root = Path(tmp)
        for route, skill_dir, env_name in CASES:
            target = root / env_name / skill_dir
            target.mkdir(parents=True, exist_ok=True)  # persona / book 共用同一目录
            (target / "SKILL.md").write_text("# fake\n", encoding="utf-8")
            env = os.environ.copy()
            env[env_name] = str(target)
            p = subprocess.run(
                ["bash", str(ROUTE), route],
                capture_output=True, text=True, env=env, timeout=20,
            )
            if p.returncode == 0 and str(target) in p.stdout:
                passed += 1
                print(f"✅ {route:10s} → {skill_dir}")
            else:
                failed.append(f"{route}: rc={p.returncode} out={p.stdout!r} err={p.stderr!r}")
        p = subprocess.run(["bash", str(ROUTE), "not-a-route"],
                           capture_output=True, text=True, timeout=20)
        if p.returncode != 0:
            passed += 1
            print("✅ 未知类型被拒绝")
        else:
            failed.append("未知类型没有返回非零")

        # library 是 zyx 自身目录，不靠环境变量解析
        lib = (HERE.parent / "library").resolve()
        p = subprocess.run(["bash", str(ROUTE), "library"],
                           capture_output=True, text=True, timeout=20)
        if p.returncode == 0 and str(lib) in p.stdout:
            passed += 1
            print("✅ library    → zyx/library")
        else:
            failed.append(f"library: rc={p.returncode} out={p.stdout!r} err={p.stderr!r}")

        # 语义卡覆盖：索引里的每个技能都该有 5 条以上真实问法，否则向量层对它无效
        import json as _json
        utt_file = HERE.parent / "deps" / "utterances.json"
        idx = subprocess.run([sys.executable, str(HERE / "route.py"), "--list"],
                             capture_output=True, text=True, timeout=60)
        dirs = {ln.split()[1] for ln in idx.stdout.splitlines()
                if len(ln.split()) >= 2 and (ln.split()[0].startswith("R") or ln.split()[0] == "-")}
        utt = {}
        if utt_file.exists():
            utt = _json.load(open(utt_file, encoding="utf-8"))
        thin = [d for d in dirs if len([u for u in utt.get(d, []) if isinstance(u, str)]) < 5]
        if not thin:
            passed += 1
            print(f"✅ 语义卡覆盖 → {len(dirs)} 个技能均 ≥5 条问法")
        else:
            failed.append(f"语义卡过薄（<5 条）：{', '.join(sorted(thin))}")

    total = len(CASES) + 3
    if failed:
        print(f"\n❌ route 自测失败：{passed}/{total}", file=sys.stderr)
        for item in failed:
            print(f"  - {item}", file=sys.stderr)
        return 1
    print(f"\n✅ route 自测：{passed}/{total} 通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
