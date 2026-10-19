# Artan Linux & Vitre DE Software Licenses & Third-Party Notices

This document details the licensing agreements, copyright notices, and third-party open-source components that comprise **Artan Linux** and the **Vitre Desktop Environment**.

---

## 1. Primary Project License

The **Vitre Desktop Environment** (`vitre_shell`, `vitre_ui`, and the native Vitre application suite) is distributed as free and open-source software under the terms of the **GNU General Public License Version 3 (GPL-3.0)**.

> You may redistribute, modify, and develop upon this software under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.

A full copy of the GPL-3.0 license is available in the root repository file: [LICENSE](file:///c:/Onur/_ArtanOS_Vitre/LICENSE).

---

## 2. Component Licensing Breakdown

| Component | Subdirectory | License | Author / Upstream |
| :--- | :--- | :--- | :--- |
| **Vitre Shell** | `src/vitre_shell` | GPL-3.0 | Artan Linux Core Team |
| **Vitre UI Toolkit** | `src/vitre_ui` | GPL-3.0 | Artan Linux Core Team |
| **Native Apps** | `src/vitre_*` | GPL-3.0 | Artan Linux Core Team |
| **Arvit Compositor** | `arvit/` | MIT / GPL-3.0 | Artan Linux & wlroots Contributors |
| **Packaging & Tools** | `scripts/`, `build-iso/`| GPL-3.0 | Artan Linux Core Team |
| **Locales & Translations**| `po/`, `src/vitre_locales`| GPL-3.0 | Artan Linux Localization Team |

---

## 3. Third-Party Libraries & Dependencies

Artan Linux is built upon foundational open-source technologies:

### 1. wlroots (0.18)
- **License**: MIT License
- **Copyright**: Copyright (c) 2017-2024 Drew DeVault and wlroots contributors
- **Summary**: Permissive license allowing linking, modification, and redistribution.

### 2. PySide6 & Qt 6 Framework
- **License**: GNU Lesser General Public License v3 (LGPL-3.0) / GPL-3.0
- **Copyright**: Copyright (C) 2024 The Qt Company Ltd. and other contributors
- **Summary**: Dynamic runtime linking compliant with LGPL-3.0 terms.

### 3. Wayland & Wayland Protocols
- **License**: MIT License
- **Copyright**: Copyright (c) 2008-2024 Kristian Høgsberg and Wayland contributors.

### 4. Linux Kernel
- **License**: GNU General Public License Version 2 (GPL-2.0 with Linux-syscall-note).

---

## 4. Typography & Font Licenses

| Font Family | Usage | License | Upstream Source |
| :--- | :--- | :--- | :--- |
| **Inter** | Desktop UI & System Typography | SIL Open Font License 1.1 (OFL) | Rasmus Andersson |
| **Outfit** | Display Titles & Header Typography | SIL Open Font License 1.1 (OFL) | Rodrigo Fuenzalida |
| **JetBrains Mono**| Terminal & Code Editors | Apache License 2.0 | JetBrains s.r.o. |

The OFL and Apache licenses allow free usage, bundling, and distribution alongside commercial or open-source software distributions.

---

## 5. Visual Assets & Wallpapers

- **Wallpapers (`wallpapers/`)**: Distributed under the Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0) or custom Artan Linux artwork license.
- **Vitre Cursor Themes (`config/cursors/`)**: Distributed under the MIT License / GPL-3.0.
- **SVG System Icons (`src/vitre_ui/core/svgicons.py`)**: Distributed under the CC BY 4.0 license or GPL-3.0.

---

## 6. How to Comply

When creating derivatives or distributing pre-built ISO images of Artan Linux:
1. Ensure the GPL-3.0 license text remains intact.
2. Provide access to corresponding source code upon request or via public repositories.
3. Attribute original copyright holders and author information as preserved in file headers.
