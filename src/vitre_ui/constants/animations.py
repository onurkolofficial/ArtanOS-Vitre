# -*- coding: utf-8 -*-
"""
Vitre UI - Animation & Timing Tokens (src/vitre_ui/constants/animations.py)
Defines fluid durations, delays, and physics-inspired easing parameters for animations.
"""

# =============================================================================
# Animation Durations (Milliseconds)
# =============================================================================
DURATION_INSTANT = 0
DURATION_MICRO = 60         # Button press scale, instant visual feedback
DURATION_FAST = 100          # Quick fades, icon color shifts, micro hover transitions
DURATION_NORMAL = 130        # Standard dock sliding, card layout adjustments, menus
DURATION_MEDIUM = 180        # Window state transitions, drawers, flyouts
DURATION_SMOOTH = 200        # Standard modal sheets, popups, accordion expands
DURATION_SLOW = 300          # Full-screen overlays, wallpaper transitions
DURATION_CROSSFADE = 250     # Theme transition crossfades, page crossfades
DURATION_SPLASH = 600        # Initial splash or boot transitions

# =============================================================================
# Interaction Delays & Timers (Milliseconds)
# =============================================================================
DELAY_TOOLTIP_SHOW = 400     # Standard tooltip hover appearance delay
DELAY_TOOLTIP_HIDE = 150     # Tooltip disappearance grace period
DELAY_DOCK_PREVIEW = 180     # Dock icon hover before showing window preview popup
DELAY_DOCK_PREVIEW_HIDE = 350 # Grace period before hiding preview when leaving
DELAY_PEEK_REVERT = 120      # Desktop peek preview revert delay

TIMER_SPINNER_INTERVAL = 25  # Loading spinner tick interval
TIMER_THUMB_RETRY_1 = 350    # First window preview thumbnail retry delay
TIMER_THUMB_RETRY_2 = 700    # Second window preview thumbnail retry delay

# =============================================================================
# Easing Curve Names
# =============================================================================
EASING_DEFAULT = "OutCubic"
EASING_DECELERATE = "OutQuad"
EASING_ACCELERATE = "InCubic"
EASING_SMOOTH = "InOutCubic"
EASING_BOUNCE = "OutBounce"

__all__ = [
    "DURATION_INSTANT",
    "DURATION_MICRO",
    "DURATION_FAST",
    "DURATION_NORMAL",
    "DURATION_MEDIUM",
    "DURATION_SMOOTH",
    "DURATION_SLOW",
    "DURATION_CROSSFADE",
    "DURATION_SPLASH",
    "DELAY_TOOLTIP_SHOW",
    "DELAY_TOOLTIP_HIDE",
    "DELAY_DOCK_PREVIEW",
    "DELAY_DOCK_PREVIEW_HIDE",
    "DELAY_PEEK_REVERT",
    "TIMER_SPINNER_INTERVAL",
    "TIMER_THUMB_RETRY_1",
    "TIMER_THUMB_RETRY_2",
    "EASING_DEFAULT",
    "EASING_DECELERATE",
    "EASING_ACCELERATE",
    "EASING_SMOOTH",
    "EASING_BOUNCE",
]

