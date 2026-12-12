#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=utils/lib.sh
source "${SCRIPT_DIR}/utils/lib.sh"

echo "=== BRANCH ==="
git rev-parse --abbrev-ref HEAD

echo ""
echo "=== HEAD COMMIT ==="
git log -1 --oneline

echo ""
echo "=== RECENT COMMITS ==="
git log --oneline -15

echo ""
echo "=== WORKING TREE ==="
if git status --porcelain | grep -q .; then
  git status --porcelain
else
  echo "(clean)"
fi

echo ""
echo "=== WORKTREES ==="
git worktree list


echo ""
echo "=== TASK FILES ==="
TASKS_DIR="$(lw_tasks_dir)"
ls "$TASKS_DIR" 2>/dev/null | grep -E '^T[0-9]+-' || echo "(nessun task file in ${TASKS_DIR})"
