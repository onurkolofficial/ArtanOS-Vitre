# -*- coding: utf-8 -*-
"""
Artan Vitre UI - Next-Generation Desktop Component Toolkit
Hardware-accelerated frosted glass surfaces, modern typography, responsive layouts,
and fluent interactive controls for Artan Linux native applications.

Modular subpackages:
- `src.vitre_ui.core`: Design tokens, theme engine, application lifecycle, animations, and icons.
- `src.vitre_ui.surfaces`: Window surfaces, acrylic containers, headerbars, tab bars, cards, and desktop panels.
- `src.vitre_ui.controls`: Buttons, inputs, switches, checkboxes, sliders, lists, scrollbars, and menus.
- `src.vitre_ui.dialogs`: Modal dialogs, file pickers, alert sheets, popups, toasts, and tooltips.
- `src.vitre_ui.styles`: Master stylesheet (style.css) and CSS token rendering.
"""

# Core Subsystem
from src.vitre_ui.core import (
    ThemeMode,
    Colors,
    VitrePalette,
    VitreTheme,
    DARK_PALETTE,
    LIGHT_PALETTE,
    theme,
    AppSettings,
    VitreApplication,
    VitreApp,
    LifecycleState,
    SingleInstanceGuard,
    WindowStateManager,
    WidgetAnimator,
    FrostedGlassMixin,
    SvgIconHelper,
    HAS_SVG,
    Breakpoint,
    VitreBreakpoint,
    VitreResponsiveMixin,
    VitreAdaptiveContainer,
    is_widget_valid,
    VitreRegistry,
    VitreElementMixin,
    VitreElement,
    VitreWidget,
)

# Surfaces Subsystem
from src.vitre_ui.surfaces import (
    VitreSurface,
    VitreLauncherSurface,
    VitreWindow,
    VitreHeaderBar,
    VitreWindowControls,
    VitreTabBar,
    VitreTabWidget,
    VitreTabItem,
    VitrePanel,
    DockContainer,
    DockScrollArea,
    VitreCard,
    VitreLayout,
    VitreRow,
    VitreColumn,
    VitreGrid,
    VitreStack,
    VitreGridLayout,
    VitreStackedLayout,
    VitreDesktopSurface,
    VitreDesktopShortcut,
    VitreRubberBand,
)

# Controls Subsystem
from src.vitre_ui.controls import (
    VitreButton,
    VitreInput,
    VitreSearchInput,
    VitreSpacer,
    VitreCheckbox,
    VitreSwitch,
    VitreToggle,
    VitreRadioButton,
    VitreSlider,
    VitreSegmentedControl,
    VitreSelectBox,
    VitreComboBox,
    VitreDropDown,
    VitreBadge,
    VitreText,
    VitreLabel,
    VitreList,
    VitreListItem,
    enable_drag_scroll,
    enable_window_drag_scroll,
    DragScrollFilter,
    VitreScrollBar,
    apply_vitre_scrollbar_style,
    get_scrollbar_stylesheet,
    VitreMenu,
    VitreAppGridCard,
    VitreAppListRow,
    VitreLetterHeader,
)

# Dialogs Subsystem
from src.vitre_ui.dialogs import (
    VitreDialog,
    VitreFileDialog,
    VitreColorDialog,
    VitreFontDialog,
    VitreDialogTitleBar,
    VitreAlert,
    VitrePopup,
    VitreNotification,
    VitreToolTip,
    install_vitre_tooltip_filter,
    DeleteConfirmDialog,
    VitreDeleteConfirmDialog,
    ProtectedFolderDialog,
    VitreProtectedFolderDialog,
)


def __getattr__(name):
    if name in ("AdminAuthDialog", "AppActionConfirmDialog", "OpenWithDialog"):
        import src.vitre_ui.dialogs as _d
        return getattr(_d, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

# Styles Subsystem
from src.vitre_ui.styles import (
    STYLESHEET_PATH,
    get_vitre_stylesheet,
    render_vitre_stylesheet,
)

__all__ = [
    # Theme & Design Tokens
    "ThemeMode",
    "Colors",
    "VitrePalette",
    "VitreTheme",
    "DARK_PALETTE",
    "LIGHT_PALETTE",
    "theme",

    # Application Architecture & Lifecycle
    "VitreApplication",
    "VitreApp",
    "LifecycleState",
    "AppSettings",
    "SingleInstanceGuard",
    "WindowStateManager",

    # Element Registry & Identification
    "VitreRegistry",
    "VitreElementMixin",
    "VitreElement",
    "VitreWidget",

    # Windows & Surfaces
    "VitreSurface",
    "VitreLauncherSurface",
    "VitreWindow",
    "VitreHeaderBar",
    "VitreWindowControls",
    "VitreTabBar",
    "VitreTabWidget",
    "VitreTabItem",
    "VitrePanel",
    "DockContainer",
    "DockScrollArea",
    "is_widget_valid",
    "VitreCard",
    "VitreLayout",
    "VitreRow",
    "VitreColumn",
    "VitreGrid",
    "VitreStack",
    "VitreGridLayout",
    "VitreStackedLayout",
    "VitreDesktopSurface",
    "VitreDesktopShortcut",
    "VitreRubberBand",

    # Interactive Controls
    "VitreButton",
    "VitreInput",
    "VitreSearchInput",
    "VitreSpacer",
    "VitreCheckbox",
    "VitreSwitch",
    "VitreToggle",
    "VitreRadioButton",
    "VitreSlider",
    "VitreSegmentedControl",
    "VitreSelectBox",
    "VitreComboBox",
    "VitreDropDown",
    "VitreBadge",
    "VitreText",
    "VitreLabel",
    "VitreList",
    "VitreListItem",
    "enable_drag_scroll",
    "enable_window_drag_scroll",
    "DragScrollFilter",
    "VitreScrollBar",
    "apply_vitre_scrollbar_style",
    "get_scrollbar_stylesheet",
    "VitreMenu",
    "VitreAppGridCard",
    "VitreAppListRow",
    "VitreLetterHeader",

    # Dialogs & Overlays
    "VitreDialog",
    "VitreFileDialog",
    "VitreColorDialog",
    "VitreFontDialog",
    "VitreDialogTitleBar",
    "VitreAlert",
    "VitrePopup",
    "VitreNotification",
    "VitreToolTip",
    "install_vitre_tooltip_filter",
    "DeleteConfirmDialog",
    "VitreDeleteConfirmDialog",
    "ProtectedFolderDialog",
    "VitreProtectedFolderDialog",
    "AdminAuthDialog",
    "AppActionConfirmDialog",
    "OpenWithDialog",

    # Responsive Architecture
    "Breakpoint",
    "VitreBreakpoint",
    "VitreResponsiveMixin",
    "VitreAdaptiveContainer",

    # Utilities
    "WidgetAnimator",
    "FrostedGlassMixin",
    "SvgIconHelper",
    "HAS_SVG",

    # Styles
    "STYLESHEET_PATH",
    "get_vitre_stylesheet",
    "render_vitre_stylesheet",
]
