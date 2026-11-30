#!/usr/bin/env bash
# verify-all.sh — 一键体检：版本、清单、漂移、路由、就绪度一次跑完。
#
# 为什么有它：这些检查以前靠人一条条敲（check 版本、diff 安装副本、跑 route、跑 doctor），
# 每次都漏一项。现在一条命令给出「能不能交付」的结论。
#
# 用法：
#   bash scripts/verify-all.sh              全量体检（含 doctor 与库体检）
#   bash scripts/verify-all.sh --fast       跳过 doctor / 库体检，只查一致性与路由
#
# 退出码：0 全绿；1 有失败项；2 脚本自身问题。

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
S="$ROOT/skills/zyx/scripts"
FAST=0
[ "${1:-}" = "--fast" ] && FAST=1

PASS=0
FAIL=0
NAMES=()
STATUS=()

record() { # $1=名称 $2=0/1
  NAMES+=("$1")
  if [ "$2" -eq 0 ]; then STATUS+=("✅"); PASS=$((PASS + 1)); else STATUS+=("❌"); FAIL=$((FAIL + 1)); fi
}

section() { echo; echo "── $1"; }

# 找一个已装的宿主目录给版本检查当对照
TARGET=""
while IFS= read -r d; do
  [ -d "$d/zyx" ] && { TARGET="$d"; break; }
done < <(python3 "$S/deps.py" host-dirs)

section "1. 版本与清单（单一事实源）"
if [ -n "$TARGET" ]; then
  python3 "$S/check-versions.py" --dir "$TARGET"; record "版本/清单一致性" $?
else
  python3 "$S/check-versions.py"; record "版本/清单一致性" $?
fi

section "2. 仓库技能 ↔ 安装副本漂移"
python3 "$S/drift-check.py" | tail -40
record "安装副本与仓库一致" "${PIPESTATUS[0]}"

section "3. 路由自测"
python3 "$S/route-selftest.py" 2>&1 | tail -3
record "路由自测" "${PIPESTATUS[0]}"

if [ "$FAST" -eq 0 ]; then
  section "4. 就绪自检（doctor）"
  if [ -n "$TARGET" ] && [ -f "$TARGET/zyx/scripts/doctor.sh" ]; then
    bash "$TARGET/zyx/scripts/doctor.sh" 2>&1 | tail -8
    record "doctor 就绪" "${PIPESTATUS[0]}"
  else
    bash "$S/doctor.sh" 2>&1 | tail -8
    record "doctor 就绪" "${PIPESTATUS[0]}"
  fi

  section "5. 关联库体检（zhenliu，装了才查）"
  ZL=""
  while IFS= read -r d; do
    [ -f "$d/zhenliu/scripts/persona_hub.py" ] && { ZL="$d"; break; }
  done < <(python3 "$S/deps.py" host-dirs)
  if [ -n "$ZL" ]; then
    python3 "$ZL/zhenliu/scripts/persona_hub.py" doctor 2>&1 | tail -5
    record "zhenliu 结构" "${PIPESTATUS[0]}"
  else
    echo "  跳过：未安装 zhenliu（可选依赖）"
  fi
fi

echo
echo "===== 体检结论 ====="
i=0
while [ "$i" -lt "${#NAMES[@]}" ]; do
  echo "  ${STATUS[$i]} ${NAMES[$i]}"
  i=$((i + 1))
done
echo "  → $PASS 项通过 / $FAIL 项失败"

[ "$FAIL" -eq 0 ] && exit 0
exit 1
