#!/usr/bin/env bash

# =============================================================================
# Xbox Controller Battery Script for Polybar
# Icon and battery level while an Xbox One / Series controller is connected, grey icon otherwise
# The driver reports a coarse level, shown as an approximate percentage
# Requires the xbox CLI from the gearbox repo (make && sudo make install) and the xone driver
# Fonts T8 (controller icon) and T7 (bold percentage) are defined in the gamepads bars
#
# Usage:
#   xbox_battery.sh           print once
#   xbox_battery.sh --tail    print every REFRESH_SECONDS; SIGUSR1 refreshes now
# =============================================================================

REFRESH_SECONDS=10

source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/colors.sh"

# Same palette as mm712_battery.sh
ICON_COLOR=$COLOR_ICON
DISCONNECTED_COLOR=$COLOR_FOREGROUND_ALT
HIGH_COLOR=$COLOR_OK
MID_COLOR=$COLOR_WARN
LOW_COLOR=$COLOR_ALERT

XBOX_ICON="󰖺"

icon() {
    printf '%%{T8}%%{F%s}%s%%{F-}%%{T-}' "$1" "$2"
}

value() {
    printf '%%{T7}%%{F%s}%s%%{F-}%%{T-}' "$1" "$2"
}

disconnected() {
    icon "$DISCONNECTED_COLOR" "$XBOX_ICON"
    echo
}

print_battery() {
    # Exit code 3: no controller connected
    local status color label
    if ! command -v xbox >/dev/null 2>&1 || ! status=$(xbox battery --json 2>/dev/null); then
        disconnected
        return
    fi

    case "$(jq -r '.battery_level' <<<"$status")" in
        critical) color=$LOW_COLOR;  label="5%" ;;
        low)      color=$LOW_COLOR;  label="25%" ;;
        normal)   color=$MID_COLOR;  label="50%" ;;
        high)     color=$HIGH_COLOR; label="75%" ;;
        full)     color=$HIGH_COLOR; label="100%" ;;
        *)
            icon "$ICON_COLOR" "$XBOX_ICON"
            echo
            return
            ;;
    esac

    echo "$(icon "$ICON_COLOR" "$XBOX_ICON") $(value "$color" "$label")"
}

tail_battery() {
    trap 'kill "$sleep_pid" 2>/dev/null' USR1
    while true; do
        print_battery
        sleep "$REFRESH_SECONDS" &
        sleep_pid=$!
        wait "$sleep_pid"
    done
}

case "${1:-}" in
    --tail)   tail_battery ;;
    *)        print_battery ;;
esac
