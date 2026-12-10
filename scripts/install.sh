#!/usr/bin/env bash
# install.sh — ZYX 一键安装器（仓库根目录）。
#
# 做什么：
#   1. 识别宿主 skills 目录（来自 deps/manifest.json 的 host_dirs，可被 --dir 覆盖）。
#   2. 按 deps/manifest.json 登记的 bundled 清单逐个安装（清单是唯一事实源，不扫目录猜技能）。
#   3. 可选 --install-deps：按清单克隆 git 依赖、执行 npx 依赖安装命令。
#   4. 装完跑 doctor.sh 自检。
#
# 用法：
#   bash install.sh                      装到所有已存在的宿主目录（多宿主一次对齐）
#   bash install.sh --dir <skills-dir>   只装到指定 skills 目录
#   bash install.sh --list-hosts         只列出候选宿主目录
#   bash install.sh --install-deps       同时安装外部 git/npx 依赖
#
# 为什么默认装到所有宿主：同一个技能会在多台宿主目录各存一份，只更新第一个宿主
#   会留下其余宿主停在旧版（真实踩过：8 个宿主，7 个落后若干版本）。装全部才算装完。
#
# 说明：装哪些由 manifest.json 决定（zyx 本体 + bundled 依赖）；skills/ 下未登记的目录
#       （实验稿、素材包）不会被安装，也不会中断整轮安装。退役目录按 manifest.retired 清理。

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS_SRC="$ROOT/skills"
DEPS_PY="$SKILLS_SRC/zyx/scripts/deps.py"

LIST_HOSTS=0
INSTALL_DEPS=0
TARGET_DIR=""

while [ $# -gt 0 ]; do
  case "$1" in
    --dir) TARGET_DIR="${2:-}"; shift 2 ;;
    --list-hosts) LIST_HOSTS=1; shift ;;
    --install-deps) INSTALL_DEPS=1; shift ;;
    *) echo "未知参数: $1" >&2; exit 2 ;;
  esac
done

if [ ! -d "$SKILLS_SRC" ]; then
  echo "找不到仓库 skills 目录: $SKILLS_SRC" >&2; exit 2
fi

# 候选宿主目录（展开 $HOME）；用 while 读取，兼容 macOS 自带 Bash 3.2
HOST_DIRS=()
host_idx=0
while IFS= read -r d; do
  [ -z "$d" ] && continue
  HOST_DIRS[$host_idx]="$d"
  host_idx=$((host_idx + 1))
done < <(python3 "$DEPS_PY" host-dirs)

if [ "${#HOST_DIRS[@]}" -eq 0 ]; then
  echo "没有可用的宿主 skills 目录；请用 --dir 指定目标。" >&2
  exit 1
fi

if [ "$LIST_HOSTS" -eq 1 ]; then
  echo "候选宿主 skills 目录："
  for d in "${HOST_DIRS[@]}"; do
    if [ -d "$d" ]; then echo "  $d  （已存在）"; else echo "  $d"; fi
  done
  exit 0
fi

# 目标列表：--dir 优先；否则装到所有已存在且可写的宿主目录
TARGETS=()
if [ -n "$TARGET_DIR" ]; then
  TARGETS=("$TARGET_DIR")
else
  for d in "${HOST_DIRS[@]}"; do
    if [ -d "$d" ] && [ -w "$d" ]; then TARGETS+=("$d"); fi
  done
  if [ "${#TARGETS[@]}" -eq 0 ]; then
    for d in "${HOST_DIRS[@]}"; do
      case "$d" in "$HOME"/*) TARGETS=("$d"); break ;; esac
    done
  fi
fi

if [ "${#TARGETS[@]}" -eq 0 ]; then
  echo "找不到可安装的宿主目录；请用 --dir 指定。" >&2; exit 1
fi

BACKUP_ROOT="${ZYX_INSTALL_BACKUP:-$HOME/.zyx-backups}"
STAMP="$(date +%Y%m%d-%H%M%S)-$$"
STAGE=""
cleanup_stage() { [ -n "${STAGE:-}" ] && rm -rf "$STAGE"; }
trap cleanup_stage EXIT INT TERM

INSTALL_LIST="$(printf 'zyx\n'; python3 "$DEPS_PY" bundled-dirs)"
FAILED=()

# install_into <target> — 把一个目标目录装成与仓库清单一致
install_into() {
  local target="$1"
  local name src dest backup_parent host_slug

  mkdir -p "$target"
  if [ ! -w "$target" ]; then
    echo "  ❌ 目标不可写: $target" >&2
    FAILED+=("$target（不可写）")
    return 0
  fi

  local target_real skills_real
  target_real="$(cd "$target" && pwd)"
  skills_real="$(cd "$SKILLS_SRC" && pwd)"
  case "$target_real" in
    "$skills_real"|"$skills_real"/*)
      echo "  ❌ 目标不能是仓库 skills 目录本身: $target_real" >&2
      FAILED+=("$target（指向仓库自身）")
      return 0 ;;
  esac

  # 备份目录按完整路径区分：多个宿主都以 skills 结尾，只用 basename 会撞到一起
  host_slug="$(printf '%s' "$target" | sed 's|^/||; s|/|_|g')"

  echo "## $target"
  for name in $INSTALL_LIST; do
    src="$SKILLS_SRC/$name/"
    dest="$target/$name"
    if [ ! -d "$src" ]; then
      if [ "$name" = "zyx" ]; then
        echo "  ❌ 核心 zyx 目录缺失：$src" >&2
        FAILED+=("zyx（核心目录缺失）")
      else
        # 可选技能可能未公开/需授权而不在仓库；警告但不阻断其余技能。
        echo "  ⚠️ 跳过 $name：仓库没有 skills/$name（可能是未公开的可选/私有技能）"
      fi
      continue
    fi
    STAGE="$target/.zyx-stage-$name-$$"
    rm -rf "$STAGE"
    mkdir -p "$STAGE"
    cp -R "$src/." "$STAGE/"
    rm -rf "$STAGE/state" "$STAGE/.git" "$STAGE/__pycache__"
    find "$STAGE" -name '*.pyc' -type f -delete 2>/dev/null || true

    if [ ! -f "$STAGE/SKILL.md" ]; then
      rm -rf "$STAGE"; STAGE=""
      if [ "$name" = "zyx" ]; then
        echo "  ❌ zyx 缺少 SKILL.md（核心损坏）" >&2
        FAILED+=("zyx（缺 SKILL.md）")
      else
        # 可选技能打包/登记错误：跳过并保留已安装旧版，不拖垮整轮。
        echo "  ⚠️ 跳过 $name：缺少 SKILL.md（登记或打包错误），已保留旧版"
      fi
      continue
    fi

    backup_parent=""
    if [ -e "$dest" ]; then
      backup_parent="$BACKUP_ROOT/$STAMP/$host_slug"
      mkdir -p "$backup_parent"
      if ! mv "$dest" "$backup_parent/$name"; then
        echo "  ❌ $name 旧目录备份失败，未覆盖" >&2
        rm -rf "$STAGE"; STAGE=""; FAILED+=("$name（备份失败）"); continue
      fi
    fi

    if ! mv "$STAGE" "$dest"; then
      echo "  ❌ $name 安装失败，尝试恢复旧版" >&2
      if [ -n "$backup_parent" ] && [ -d "$backup_parent/$name" ]; then mv "$backup_parent/$name" "$dest"; fi
      rm -rf "$STAGE"; STAGE=""; FAILED+=("$name（写入失败）"); continue
    fi
    STAGE=""
  done

  # 运行期素材镜像：只按清单登记的 mirror 做，仓库是唯一事实源
  local mdir mfrom mto
  while IFS=$'\x1f' read -r mdir mfrom mto; do
    [ -z "$mdir" ] && continue
    [ -d "$ROOT/$mfrom" ] || continue
    [ -d "$target/$mdir" ] || continue
    rm -rf "$target/$mdir/$mto"
    mkdir -p "$target/$mdir/$mto"
    cp -R "$ROOT/$mfrom/." "$target/$mdir/$mto/"
    echo "  🎞 素材镜像 $mfrom → $mdir/$mto"
  done < <(python3 "$DEPS_PY" mirrors)

  # 清理退役目录（改名/合并后遗留的旧技能目录，会和接任者抢触发词）
  local rdir replaced since
  while IFS=$'\x1f' read -r rdir replaced since; do
    [ -z "$rdir" ] && continue
    if [ -e "$target/$rdir" ]; then
      mkdir -p "$BACKUP_ROOT/$STAMP/$host_slug"
      mv "$target/$rdir" "$BACKUP_ROOT/$STAMP/$host_slug/$rdir"
      echo "  🗑 退役目录 $rdir 已移出（由 $replaced 接任，since $since）"
    fi
  done < <(python3 "$DEPS_PY" retired)
  echo
}

echo "===== ZYX 安装 ====="
echo "仓库根目录: $ROOT"
echo "安装目标: ${#TARGETS[@]} 个宿主目录"
echo

for t in "${TARGETS[@]}"; do
  install_into "$t"
done

if [ "${#FAILED[@]}" -gt 0 ]; then
  echo "## 安装未全部完成" >&2
  for f in "${FAILED[@]}"; do echo "  ❌ $f" >&2; done
  echo "  修好清单或补上文件后重跑：bash scripts/install.sh" >&2
  exit 1
fi

# 可选：安装外部 git / npx 依赖（每个宿主各装一份）
if [ "$INSTALL_DEPS" -eq 1 ]; then
  for t in "${TARGETS[@]}"; do
    echo "## 安装外部依赖 → $t"
    while IFS=$'\x1f' read -r id dir source required parent url install notes; do
      [ -z "$dir" ] && continue
      if [ "$source" = "git" ]; then
        if [ -d "$t/$dir" ]; then
          echo "  ℤ [$id] $dir 已存在，跳过克隆。"
        else
          echo "  ⬇ [$id] 克隆 $dir ← $url"
          git clone --depth 1 "$url" "$t/$dir" || echo "  ❌ [$id] 克隆失败，请手动: $install"
        fi
      elif [ "$source" = "npx" ]; then
        if [ -d "$t/$dir" ]; then
          echo "  ℤ [$id] $dir 已存在，跳过 npx。"
        else
          echo "  ⬇ [$id] 执行: $install"
          bash -c "$install" || echo "  ❌ [$id] 安装失败，请手动执行: $install"
        fi
      fi
    done < <(python3 "$DEPS_PY" deps)
    echo
  done
fi

# 自检：版本/清单一致性先跑，再跑 doctor
echo "## 安装后自检"
if [ -f "$SKILLS_SRC/zyx/scripts/check-versions.py" ]; then
  python3 "$SKILLS_SRC/zyx/scripts/check-versions.py" --dir "${TARGETS[0]}" || true
fi
if [ -f "${TARGETS[0]}/zyx/scripts/doctor.sh" ]; then
  bash "${TARGETS[0]}/zyx/scripts/doctor.sh" || true
else
  echo "  ⚠ 未找到 zyx/scripts/doctor.sh，跳过自检。"
fi

echo
echo "安装完成：${#TARGETS[@]} 个宿主目录已与仓库清单对齐。"
echo "核对漂移：python3 skills/zyx/scripts/drift-check.py"
