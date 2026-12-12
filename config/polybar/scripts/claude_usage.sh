#!/usr/bin/env bash

# =============================================================================
# Claude Usage Script for Polybar
# Remaining share of the 5-hour session and weekly Claude limits
# Reads the OAuth token Claude Code stores in ~/.claude/.credentials.json
# The token is only sent to api.anthropic.com; responses are cached
# Fonts T8 (icon) and T7 (bold percentage) are defined in the claude bars
#
# CLAUDE_USAGE_INTERVAL sets how often, in seconds, the limits are fetched (default 300, minimum 60)
#
# Usage:
#   claude_usage.sh           print once
#   claude_usage.sh --tail    print every REFRESH_SECONDS; SIGUSR1 refreshes now
# =============================================================================

REFRESH_SECONDS=60
CACHE_SECONDS=${CLAUDE_USAGE_INTERVAL:-300}
# The usage endpoint rate-limits frequent polling
[[ "$CACHE_SECONDS" =~ ^[0-9]+$ ]] && (( CACHE_SECONDS >= 60 )) || CACHE_SECONDS=60
BACKOFF_SECONDS=900
LOW_THRESHOLD=20
MID_THRESHOLD=50

CREDENTIALS=${CLAUDE_CREDENTIALS:-$HOME/.claude/.credentials.json}
CACHE_DIR=${XDG_CACHE_HOME:-$HOME/.cache}/claude-usage
CACHE_FILE=$CACHE_DIR/usage.json
BACKOFF_FILE=$CACHE_DIR/backoff
USAGE_URL=https://api.anthropic.com/api/oauth/usage

source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/colors.sh"

ICON_COLOR=$COLOR_ICON
STALE_COLOR=$COLOR_FOREGROUND_ALT
HIGH_COLOR=$COLOR_OK
MID_COLOR=$COLOR_WARN
LOW_COLOR=$COLOR_ALERT
SEPARATOR_COLOR=$COLOR_MUTED

CLAUDE_ICON="󰚩"
GAP="%{O8}"
SEPARATOR="%{O6}%{T7}%{F$SEPARATOR_COLOR}│%{F-}%{T-}%{O6}"

icon() {
    printf '%%{T8}%%{F%s}%s%%{F-}%%{T-}' "$1" "$2"
}

value() {
    printf '%%{T7}%%{F%s}%s%%{F-}%%{T-}' "$1" "$2"
}

file_age() {
    [[ -f "$1" ]] || { echo 999999; return; }
    echo $(( $(date +%s) - $(stat -c %Y "$1") ))
}

fetch_usage() {
    (( $(file_age "$CACHE_FILE") < CACHE_SECONDS )) && return 0
    (( $(file_age "$BACKOFF_FILE") < BACKOFF_SECONDS )) && return 1

    local token response
    token=$(jq -r '.claudeAiOauth.accessToken // empty' "$CREDENTIALS" 2>/dev/null) || return 1
    [[ -n "$token" ]] || return 1

    mkdir -p "$CACHE_DIR"
    # Header from stdin: a token in the arguments would show up in ps
    response=$(printf 'Authorization: Bearer %s\n' "$token" | curl -sS -m 10 "$USAGE_URL" \
        -H @- \
        -H "anthropic-beta: oauth-2025-04-20" 2>/dev/null) || return 1

    if jq -e '.five_hour' >/dev/null 2>&1 <<<"$response"; then
        printf '%s\n' "$response" >"$CACHE_FILE"
        rm -f "$BACKOFF_FILE"
    else
        # Rate limited or expired token: keep the old cache, retry later
        touch "$BACKOFF_FILE"
        return 1
    fi
}

left_percent() {
    jq -r --arg w "$1" '.[$w].utilization // empty | 100 - . | floor' "$CACHE_FILE" 2>/dev/null
}

level_color() {
    if (( $1 <= LOW_THRESHOLD )); then
        echo "$LOW_COLOR"
    elif (( $1 <= MID_THRESHOLD )); then
        echo "$MID_COLOR"
    else
        echo "$HIGH_COLOR"
    fi
}

print_usage() {
    fetch_usage

    local session weekly
    session=$(left_percent five_hour)
    weekly=$(left_percent seven_day)
    if [[ ! "$session" =~ ^[0-9]+$ ]]; then
        icon "$STALE_COLOR" "$CLAUDE_ICON"
        echo
        return
    fi

    local out icon_color=$ICON_COLOR
    (( $(file_age "$CACHE_FILE") > CACHE_SECONDS * 3 )) && icon_color=$STALE_COLOR
    out="$(icon "$icon_color" "$CLAUDE_ICON") $GAP$(value "$(level_color "$session")" "${session}%")"
    # The weekly limit only shows up when it is the tighter one
    if [[ "$weekly" =~ ^[0-9]+$ ]] && (( weekly < session )); then
        out+="$SEPARATOR$(value "$(level_color "$weekly")" "${weekly}% W")"
    fi
    echo "$out"
}

tail_usage() {
    trap 'kill "$sleep_pid" 2>/dev/null' USR1
    while true; do
        print_usage
        sleep "$REFRESH_SECONDS" &
        sleep_pid=$!
        wait "$sleep_pid"
    done
}

case "${1:-}" in
    --tail)   tail_usage ;;
    *)        print_usage ;;
esac
