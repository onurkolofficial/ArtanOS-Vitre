# Artan OS System Requirements

This document lists the minimum and recommended hardware requirements for running **Artan OS 1.0.x** with the **Vitre Desktop Environment (Vitre DE)** and the **Arvit Wayland compositor**.

Artan OS is built on **Debian GNU/Linux 13 (Trixie)** and currently ships as a **64-bit x86 (`amd64` / `x86_64`)** live image.

---

## 1. At a Glance

| Component | Minimum | Recommended |
| :--- | :--- | :--- |
| **Architecture** | 64-bit x86 (`amd64` / `x86_64`) | 64-bit x86 (`amd64` / `x86_64`) |
| **CPU** | Any x86-64 processor; 2 logical cores strongly advised | Dual-core 2.0 GHz or faster (quad-core for heavy multitasking) |
| **RAM** | **2 GB** (live session / light use) | **4 GB** (8 GB for development or many apps) |
| **Installed storage** | **8 GB** free disk space | **20 GB+** SSD (40 GB+ with Btrfs snapshots and many apps) |
| **Live USB** | 4 GB USB 2.0 drive | 8 GB USB 3.0 drive |
| **GPU** | Mesa-supported GPU; GLES2 + EGL + DRM/KMS for hardware acceleration (llvmpipe software fallback available) | Mesa-supported Intel/AMD GPU with hardware GLES2 |
| **Display** | 1280 × 720 | 1920 × 1080 or higher |
| **Firmware** | UEFI (Secure Boot disabled) or Legacy BIOS | UEFI |
| **Input** | Keyboard and mouse/touchpad | Standard PC keyboard and precision touchpad/mouse |
| **Network** | Optional for offline use | Wired or Wi-Fi adapter supported by the Linux kernel |
| **Audio** | Optional | PipeWire-compatible audio device |

> **Important:** Artan OS does not currently provide a 32-bit (`i386`) or ARM64 image. `amd64` is the only supported architecture.

---

## 2. Processor (CPU)

- A 64-bit x86 processor with SSE2 support is required. Every `amd64` CPU meets this requirement.
- A single-core CPU can boot the live image, but the Qt 6 / PySide6 desktop shell, acrylic effects, and multitasking need at least **two logical cores** for acceptable responsiveness.
- For daily use, a dual-core 2.0 GHz processor or better is recommended. Video playback, screen recording, and running several Vitre applications benefit from four cores.

---

## 3. Memory (RAM)

| Usage | Minimum | Recommended |
| :--- | :---: | :---: |
| Live ISO / light desktop use | 2 GB | 4 GB |
| Daily desktop use, browser + office apps | 4 GB | 8 GB |
| Development, virtual machines, video editing | 8 GB | 16 GB |

The live ISO loads the system into RAM, so less than 2 GB may cause the installer or desktop session to become unresponsive or fail to start. If the system has a swap partition or swap file, the installed system can operate below the recommended amount, but performance will drop noticeably.

---

## 4. Storage

### Live USB / DVD

- The current ISO is approximately **1.6 GB**.
- Use a **4 GB or larger** USB drive. An **8 GB USB 3.0** drive is recommended for faster boot and installation.
- Writing the ISO erases the entire USB drive.

### Installed system

- **Minimum:** 8 GB of free disk space.
- **Recommended:** 20 GB or more on an SSD.
- **With Btrfs snapshots:** 40 GB or more is recommended, because the default Btrfs layout (`@`, `@home`, `@snapshots`) keeps snapshots on the same filesystem.
- The installer only lists disks of **4 GB and larger**, but a disk that small is not practical for a full installation. Use at least 8 GB.

The installer supports:

- **Btrfs** (default): `@`, `@home`, and `@snapshots` subvolumes with `zstd` compression.
- **ext4**: a conventional single-root layout.

> **Warning:** The installer prepares the selected disk by creating a new GPT partition table and formatting it. **All data on the selected disk is erased.** Back up your files before installing.

---

## 5. Graphics (GPU)

Artan OS uses the **Arvit** Wayland compositor (wlroots 0.18) with a GLES2 rendering pipeline:

- A GPU with **OpenGL ES 2.0**, **EGL**, and **DRM/KMS** support is required for hardware-accelerated rendering.
- **128 MB of VRAM** is the practical minimum. Shared system memory is acceptable on integrated GPUs.
- Mesa-supported **Intel** and **AMD** GPUs work out of the box.
- **NVIDIA** GPUs require the proprietary driver, which can be installed from **Vitre Drivers** after the first boot.
- If no suitable GPU driver is available, Mesa **llvmpipe** software rendering can still start the desktop. In this mode the acrylic blur is disabled and animations/performance are significantly reduced.
- The **acrylic frosted-glass blur**, live window animations, and hardware cursor require a working GLES2 driver.

---

## 6. Display

- **Minimum resolution:** 1280 × 720.
- **Recommended resolution:** 1920 × 1080 or higher.
- The Vitre shell is designed for modern widescreen displays. Very small resolutions may cause panels, dialogs, or the application launcher to feel cramped.
- Multi-monitor setups are supported through the compositor and `wlr-randr`.
- HiDPI scaling is available from **Vitre Settings → Display**.

---

## 7. Firmware and Boot

- **UEFI:** 64-bit UEFI firmware. The installer creates a FAT32 EFI System Partition (ESP).
- **Legacy BIOS:** Supported through GRUB2 with a BIOS boot partition.
- **Secure Boot:** The current live image ships an unsigned GRUB/EFI loader and is not Secure Boot signed. If the system refuses to boot, disable **Secure Boot** in the firmware settings.
- **TPM:** Not required.
- **Installation media:** USB drive or DVD. Booting from USB is recommended.

---

## 8. Network, Audio, and Peripherals

- **Network:** Not required to boot or install. An internet connection is needed for online updates, the Vitre Store, and downloading additional drivers or applications. Wired Ethernet and most Intel/Realtek Wi-Fi adapters are supported by the included firmware packages.
- **Audio:** PipeWire and WirePlumber are included. Audio hardware is optional; the desktop works without it.
- **Bluetooth:** Supported through BlueZ when the adapter is detected.
- **Printers/scanners:** Not part of the base image; install the required Debian packages and drivers through the package manager.

---

## 9. Virtual Machines

Artan OS can run in a virtual machine, but hardware acceleration must be enabled for a usable desktop:

| Hypervisor | Suggested configuration |
| :--- | :--- |
| **QEMU/KVM** (recommended) | 4 GB RAM, 2–4 vCPUs, virtio-gpu with 3D acceleration, 20 GB virtual disk |
| **VirtualBox** | 4 GB RAM, 2 vCPUs, 128 MB video memory, 3D acceleration enabled, 20 GB virtual disk |
| **VMware Workstation/Player** | 4 GB RAM, 2 vCPUs, 3D acceleration enabled, 20 GB virtual disk |

Without 3D acceleration, the desktop falls back to software rendering: it may still boot, but acrylic blur and animations will be slow or disabled. Nested Wayland sessions can also require additional configuration.

---

## 10. Development and Build Requirements

The requirements above cover **running** Artan OS. Building the ISO, the Arvit compositor, or the Debian packages needs additional tools and development libraries. See:

- [Build & Packaging Guide](BUILD.md)
- [Getting Started for Developers](development/GETTING_STARTED.md)

---

## 11. Quick Hardware Check

On an existing Linux system, you can inspect the relevant hardware with:

```bash
# CPU architecture and core count
lscpu | grep -E "Architecture|Model name|CPU\(s\)"

# RAM
free -h

# Disks and free space
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT

# Graphics adapter and kernel driver
lspci -k | grep -A 3 -E "VGA|3D|Display"

# OpenGL ES / EGL capabilities (if Mesa tools are installed)
eglinfo -B 2>/dev/null | head -n 40
```

If `eglinfo` is not installed, install it with:

```bash
sudo apt install mesa-utils-extra
```

---

## 12. Summary

| Scenario | Practical minimum |
| :--- | :--- |
| Try the live ISO in a VM | 2 GB RAM, 2 vCPUs, 8 GB virtual disk, 3D acceleration |
| Install on real hardware | 64-bit x86 CPU, 4 GB RAM, 20 GB SSD, GLES2 GPU, 1280 × 720 display |
| Use as a daily driver | 4–8 GB RAM, 40 GB+ SSD, quad-core CPU, 1920 × 1080 display |

For application compatibility, see [Debian Compatibility](Compatibility.md). For the compositor architecture, see [Arvit Compositor](COMPOSITOR.md).
