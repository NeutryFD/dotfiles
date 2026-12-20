#!/usr/bin/env bash

# =============================================================================
# AI Usage Script for Polybar
# Remaining share of an AI subscription's session and weekly limits, with the time to each reset
# Providers: anthropic (Claude, OAuth token Claude Code stores in <config dir>/.credentials.json)
# Tokens are only sent to the provider's API; responses are cached
# Fonts T8 (icon) and T7 (bold percentage) are defined in the ai-usage bars
#
# AI_USAGE_PROVIDER picks the provider (default anthropic)
# AI_USAGE_INTERVAL sets how often, in seconds, the limits are fetched (default 300, minimum 60)
# AI_USAGE_ACCOUNTS lists label=config-dir pairs, e.g. "P=$HOME/.claude T=$HOME/.claude-team"
#   (default: $HOME/.claude without a label); the shown account persists across restarts
#
# Usage:
#   ai_usage.sh           print once
#   ai_usage.sh --tail    print every REFRESH_SECONDS; SIGUSR1 fetches the limits now,
#                         SIGUSR2 switches to the next account
# =============================================================================

PROVIDER=${AI_USAGE_PROVIDER:-anthropic}
REFRESH_SECONDS=60
CACHE_SECONDS=${AI_USAGE_INTERVAL:-300}
# Usage endpoints rate-limit frequent polling
[[ "$CACHE_SECONDS" =~ ^[0-9]+$ ]] && (( CACHE_SECONDS >= 60 )) || CACHE_SECONDS=60
FORCE_MIN_SECONDS=15
BACKOFF_SECONDS=900
LOW_THRESHOLD=20
MID_THRESHOLD=50

CACHE_DIR=${XDG_CACHE_HOME:-$HOME/.cache}/ai-usage
ACCOUNT_FILE=$CACHE_DIR/$PROVIDER.account
read -ra ACCOUNTS <<<"${AI_USAGE_ACCOUNTS:-=$HOME/.claude}"

source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/colors.sh"

ICON_COLOR=$COLOR_ICON
STALE_COLOR=$COLOR_FOREGROUND_ALT
HIGH_COLOR=$COLOR_OK
MID_COLOR=$COLOR_WARN
LOW_COLOR=$COLOR_ALERT
SEPARATOR_COLOR=$COLOR_MUTED
COUNTDOWN_COLOR=$COLOR_MUTED

GAP="%{O8}"
SEPARATOR="%{O6}%{T7}%{F$SEPARATOR_COLOR}│%{F-}%{T-}%{O6}"
FORCE=0
NO_TOKEN=0
NO_TOKEN_LABEL="sin sesión"

# =============================================================================
# PROVIDERS
# =============================================================================
# Each provider prints {"session": {"left", "resets_at"}, "weekly": {"left", "resets_at"}}
# with left in % (integer) and resets_at in ISO 8601, or fails

anthropic_icon="󰚩"

anthropic_fetch() {
    local credentials=$ACCOUNT_DIR/.credentials.json
    local token expires response
    token=$(jq -r '.claudeAiOauth.accessToken // empty' "$credentials" 2>/dev/null) || return 2
    [[ -n "$token" ]] || return 2
    # Only Claude Code refreshes the token; wait for it instead of backing off
    expires=$(jq -r '.claudeAiOauth.expiresAt // 0' "$credentials" 2>/dev/null)
    (( expires / 1000 > $(date +%s) )) || return 2

    # Header from stdin: a token in the arguments would show up in ps
    response=$(printf 'Authorization: Bearer %s\n' "$token" | curl -sS -m 10 \
        https://api.anthropic.com/api/oauth/usage \
        -H @- \
        -H "anthropic-beta: oauth-2025-04-20" 2>/dev/null) || return 1

    jq -ce '
        def window: {left: (100 - .utilization | floor), resets_at};
        {session: (.five_hour | window), weekly: (.seven_day | if . then window else null end)}
    ' <<<"$response" 2>/dev/null
}

# =============================================================================
# ACCOUNTS
# =============================================================================
load_account() {
    local index
    index=$(cat "$ACCOUNT_FILE" 2>/dev/null)
    [[ "$index" =~ ^[0-9]+$ ]] && (( index < ${#ACCOUNTS[@]} )) || index=0
    ACCOUNT_INDEX=$index
    ACCOUNT_LABEL=${ACCOUNTS[index]%%=*}
    ACCOUNT_DIR=${ACCOUNTS[index]#*=}
    CACHE_FILE=$CACHE_DIR/$PROVIDER${ACCOUNT_LABEL:+-$ACCOUNT_LABEL}.json
    BACKOFF_FILE=$CACHE_DIR/$PROVIDER${ACCOUNT_LABEL:+-$ACCOUNT_LABEL}.backoff
}

next_account() {
    mkdir -p "$CACHE_DIR"
    echo $(( (ACCOUNT_INDEX + 1) % ${#ACCOUNTS[@]} )) >"$ACCOUNT_FILE"
    load_account
}

# =============================================================================
# DISPLAY
# =============================================================================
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
    NO_TOKEN=0
    local max_age=$CACHE_SECONDS
    (( FORCE )) && max_age=$FORCE_MIN_SECONDS
    (( $(file_age "$CACHE_FILE") < max_age )) && return 0
    (( $(file_age "$BACKOFF_FILE") < BACKOFF_SECONDS )) && return 1
    declare -F "${PROVIDER}_fetch" >/dev/null || return 1

    local usage rc
    mkdir -p "$CACHE_DIR"
    usage=$("${PROVIDER}_fetch")
    rc=$?
    if (( rc == 0 )); then
        printf '%s\n' "$usage" >"$CACHE_FILE"
        rm -f "$BACKOFF_FILE"
    else
        # Rate limited: keep the old cache, retry later; rc 2 means no usable token yet
        if (( rc == 2 )); then NO_TOKEN=1; else touch "$BACKOFF_FILE"; fi
        return 1
    fi
}

reset_secs() {
    local at
    at=$(jq -r --arg w "$1" '.[$w].resets_at // empty' "$CACHE_FILE" 2>/dev/null)
    [[ -n "$at" ]] || return 1
    echo $(( $(date -d "$at" +%s) - $(date +%s) ))
}

left_percent() {
    local left secs
    left=$(jq -r --arg w "$1" '.[$w].left // empty' "$CACHE_FILE" 2>/dev/null)
    # A window past its reset is full again, even if the cache predates it
    if [[ -n "$left" ]] && secs=$(reset_secs "$1") && (( secs <= 0 )); then
        left=100
    fi
    echo "$left"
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

# Time left until the window resets, compact: 26m, 13h05m, 2d
reset_in() {
    local secs
    secs=$(reset_secs "$1") && (( secs > 0 )) || return
    if (( secs < 3600 )); then
        echo "$(( secs / 60 ))m"
    elif (( secs < 86400 )); then
        printf '%dh%02dm\n' $(( secs / 3600 )) $(( secs % 3600 / 60 ))
    else
        echo "$(( secs / 86400 ))d"
    fi
}

countdown() {
    local in
    in=$(reset_in "$1")
    [[ -n "$in" ]] && printf '%%{O6}%s' "$(value "$COUNTDOWN_COLOR" "$in")"
}

print_usage() {
    fetch_usage

    local provider_icon="${PROVIDER}_icon" session weekly label
    provider_icon=${!provider_icon:-󰚩}
    session=$(left_percent session)
    weekly=$(left_percent weekly)
    # Stale numbers would look current, e.g. a session past its reset reads 100%
    if (( NO_TOKEN )); then
        [[ -n "$ACCOUNT_LABEL" ]] && label="%{O6}$(value "$STALE_COLOR" "$ACCOUNT_LABEL")"
        echo "$(icon "$STALE_COLOR" "$provider_icon")$label $GAP$(value "$STALE_COLOR" "$NO_TOKEN_LABEL")"
        return
    fi
    if [[ ! "$session" =~ ^[0-9]+$ ]]; then
        icon "$STALE_COLOR" "$provider_icon"
        [[ -n "$ACCOUNT_LABEL" ]] && printf '%%{O6}%s' "$(value "$STALE_COLOR" "$ACCOUNT_LABEL")"
        echo
        return
    fi

    local out icon_color=$ICON_COLOR
    (( $(file_age "$CACHE_FILE") > CACHE_SECONDS * 3 )) && icon_color=$STALE_COLOR
    [[ -n "$ACCOUNT_LABEL" ]] && label="%{O6}$(value "$icon_color" "$ACCOUNT_LABEL")"
    out="$(icon "$icon_color" "$provider_icon")$label $GAP$(value "$(level_color "$session")" "${session}%")$(countdown session)"
    if [[ "$weekly" =~ ^[0-9]+$ ]]; then
        out+="$SEPARATOR$(value "$(level_color "$weekly")" "${weekly}% W")$(countdown weekly)"
    fi
    echo "$out"
}

tail_usage() {
    trap 'FORCE=1; kill "$sleep_pid" 2>/dev/null' USR1
    trap 'next_account; kill "$sleep_pid" 2>/dev/null' USR2
    while true; do
        print_usage
        FORCE=0
        sleep "$REFRESH_SECONDS" &
        sleep_pid=$!
        wait "$sleep_pid"
    done
}

load_account

case "${1:-}" in
    --tail)   tail_usage ;;
    *)        print_usage ;;
esac
