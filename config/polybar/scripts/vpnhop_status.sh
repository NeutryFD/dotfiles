#!/usr/bin/env bash

# =============================================================================
# VPN Status Script for Polybar
# One capsule for vpnhop: active VPNs, then their sshuttle tunnels
# Falls back to vpn-nmcli.sh when vpnhop or jq is missing
#
# Usage:
#   vpnhop_status.sh    print once
# =============================================================================

SCRIPT_DIR="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"

source "$SCRIPT_DIR/colors.sh"

ON_COLOR=$COLOR_OK
DIM_COLOR=$COLOR_FOREGROUND_ALT
SEPARATOR_COLOR=$COLOR_MUTED
VPN_ICON="󰖂"
TUNNEL_ICON="󱠽"

# %{O6}: the icon overhangs its advance
part() {
    if (( $# > 1 )); then
        echo "%{F$ON_COLOR}$1%{F-}%{O6} $(names "${@:2}")"
    else
        echo "%{F$DIM_COLOR}$1%{O6} off%{F-}"
    fi
}

# Single item by name, several as "first +N"
names() {
    if (( $# == 1 )); then
        echo "$1"
    else
        echo "$1 +$(( $# - 1 ))"
    fi
}

if ! command -v vpnhop >/dev/null 2>&1 || ! command -v jq >/dev/null 2>&1 \
    || ! json=$(vpnhop status --json 2>/dev/null); then
    exec "$SCRIPT_DIR/vpn-nmcli.sh" --icons
fi

mapfile -t vpns < <(jq -r '
    [.clients[] | select(.vpn.up) | .name] + [.unmanaged.vpns[] | .iface // .type] | .[]' <<<"$json")
# Outer tunnels first, so a nested pair reads "outer +1"
mapfile -t tunnels < <(jq -r '
    ([.clients[] | .tunnels[] | select(.up)] | sort_by(.nested_in != null) | .[].name),
    (.unmanaged.tunnels[] | .remote // "sshuttle")' <<<"$json")

if (( ${#vpns[@]} == 0 && ${#tunnels[@]} == 0 )); then
    echo "%{F$DIM_COLOR}$VPN_ICON%{O6} off%{F-}"
    exit 0
fi

out=$(part "$VPN_ICON" "${vpns[@]}")
(( ${#tunnels[@]} > 0 )) && out+="%{O8}%{F$SEPARATOR_COLOR}│%{F-}%{O8}$(part "$TUNNEL_ICON" "${tunnels[@]}")"
echo "$out"
