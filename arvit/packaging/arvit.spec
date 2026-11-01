Name:           arvit
Version:        1.0.0.202611
Release:        1%{?dist}
Summary:        Minimal, high-performance wlroots-based Wayland compositor

License:        GPL-3.0-only
URL:            https://github.com/onurkolofficial/ArtanOS-Vitre
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz

BuildRequires:  gcc
BuildRequires:  meson >= 0.60.0
BuildRequires:  ninja-build
BuildRequires:  pkgconfig
BuildRequires:  pkgconfig(wlroots-0.18)
BuildRequires:  pkgconfig(wayland-server)
BuildRequires:  pkgconfig(wayland-protocols)
BuildRequires:  pkgconfig(xkbcommon)
BuildRequires:  pkgconfig(pixman-1)
BuildRequires:  pkgconfig(libseat)
BuildRequires:  pkgconfig(glesv2)
BuildRequires:  pkgconfig(egl)
BuildRequires:  wayland-scanner

Recommends:     xwayland
Recommends:     swaybg

%description
Arvit is a lightweight, minimal wlroots-based Wayland compositor and display
server designed for the Vitre desktop environment and standalone Wayland
desktop sessions.

%prep
%autosetup

%build
cd arvit
%meson
%meson_build

%install
cd arvit
%meson_install

%files
%license LICENSE
%doc arvit/README.md
%{_bindir}/arvit
%{_datadir}/wayland-sessions/arvit.desktop

%changelog
* Wed Sep 16 2026 Artan Linux Core Team <dev@artanlinux.org> - 0.4.0-1
- Initial release of Arvit Wayland Compositor.
