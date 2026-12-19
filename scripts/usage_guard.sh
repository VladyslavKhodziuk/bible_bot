#!/usr/bin/env bash
# Стоп-кран по лимиту Claude Code (правило владельца): при ≥90% работа останавливается,
# владелец получает уведомление на рабочий стол.
#   usage_guard.sh statusline — вход статус-строки: сохраняет rate_limits в кэш и печатает их;
#   usage_guard.sh            — хук (UserPromptSubmit/PreToolUse): читает rate_limits из входа
#                               хука или из кэша и при ≥90% возвращает continue:false.
# shortcut: процент берётся только из rate_limits, которые Claude Code отдаёт статус-строке;
# где статус-строка не запускается (вкладка Code в десктоп-приложении), кэш не обновляется —
# там правило выполняет сам Claude через get_usage (см. CLAUDE.md).
LIMIT=${CLAUDE_USAGE_STOP_PCT:-90}
CACHE="$HOME/.claude/usage-guard.json"
input=$(cat)

if [ "$1" = statusline ]; then
  rl=$(jq -c '.rate_limits // empty' <<<"$input" 2>/dev/null)
  [ -n "$rl" ] && printf '%s' "$rl" >"$CACHE"
  jq -r '"5ч: \(.rate_limits.five_hour.used_percentage // "?")% · неделя: \(.rate_limits.seven_day.used_percentage // "?")%"' <<<"$input" 2>/dev/null
  exit 0
fi

rl=$(jq -c '.rate_limits // empty' <<<"$input" 2>/dev/null)
[ -z "$rl" ] && [ -f "$CACHE" ] && rl=$(cat "$CACHE")
[ -z "$rl" ] && exit 0
# Окна, которые уже сбросились (resets_at в прошлом), не считаем: кэш мог устареть.
pct=$(jq -r '[.five_hour, .seven_day] | map(select(. != null and .used_percentage != null
  and ((.resets_at // 0) == 0 or .resets_at > now)) | .used_percentage) | (max // 0) | floor' <<<"$rl" 2>/dev/null)
[ -z "$pct" ] || [ "$pct" -lt "$LIMIT" ] && exit 0

msg="Лимит Claude Code: ${pct}% (порог ${LIMIT}%). Работа остановлена: обнови HANDOFF.md и продолжи после сброса лимита."
command -v notify-send >/dev/null && notify-send -u critical "Claude Code" "$msg" 2>/dev/null
jq -n --arg m "$msg" '{continue: false, stopReason: $m, systemMessage: $m}'
