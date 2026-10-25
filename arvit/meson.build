project(
  'arvit',
  'c',
  version : '1.0.0.202610',

  license : 'GPL-3.0-only',
  meson_version : '>= 0.60.0',
  default_options : ['c_std=c11', 'warning_level=2'],
)

cc = meson.get_compiler('c')
fs = import('fs')

# wlroots headers require this opt-in for the (always nominally "unstable") API.
# POSIX.1-2008 and GNU extensions enable strcasecmp/strncasecmp in <strings.h>.
add_project_arguments(
  '-DWLR_USE_UNSTABLE',
  '-D_POSIX_C_SOURCE=200809L',
  '-D_DEFAULT_SOURCE',
  '-D_GNU_SOURCE',
  language : 'c',
)

# Debian 13 (Trixie) ships wlroots 0.18.x as a versioned pkg-config entry.
wlroots = dependency('wlroots-0.18', required : false)
if not wlroots.found()
  wlroots = dependency('wlroots')
endif
wayland_server = dependency('wayland-server')
wayland_protocols = dependency('wayland-protocols')
wayland_scanner = find_program('wayland-scanner')
xkbcommon = dependency('xkbcommon')
# Xwayland is optional: some wlroots builds (e.g. Debian's) omit the
# xwayland headers entirely. Detect the constructor; the C code compiles
# the X11 paths in only when it exists.
have_xwayland = cc.has_header_symbol(
  'wlr/xwayland.h',
  'wlr_xwayland_create',
  dependencies : wlroots,
  prefix : '#define WLR_USE_UNSTABLE\n#include <wlr/xwayland.h>',
)
# F2: Xwayland configure-event masks (XCB_CONFIG_WINDOW_*).
xcb = dependency('xcb', required : have_xwayland)
xcb_icccm = dependency('xcb-icccm', required : have_xwayland)
math = cc.find_library('m', required : false)

# F3: GLES2 blur pipeline (frosted glass behind layer surfaces).
# Required at build time; at runtime the compositor detects whether
# the renderer is actually GLES2 and disables blur if not.
gles2 = dependency('glesv2', required : false)
egl = dependency('egl', required : false)
have_gles2 = gles2.found() and egl.found()

# Debian's wlroots dev package omits the generated protocol headers that
# <wlr/types/*.h> includes, so generate the server headers at build time
# with wayland-scanner (standard consumer-side practice, same as Waybar).
proto_headers = []

# 1. wlroots-internal protocols, vendored under protocol/ (MIT, wlroots).
foreach xml : [
  'wlr-layer-shell-unstable-v1.xml',
  'wlr-data-control-unstable-v1.xml',
  'wlr-export-dmabuf-unstable-v1.xml',
  'wlr-screencopy-unstable-v1.xml',
]
  name = fs.stem('protocol/' + xml)
  proto_headers += custom_target(
    name.underscorify() + '_server_h',
    input : files('protocol/' + xml),
    output : name + '-protocol.h',
    command : [wayland_scanner, 'server-header', '@INPUT@', '@OUTPUT@'],
  )
endforeach

# 2. Upstream protocols from the system wayland-protocols package.
wp_dir = wayland_protocols.get_variable(pkgconfig : 'pkgdatadir')
foreach xml : [
  'stable/xdg-shell/xdg-shell.xml',
  'stable/viewporter/viewporter.xml',
  'stable/presentation-time/presentation-time.xml',
  'staging/fractional-scale/fractional-scale-v1.xml',
  'staging/single-pixel-buffer/single-pixel-buffer-v1.xml',
  'staging/ext-idle-notify/ext-idle-notify-v1.xml',
  'staging/ext-session-lock/ext-session-lock-v1.xml',
  'unstable/idle-inhibit/idle-inhibit-unstable-v1.xml',
  'unstable/primary-selection/primary-selection-unstable-v1.xml',
  'unstable/xdg-decoration/xdg-decoration-unstable-v1.xml',
  'unstable/pointer-gestures/pointer-gestures-unstable-v1.xml',
]
  name = fs.stem(xml)
  proto_headers += custom_target(
    name.underscorify() + '_server_h',
    input : wp_dir / xml,
    output : name + '-protocol.h',
    command : [wayland_scanner, 'server-header', '@INPUT@', '@OUTPUT@'],
  )
endforeach

conf = configuration_data()
conf.set_quoted('ARVIT_VERSION', meson.project_version())
conf.set10('ARVIT_HAVE_XWAYLAND', have_xwayland)
config_h = configure_file(
  input : 'config.h.in',
  output : 'config.h',
  configuration : conf,
)

cairo = dependency('cairo')
pangocairo = dependency('pangocairo')

arvit_deps = [wlroots, wayland_server, xkbcommon, math, cairo, pangocairo]
if have_xwayland
  arvit_deps += [xcb, xcb_icccm]
endif
if have_gles2
  arvit_deps += [gles2, egl]
endif

arvit_sources = ['core.c', 'input.c', 'xdg.c', 'layer.c', 'lock.c',
                 'anim.c', 'gpu.c', 'deco.c', 'control.c', 'workspace.c',
                 'move.c', 'state.c', 'thumb.c']
if have_gles2
  arvit_sources += ['blur.c']
endif

executable(
  'arvit',
  arvit_sources,
  proto_headers,
  dependencies : arvit_deps,
  include_directories : include_directories('.'),
  install : true,
)

install_data(
  'arvit.desktop',
  install_dir : get_option('datadir') / 'wayland-sessions',
)

