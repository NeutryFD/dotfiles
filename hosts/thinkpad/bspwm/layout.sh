#!/bin/bash

# ============================================================================
# ThinkPad (laptop) monitor and polybar layout, sourced by bspwmrc
# ============================================================================

# Monitor definitions
LAPTOP_DISPLAY="eDP"
HDMI_PORT="HDMI-A-0"
DP_PORT="DisplayPort-0"
DISPLAY_DP=$DP_PORT
DISPLAY_HDMI=$HDMI_PORT

# winit derives ~1.7x from the laptop panel's size in mm; match polybar's dpi = 96 for the gearbox panels
export WINIT_X11_SCALE_FACTOR=1

POLYBAR_CONFIG="$HOME/.config/dotfiles-host/polybar/thinkpad.conf"
POLYBAR_VERTICAL_CONFIG="$HOME/.config/dotfiles-host/polybar/thinkpad-vertical.conf"

# Main polybar layout, set by polybar/scripts/toggle-layout.sh
BAR_LAYOUT=$(cat "$HOME/.cache/bar-layout" 2>/dev/null)
[ "$BAR_LAYOUT" == "vertical" ] || BAR_LAYOUT="horizontal"

if [ "$BAR_LAYOUT" == "vertical" ]; then
    "$HOME/.config/polybar/scripts/bspwm_desktops_daemon.sh" &
fi

# Launch the full bar set on the main monitor
# Usage: launch_main_bars <monitor> <desktops>
#   desktops - number of desktops on <monitor>, for the vertical bar slots
launch_main_bars() {
    local monitor=$1
    local desktops=$2

    if [ "$BAR_LAYOUT" == "vertical" ]; then
        launch_left_bar "$POLYBAR_VERTICAL_CONFIG" "$monitor" vbar- "$desktops"
        launch_polybar "$POLYBAR_VERTICAL_CONFIG" "$monitor" \
            top-battery top-gearbox top-privacy top-ai-usage top-banner top-volume top-music \
            bottom-resources bottom-vpn bottom-wifi bottom-ethernet

        # visible bar edge 64 + 8 gap - window_gap
        bspc config -m "$monitor" left_padding 66
    else
        launch_polybar "$POLYBAR_CONFIG" "$monitor" \
            thinkpad-bspwm thinkpad-gearbox thinkpad-privacy thinkpad-ai-usage thinkpad-banner thinkpad-volume thinkpad-music thinkpad-clock \
            thinkpad-left thinkpad-status thinkpad-vpn thinkpad-wifi thinkpad-ethernet
    fi
}

# Launch the bars on an external monitor: the main vertical set, or the smaller horizontal one
# Usage: launch_ext_bars <monitor> <desktops>
launch_ext_bars() {
    local monitor=$1
    local desktops=$2

    if [ "$BAR_LAYOUT" == "vertical" ]; then
        launch_main_bars "$monitor" "$desktops"
        bspc config -m "$monitor" top_padding    38
        bspc config -m "$monitor" bottom_padding 38
    else
        launch_polybar "$POLYBAR_CONFIG" "$monitor" \
            thinkpad-ext-banner thinkpad-ext-vpn thinkpad-ext-bspwm thinkpad-ext-music thinkpad-ext-right

        # External bars are smaller (27px) than internal (35px)
        bspc config -m "$monitor" top_padding    30
        bspc config -m "$monitor" bottom_padding 8
        bspc config -m "$monitor" left_padding   8
    fi
}

if [ $(connected_monitors) -eq 3 ]; then
    # Three monitors: DisplayPort + HDMI + Internal

    # Determine which ports are connected
    if is_connected "$HDMI_PORT" && is_connected "$DP_PORT"; then
        DISPLAY_DP=$DP_PORT
        DISPLAY_HDMI=$HDMI_PORT
    fi

    # Configure displays
    xrandr --auto
    xrandr --output "$LAPTOP_DISPLAY"  --rate 60
    xrandr --output "$DISPLAY_DP"      --rate 60 --left-of "$LAPTOP_DISPLAY"
    xrandr --output "$DISPLAY_HDMI"    --rate 60 --left-of "$DISPLAY_DP"

    # Assign workspaces to monitors
    bspc monitor "$DISPLAY_HDMI"    -d 1 2 3
    bspc monitor "$DISPLAY_DP"      -d 4 5 6
    bspc monitor "$LAPTOP_DISPLAY"  -d 7 8 9

    # Set monitor order (left to right)
    bspc wm --reorder-monitors "$DISPLAY_HDMI" "$DISPLAY_DP" "$LAPTOP_DISPLAY"

    # Launch polybar for each monitor
    launch_main_bars "$LAPTOP_DISPLAY" 3

    launch_ext_bars "$DISPLAY_DP"   3
    launch_ext_bars "$DISPLAY_HDMI" 3


elif [ $(connected_monitors) -eq 2 ]; then
    # Two monitors: External + Internal

    EXTERNAL_DISPLAY=""

    # Detect which port is in use
    if is_connected "$HDMI_PORT"; then
        EXTERNAL_DISPLAY=$HDMI_PORT
    elif is_connected "$DP_PORT"; then
        EXTERNAL_DISPLAY=$DP_PORT
    fi

    # Configure displays
    xrandr --output "$LAPTOP_DISPLAY"   --rate 60 --auto \
           --output "$EXTERNAL_DISPLAY" --rate 60 --auto --right-of "$LAPTOP_DISPLAY"

    # Assign workspaces to monitors
    bspc monitor "$EXTERNAL_DISPLAY" -d 1 2 3 4 5
    bspc monitor "$LAPTOP_DISPLAY"   -d 6 7 8 9 10
    bspc wm --reorder-monitors "$LAPTOP_DISPLAY" "${DISPLAY_HDMI:-$DISPLAY_DP}"

    # Launch polybar
    launch_polybar "$POLYBAR_CONFIG" "$LAPTOP_DISPLAY" \
        thinkpad-ext-banner thinkpad-ext-vpn thinkpad-ext-bspwm thinkpad-ext-music thinkpad-ext-right

    launch_main_bars "$EXTERNAL_DISPLAY" 5

    bspc config -m "$EXTERNAL_DISPLAY" top_padding    38
    bspc config -m "$EXTERNAL_DISPLAY" bottom_padding 38

else
    # Single monitor: Internal only

    xrandr --auto
    xrandr --output "$LAPTOP_DISPLAY" --rate 60
    bspc wm --reorder-monitors "$LAPTOP_DISPLAY"

    # All workspaces on internal monitor
    bspc monitor "$LAPTOP_DISPLAY" -d 1 2 3 4 5 6 7 8 9 10

    # Migrate windows from disconnected external monitors
    for wid in $(bspc query -N -n .window); do
        CURRENT_DESKTOP=$(bspc query -D -n "$wid" --names)
        bspc node "$wid" --to-monitor "$LAPTOP_DISPLAY" -d "$CURRENT_DESKTOP"
    done

    # Launch polybar
    launch_main_bars "$LAPTOP_DISPLAY" 10

fi
