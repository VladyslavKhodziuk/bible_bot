#!/usr/bin/env bash
# Stop-хук: не даёт закончить ход, пока HANDOFF.md не отражает последнюю работу.
# Блокирует один раз за ход (stop_hook_active), чтобы не зациклиться.
cat | grep -q '"stop_hook_active": *true' && exit 0
cd "$(git rev-parse --show-toplevel 2>/dev/null)" || exit 0
git status --porcelain | grep -q 'HANDOFF.md' && exit 0
if ! git diff --quiet HEAD -- . ':!HANDOFF.md' \
  || [ "$(git log -1 --format=%H -- HANDOFF.md)" != "$(git rev-parse HEAD)" ]; then
  echo "Обнови HANDOFF.md по правилу «Конец сессии» из CLAUDE.md (где остановились, что дальше)." >&2
  exit 2
fi
