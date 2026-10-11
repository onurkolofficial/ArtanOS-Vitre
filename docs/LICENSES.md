# Artan Linux / Vitre Desktop — License & Compliance Documentation

This document provides legal disclosures, license declarations, third-party attributions, and written offers for source code distribution for Artan Linux and the Vitre Desktop Environment.

---

## 1. Primary License

The core components of the Vitre Desktop Environment and its native application ecosystem (including `vitre-desktop`, `vitre-settings`, `vitre-terminal`, `vitre-files`, `vitre-store`, `vitre-sysman`, `vitre-locales`, `vitre-archive`, `vitre-quickstart`, `vitre-debinstaller`, `vitre-calculator`, `vitre-camera`, `vitre-clock`, `vitre-mail`, `vitre-notepad`, `vitre-photos`, `vitre-videos`, `vitre-drivers`, `vitre-screcorder`, `vitre-diskman`) and Artan Linux configuration assets are licensed under the **GNU General Public License version 3 or later (GPL-3.0-or-later)**.

The Arvit Wayland display server/compositor (`arvit`) is licensed under the **GNU General Public License version 3 only (GPL-3.0-only)**.

The full license text is available in the root [LICENSE](file:///c:/Onur/_ArtanOS_Vitre/LICENSE) file and on Debian systems at `/usr/share/common-licenses/GPL-3`.

---

## 2. Third-Party Libraries and Components

| Component | License | Upstream Project & Copyright |
| :--- | :--- | :--- |
| **PySide6 (Qt6 for Python)** | LGPL-3.0 / Commercial | The Qt Company Ltd. Dynamic library linking; user retains the right to swap or update the PySide6 runtime. |
| **wlroots** | MIT (Expat) | wlroots contributors (Drew DeVault, Simon Ser, et al.). |
| **Wayland Protocols** | MIT (Expat) | FreeDesktop.org / Drew DeVault / Simon Ser. |
| **Feather Icons / Lucide Icons** | MIT / ISC | Cole Bemis, Lucide Contributors. Vector paths integrated in `SvgIconHelper`. |
| **Inter Font (`fonts-inter`)** | SIL Open Font License 1.1 | Rasmus Andersson. Packaged via official Debian repositories. |
| **psutil** | BSD-3-Clause | Jay Loden, Dave Daeschler, Giampaolo Rodola. |
| **libpam** | GNU LGPL-2.1 / BSD | Linux-PAM Project. |
| **libarchive / bsdtar** | BSD-2-Clause / Public Domain | Tim Kientzle and the libarchive project contributors. |
| **py7zr** | LGPL-2.1-or-later | Hiroshi Miura and py7zr contributors. |
| **rarfile** | ISC | Marko Kreen. |
| **pycdlib** | LGPL-2.1-or-later | Chris Lalancette and pycdlib contributors. |
| **pyzipper** | MIT | Daniel Hillier and pyzipper contributors. |

---

## 3. Desktop Wallpapers & Artworks

All curated wallpapers included in `/wallpapers` are licensed for free commercial and personal distribution, modification, and redistribution:

1. **`wallpaper_1.jpg`** — Photo by **Akif Waseem** ([Unsplash](https://unsplash.com/photos/abstract-flowing-purple-shapes-on-a-black-background-DYNzLaSfDlw)). Unsplash License (free commercial & non-commercial use).
2. **`wallpaper_2.jpg`** — Photo by **evgenit** ([Pixabay](https://pixabay.com/photos/night-sky-tree-field-stars-starry-6245049/)). Pixabay Content License.
3. **`wallpaper_3.jpg`** — Photo by **dimhou** ([Pixabay](https://pixabay.com/photos/sea-ocean-fog-water-horizon-air-3652697/)). Pixabay Content License.
4. **`wallpaper_4.jpg`** — Photo by **leolo212** ([Pixabay](https://pixabay.com/photos/cabaneros-national-park-pasture-6724690/)). Pixabay Content License.
5. **`wallpaper_5.jpg`** — Photo by **Steve A Johnson** ([Unsplash](https://unsplash.com/photos/logo-O-sK1zK4u84)). Unsplash License.
6. **`wallpaper_6.jpg`** — Photo by **Steve A Johnson** ([Unsplash](https://unsplash.com/photos/a-close-up-of-a-green-and-black-background-EGl08M8IhxA)). Unsplash License.
7. **`wallpaper_7.png`** — Original artwork created in Adobe Illustrator by **Onur Kol**. Dedicated under CC0-1.0 / GPL-3.0-or-later.
8. **`wallpaper_8.png`** — Original artwork created in Adobe Illustrator by **Onur Kol**. Dedicated under CC0-1.0 / GPL-3.0-or-later.

Full details and permanent links are documented in [wallpapers/CREDITS.md](file:///c:/Onur/_ArtanOS_Vitre/wallpapers/CREDITS.md).

---

## 4. Live ISO Distribution & GPL Source Code Written Offer

Artan Linux Live ISO images contain pre-compiled binary packages derived from the Debian GNU/Linux distribution, the Linux kernel, GNU system utilities, GRUB2, systemd, and the Vitre Desktop Environment.

In accordance with Section 3 of the GNU General Public License version 2 (GPL-2.0) and Section 6 of the GNU General Public License version 3 (GPL-3.0):

> **Written Offer for Source Code:**
> Any recipient of the Artan Linux operating system or ISO image may obtain a complete machine-readable copy of the source code for all included open source software components:
> 1. **Vitre Desktop & Artan Components:** Available directly at https://github.com/onurkolofficial/ArtanOS-Vitre
> 2. **Debian Base System & Linux Kernel:** Available from the official Debian GNU/Linux source mirrors via `apt-get source <package-name>` or through the Debian source archive at https://sources.debian.org

---

## 5. Non-Free Hardware Firmware Disclosure

To ensure out-of-the-box compatibility with modern computer hardware (Wi-Fi, Bluetooth, network interfaces, and GPU acceleration), the bootable Artan Linux ISO includes redistributable hardware firmware blobs (`firmware-linux`, `firmware-iwlwifi`, `firmware-realtek`) from the official Debian `non-free-firmware` archive.

These components are proprietary binaries provided by respective hardware vendors (Intel, Realtek, AMD, etc.) and are distributed under their respective vendor redistribution licenses without modification.
