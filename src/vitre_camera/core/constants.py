# -*- coding: utf-8 -*-
"""
Vitre Camera - Constants and Configuration Defaults
"""

from src.vitre_shell.core.i18n import _

APP_ID = "vitre-camera"
APP_NAME = "vitre-camera"
APP_TITLE = _("Kamera")
APP_VERSION = "1.0.0.202611"

DEFAULT_WIDTH = 840
DEFAULT_HEIGHT = 620
MIN_WIDTH = 480
MIN_HEIGHT = 420

MODE_PHOTO = "photo"
MODE_VIDEO = "video"
ALL_MODES = [MODE_PHOTO, MODE_VIDEO]

ASPECT_RATIO_16_9 = "16:9"
ASPECT_RATIO_4_3 = "4:3"
ALL_ASPECT_RATIOS = [ASPECT_RATIO_16_9, ASPECT_RATIO_4_3]

TIMER_OFF = 0
TIMER_3S = 3
TIMER_5S = 5
TIMER_10S = 10
ALL_TIMERS = [TIMER_OFF, TIMER_3S, TIMER_5S, TIMER_10S]

