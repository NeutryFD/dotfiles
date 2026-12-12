#!/usr/bin/env bash

# =============================================================================
# Gamepad Battery Script for Polybar
# Icon and battery level, coloured like the mouse, while a PlayStation controller is connected
# (DualSense, DualSense Edge, DualShock 4), grey icon otherwise
# Requires the dualsense CLI from the gearbox repo (make && sudo make install)
# Fonts T8 (gamepad icon) and T7 (bold percentage) are defined in the gearbox bars
#
# Usage:
#   dualsense_battery.sh           print once
#   dualsense_battery.sh --tail    print every REFRESH_SECONDS; SIGUSR1 refreshes now
#   dualsense_battery.sh --status  show every controller in a rofi message box
# =============================================================================

REFRESH_SECONDS=10
LOW_THRESHOLD=20
MID_THRESHOLD=50

source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/colors.sh"

# Same palette as mm712_battery.sh
ICON_COLOR=$COLOR_ICON
DISCONNECTED_COLOR=$COLOR_FOREGROUND_ALT
HIGH_COLOR=$COLOR_OK
MID_COLOR=$COLOR_WARN
LOW_COLOR=$COLOR_ALERT

GAMEPAD_ICON="󰊴"
# The gamepad glyph is wider than the mouse one: extra gap before the percentage
GAP="%{O4}"

icon() {
    printf '%%{T8}%%{F%s}%s%%{F-}%%{T-}' "$1" "$2"
}

value() {
    printf '%%{T7}%%{F%s}%s%%{F-}%%{T-}' "$1" "$2"
}

disconnected() {
    icon "$DISCONNECTED_COLOR" "$GAMEPAD_ICON"
    echo
}

print_battery() {
    # Exit code 3: no controller connected
    local status percent
    if ! command -v dualsense >/dev/null 2>&1 || ! status=$(dualsense battery --json 2>/dev/null); then
        disconnected
        return
    fi

    local color
    percent=$(jq -r '.battery_percent' <<<"$status")
    if [[ ! "$percent" =~ ^[0-9]+$ ]]; then
        icon "$ICON_COLOR" "$GAMEPAD_ICON"
        echo
        return
    fi

    if (( percent <= LOW_THRESHOLD )); then
        color=$LOW_COLOR
    elif (( percent <= MID_THRESHOLD )); then
        color=$MID_COLOR
    else
        color=$HIGH_COLOR
    fi

    echo "$(icon "$ICON_COLOR" "$GAMEPAD_ICON") $GAP$(value "$color" "${percent}%")"
}

show_status() {
    local status
    if ! command -v dualsense >/dev/null 2>&1; then
        rofi -e "dualsense is not installed"
        return
    fi
    if status=$(dualsense status 2>&1); then
        rofi -e "DUALSENSE
${status}"
    else
        rofi -e "No controller connected
${status}"
    fi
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
    --status) show_status ;;
    *)        print_battery ;;
esac
