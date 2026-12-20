#!/bin/bash

# =============================================================================
# kanata indicator for Polybar
# Grey crossed-out crosshairs outside mouse mode, green crosshairs while mouse mode (Super+Z) is on
# =============================================================================
# Usage: kanata_status.sh           - tail mode: print the icon whenever it changes
#        kanata_status.sh --notify  - notification with the mouse mode keys (left click)
#        kanata_status.sh --toggle  - start or stop kanata.service (right click)

# Must match --port in config/kanata/kanata.service
PORT=127.0.0.1:7070
INTERVAL=3

OFF_ICON="󰽅"
ON_ICON="󰆣"

source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/colors.sh"

render() {
    case "$1" in
        "") echo "%{F${COLOR_SUBTLE}}${OFF_ICON}%{F-}" ;;
        raton|super-raton|lento) echo "%{F${COLOR_OK}}${ON_ICON}%{F-}" ;;
        *) echo "%{F${COLOR_ICON}}${OFF_ICON}%{F-}" ;;
    esac
}

# Active layer, then one line per layer change until kanata stops
layers() {
    kanata msg -p "$PORT" current-layer 2>/dev/null || return
    kanata msg -p "$PORT" event-stream 2>/dev/null | jq --unbuffered -r '.LayerChange.new // empty'
}

# Keys from config/kanata/layers.kbd; the stack tag replaces the previous notification
notify() {
    local state=stopped
    systemctl --user is-active --quiet kanata && state=running
    notify-send -a kanata -t 8000 -h string:x-dunst-stack-tag:kanata "Kanata: $state" \
"Super+Z   mouse mode on/off
hjkl ←↓↑→ move the cursor
hold f    slow, precise moves
Space     left click
Enter     right click
m         middle click
u / d     scroll up / down
Right-click pill: start/stop"
}

case "${1:-}" in
    "")
        last=""
        while true; do
            while read -r layer; do
                line=$(render "$layer")
                [[ "$line" != "$last" ]] && echo "$line" && last=$line
            done < <(layers)
            line=$(render "")
            [[ "$line" != "$last" ]] && echo "$line" && last=$line
            sleep "$INTERVAL"
        done
        ;;
    --notify) notify ;;
    --toggle)
        if systemctl --user is-active --quiet kanata; then
            systemctl --user stop kanata
        else
            systemctl --user start kanata
        fi
        ;;
    *)
        echo "Usage: $0 [--notify|--toggle]" >&2
        exit 1
        ;;
esac
