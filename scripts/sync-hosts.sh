#!/usr/bin/env bash
# sync-hosts.sh — 兼容入口：install.sh 现在默认就装到所有已存在的宿主目录。
# 保留本文件只为旧命令不失效；逻辑全部收在 install.sh 一处，避免两份清单各自漂移。
# 用法: bash scripts/sync-hosts.sh [--install-deps] [--list-hosts]

set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "（sync-hosts.sh 已并入 install.sh：默认即同步全部宿主目录）"
exec bash "$ROOT/scripts/install.sh" "$@"
