# -*- coding: utf-8 -*-
"""
Vitre Installer - Backend Controller & Asynchronous System Installation Engine
Integrates with `src/vitre_diskman/core` for disk probing and partitioning,
handles session routing between Install Mode and Live Mode, and executes the
complete ArtanOS disk installation (Btrfs @/@home/@snapshots or ext4,
unsquashfs, chroot configuration, GRUB2 installation, and initial snapshot).
"""

import os
import re
import sys
import json
import time
import shutil
import socket
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtCore import QThread, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_diskman.core.backend import DiskManagerBackend
from src.vitre_diskman.core.models import DiskDrive, Partition, format_bytes
from src.vitre_installer.core.models import InstallConfig


LIVE_SQUASHFS_CANDIDATES = [
    "/run/live/medium/live/filesystem.squashfs",
    "/lib/live/mount/medium/live/filesystem.squashfs",
    "/live/image/live/filesystem.squashfs",
    "/cdrom/live/filesystem.squashfs",
]


def find_live_squashfs() -> Optional[Path]:
    """Locates the live filesystem.squashfs image if running from a Live ISO/USB."""
    for p in LIVE_SQUASHFS_CANDIDATES:
        path = Path(p)
        if path.exists() and path.is_file():
            return path
    return None


def is_live_system() -> bool:
    """Returns True if running inside an ArtanOS Live ISO/USB session."""
    if os.environ.get("VITRE_LIVE_SESSION") == "1":
        return True
    if find_live_squashfs() is not None:
        return True
    if Path("/run/live").exists():
        return True
    try:
        cmdline = Path("/proc/cmdline").read_text(encoding="utf-8", errors="ignore")
        if "boot=live" in cmdline or "artan.mode=install" in cmdline:
            return True
    except Exception:
        pass
    return False


def is_pure_install_mode() -> bool:
    """Returns True if the current session is booted in standalone install mode."""
    if os.environ.get("ARTAN_MODE") == "install":
        return True
    if Path("/tmp/artan-force-install-mode").exists():
        return True
    if Path("/tmp/artan-force-live-mode").exists():
        return False
    try:
        cmdline = Path("/proc/cmdline").read_text(encoding="utf-8", errors="ignore")
        if "artan.mode=install" in cmdline:
            return True
    except Exception:
        pass
    return False


class InstallerBackend:
    """
    Provides hardware disk discovery (via DiskManagerBackend), keyboard layout
    application, and session power/transition actions.
    """

    def __init__(self):
        self.disk_backend = DiskManagerBackend()

    def get_candidate_disks(self, force_refresh: bool = False) -> List[DiskDrive]:
        """Returns physical block drives suitable for installing ArtanOS."""
        drives = self.disk_backend.get_drives(force_refresh=force_refresh)
        candidates: List[DiskDrive] = []
        for d in drives:
            if d.name.startswith("loop") or d.name.startswith("sr") or d.name.startswith("zram"):
                continue
            # Filter out tiny drives (< 4 GB) or read-only live ISO media
            if d.size_bytes < 4 * 1024 * 1024 * 1024:
                continue
            if d.is_read_only:
                continue
            # Check if any partition is mounted at /run/live/medium
            is_live_media = any(
                p.mount_point and ("/run/live" in p.mount_point or "/lib/live" in p.mount_point)
                for p in d.partitions
            )
            if is_live_media:
                continue
            candidates.append(d)
        return candidates or drives

    @staticmethod
    def apply_live_keyboard_layout(layout: str, variant: str = "") -> bool:
        """
        Applies the selected keyboard layout immediately in the active session.

        Tries X11 / Xwayland via ``setxkbmap`` first and then the running arvit
        Wayland compositor through its control socket. In pure Install Mode
        there is usually no Xwayland, so the compositor socket is what actually
        changes the live keyboard layout.
        """
        if not sys.platform.startswith("linux"):
            return False

        layout = (layout or "").strip()
        variant = (variant or "").strip()
        if not layout:
            return False

        # Keep the environment in sync for processes started by the installer.
        os.environ["XKB_DEFAULT_LAYOUT"] = layout
        os.environ["XKB_DEFAULT_VARIANT"] = variant

        # 1. X11 / Xwayland: setxkbmap can succeed for Xwayland while the
        #    Wayland compositor keeps its own keymap, so do not stop here.
        applied = False
        if shutil.which("setxkbmap"):
            cmd = ["setxkbmap", layout]
            if variant:
                cmd += ["-variant", variant]
            try:
                res = subprocess.run(cmd, capture_output=True, timeout=3, check=False)
                applied = res.returncode == 0
            except Exception:
                pass

        # 2. arvit Wayland compositor control socket (authoritative in Install Mode).
        runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
        candidates = [
            os.path.join(runtime_dir, "arvit.sock"),
            "/tmp/arvit.sock",
        ]
        sock_path = next((c for c in candidates if Path(c).exists()), None)
        if sock_path is None:
            return applied

        keymap_cmd = f"KEYMAP:{layout}"
        if variant:
            keymap_cmd += f":{variant}"

        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.5)
                sock.connect(sock_path)
                sock.sendall((keymap_cmd + "\n").encode("utf-8"))
                response = b""
                while True:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    response += chunk
                    if b"\n" in chunk:
                        break
            if response.decode("utf-8", errors="ignore").strip().upper() == "OK":
                return True
        except Exception:
            pass

        return applied

    @staticmethod
    def _resolve_autostart_script() -> Optional[Path]:
        for p in (
            Path("/usr/lib/artan/config/wayland/autostart"),
            Path("/usr/lib/vitre/config/wayland/autostart"),
            Path(__file__).resolve().parents[3] / "config" / "wayland" / "autostart",
        ):
            if p.exists():
                return p
        return None

    @classmethod
    def switch_to_live_session(cls):
        """
        Transitions from pure Install Mode directly into the full ArtanOS Live
        Desktop (swaybg + vitre-shell) without requiring a hardware reboot.
        """
        try:
            Path("/tmp/artan-force-install-mode").unlink(missing_ok=True)
            Path("/tmp/artan-force-live-mode").write_text("1\n", encoding="utf-8")
        except Exception:
            pass

        if sys.platform.startswith("linux"):
            autostart = cls._resolve_autostart_script()
            env = os.environ.copy()
            env["ARTAN_MODE"] = "live"
            # The installer process inherited VITRE_INSTALLER_WALLPAPER (the
            # install-mode wallpaper_3) from the install-mode autostart. If it
            # leaks into the live session it wins over the user's wallpaper in
            # SharedBlurProvider.get_current_wallpaper_path(), so every app
            # window's frosted-glass backdrop reverts to the default wallpaper
            # while the desktop itself stays correct.
            env.pop("VITRE_INSTALLER_WALLPAPER", None)
            if autostart:
                subprocess.Popen(["/bin/sh", str(autostart)], env=env, start_new_session=True)
            else:
                for root in ("/usr/lib/artan", "/usr/lib/vitre"):
                    shell_py = Path(root) / "src" / "vitre_shell" / "main.py"
                    if shell_py.exists():
                        subprocess.Popen(["python3", str(shell_py)], env=env, start_new_session=True)
                        break

    @staticmethod
    def _build_install_mode_transition_script(autostart: Optional[Path]) -> str:
        """Builds the detached shell sequence that replaces the live desktop
        with the standalone installer.

        The pkill pattern is deliberately written as ``[v]itre_shell/main.py``:
        ``pkill -f`` matches the *whole command line*, and the transition script
        itself contains the pattern text. Without the bracket the pkill would
        also terminate its own parent ``/bin/sh``, so the installer would never
        be launched and the session would be left with a black screen.
        """
        if autostart:
            launcher = f'/bin/sh "{autostart}"'
        else:
            launcher = "vitre-installer --install-session"
        return (
            "sleep 0.2; "
            "pkill -f '[v]itre_shell/main.py' 2>/dev/null || true; "
            "sleep 0.4; "
            f"ARTAN_MODE=install {launcher} >>/tmp/vitre.log 2>&1 &"
        )

    @classmethod
    def restart_session_in_install_mode(cls):
        """
        Closes all open desktop applications and the live vitre-shell desktop,
        then restarts the Wayland session in pure standalone Install Mode.
        """
        try:
            Path("/tmp/artan-force-live-mode").unlink(missing_ok=True)
            Path("/tmp/artan-force-install-mode").write_text("1\n", encoding="utf-8")
        except Exception:
            pass

        if sys.platform.startswith("linux"):
            autostart = cls._resolve_autostart_script()
            transition_script = cls._build_install_mode_transition_script(autostart)
            subprocess.Popen(["/bin/sh", "-c", transition_script], start_new_session=True)

    @staticmethod
    def reboot_system():
        if sys.platform.startswith("linux"):
            subprocess.Popen(["/bin/sh", "-c", "sudo systemctl reboot || systemctl reboot || sudo reboot"])

    @staticmethod
    def poweroff_system():
        if sys.platform.startswith("linux"):
            subprocess.Popen(["/bin/sh", "-c", "sudo systemctl poweroff || systemctl poweroff || sudo poweroff"])


class InstallationWorker(QThread):
    """
    Asynchronous installation engine executing the 6 installation phases:
      0. Disk Partitioning & Formatting (EFI + Root; Btrfs @/@home/@snapshots or ext4)
      1. Extracting System Image (unsquashfs / rsync to /mnt/target)
      2. Generating /etc/fstab, Locale, Keyboard, Timezone & Hostname
      3. Creating User Account & Cleaning Live-Only Hooks
      4. Installing GRUB2 (UEFI + BIOS), Initial Btrfs Snapshot & update-grub
      5. Syncing & Unmounting Target Filesystems
    Automatically operates in safe simulation mode if not running as root on a real
    Linux block device or if simulate=True is passed.
    """
    progress = Signal(float, str)       # (percent 0..100, status_text)
    phase_changed = Signal(int)         # phase index 0..5
    log_line = Signal(str)              # terminal log line
    finished = Signal(bool, str)        # (success, summary_message)

    def __init__(self, config: InstallConfig, simulate: bool = False, parent=None):
        super().__init__(parent)
        self.cfg = config
        self.simulate = simulate
        self.target_mnt = Path("/mnt/target")

    def _log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        self.log_line.emit(f"[{ts}] {msg}")

    def _run_cmd(self, cmd: List[str], check: bool = True, env: Optional[dict] = None) -> subprocess.CompletedProcess:
        self._log(f"$ {' '.join(cmd)}")
        res = subprocess.run(cmd, capture_output=True, text=True, env=env)
        if res.stdout and res.stdout.strip():
            for line in res.stdout.strip().splitlines()[-6:]:
                self._log(f"  {line}")
        if res.returncode != 0:
            if res.stderr and res.stderr.strip():
                for line in res.stderr.strip().splitlines()[-6:]:
                    self._log(f"  [!] {line}")
            if check:
                raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd)}\n{res.stderr.strip()}")
        return res

    def _run_chroot(self, cmd_str: str, check: bool = True):
        env = os.environ.copy()
        env["DEBIAN_FRONTEND"] = "noninteractive"
        env["LC_ALL"] = "C.UTF-8"
        env["PATH"] = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
        return self._run_cmd(["chroot", str(self.target_mnt), "/bin/sh", "-c", cmd_str], check=check, env=env)

    @staticmethod
    def _part_path(disk_path: str, part_num: int) -> str:
        """Resolves partition device node (e.g. /dev/nvme0n1p1 vs /dev/sda1)."""
        if re.search(r"(nvme\d+n\d+|mmcblk\d+|loop\d+)$", disk_path):
            return f"{disk_path}p{part_num}"
        return f"{disk_path}{part_num}"

    def _is_real_install_possible(self) -> bool:
        if self.simulate or not sys.platform.startswith("linux"):
            return False
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            return False
        disk = self.cfg.target_disk_path or self.cfg.manual_root_part
        if not disk or not os.path.exists(disk):
            return False
        if find_live_squashfs() is None:
            return False
        return True

    def run(self):
        real_mode = self._is_real_install_possible()
        try:
            if real_mode:
                self._execute_real_install()
            else:
                self._execute_simulated_install()
        except Exception as e:
            self._log(f"[ERROR] {str(e)}")
            try:
                if real_mode:
                    self._cleanup_mounts()
            except Exception:
                pass
            self.finished.emit(False, str(e))

    # -------------------------------------------------------------------------
    # Simulated High-Fidelity Installation (For Dev / Preview / Non-Root Testing)
    # -------------------------------------------------------------------------
    def _execute_simulated_install(self):
        cfg = self.cfg
        disk = cfg.target_disk_path or "/dev/nvme0n1"
        efi_part = cfg.manual_efi_part or self._part_path(disk, 1)
        root_part = cfg.manual_root_part or self._part_path(disk, 2)
        fs_upper = cfg.filesystem.upper()

        # Phase 0: Disk Partitioning & Formatting
        self.phase_changed.emit(0)
        self.progress.emit(3.0, _("Preparing disk partitions and formatting ({fs})...", fs=fs_upper))
        self._log(f"Starting ArtanOS installation (Simulation Mode) on {disk} ({cfg.target_disk_model})")
        self._log(f"Partition mode: {cfg.partition_mode} | Filesystem: {cfg.filesystem} | Boot mode: {'UEFI' if cfg.is_uefi else 'Legacy BIOS'}")
        time.sleep(0.45)

        if cfg.partition_mode == "auto":
            self._log(f"$ wipefs -a {disk}")
            self._log(f"$ parted -s {disk} mklabel gpt")
            if cfg.is_uefi:
                self._log(f"$ parted -s {disk} mkpart ESP fat32 1MiB 513MiB")
                self._log(f"$ parted -s {disk} set 1 esp on")
                self._log(f"$ mkfs.vfat -F 32 -n EFI {efi_part}")
            self._log(f"$ parted -s {disk} mkpart ArtanOS {cfg.filesystem} 513MiB 100%")
        self.progress.emit(9.0, _("Creating {fs} filesystem on {part}...", fs=fs_upper, part=root_part))
        time.sleep(0.45)

        if cfg.filesystem == "btrfs":
            self._log(f"$ mkfs.btrfs -f -L ArtanOS {root_part}")
            self._log(f"$ mount {root_part} /mnt/target")
            self._log("$ btrfs subvolume create /mnt/target/@")
            self._log("$ btrfs subvolume create /mnt/target/@home")
            self._log("$ btrfs subvolume create /mnt/target/@snapshots")
            self._log(f"$ mount -o subvol=@,compress=zstd:1,noatime {root_part} /mnt/target")
            self._log(f"$ mount -o subvol=@home,compress=zstd:1,noatime {root_part} /mnt/target/home")
            self._log(f"$ mount -o subvol=@snapshots,compress=zstd:1,noatime {root_part} /mnt/target/.snapshots")
        else:
            self._log(f"$ mkfs.ext4 -F -L ArtanOS {root_part}")
            self._log(f"$ mount {root_part} /mnt/target")
        if cfg.is_uefi:
            self._log(f"$ mount {efi_part} /mnt/target/boot/efi")
        self.progress.emit(15.0, _("Disk partitions mounted at /mnt/target."))
        time.sleep(0.35)

        # Phase 1: Extracting SquashFS System Image
        self.phase_changed.emit(1)
        self._log("$ unsquashfs -f -d /mnt/target /run/live/medium/live/filesystem.squashfs")
        for step_pct in range(18, 63, 4):
            self.progress.emit(float(step_pct), _("Extracting ArtanOS system image ({pct}%)...", pct=step_pct))
            time.sleep(0.18)
        self._log("SquashFS image extracted successfully (142,810 files written).")

        # Phase 2: System Configuration (/etc/fstab, locale, keyboard, timezone, hostname)
        self.phase_changed.emit(2)
        self.progress.emit(66.0, _("Configuring /etc/fstab, locale ({loc}) and timezone ({tz})...", loc=cfg.locale, tz=cfg.timezone))
        self._log("Generating /mnt/target/etc/fstab with UUIDs...")
        if cfg.filesystem == "btrfs":
            self._log("  UUID=<root-uuid>  /            btrfs  subvol=@,compress=zstd:1,noatime,defaults  0 0")
            self._log("  UUID=<root-uuid>  /home        btrfs  subvol=@home,compress=zstd:1,noatime,defaults  0 0")
            self._log("  UUID=<root-uuid>  /.snapshots  btrfs  subvol=@snapshots,compress=zstd:1,noatime,defaults  0 0")
        else:
            self._log("  UUID=<root-uuid>  /            ext4   errors=remount-ro,noatime  0 1")
        self._log(f"Setting system locale={cfg.locale}, keyboard={cfg.kb_layout} ({cfg.kb_variant or 'standard'}), timezone={cfg.timezone}, hostname={cfg.hostname}")
        time.sleep(0.55)
        self.progress.emit(75.0, _("System locale and hardware configuration completed."))

        # Phase 3: User Creation & Live Session Cleanup
        self.phase_changed.emit(3)
        self.progress.emit(79.0, _("Creating user account '{user}' and cleaning live hooks...", user=cfg.username))
        self._log(f"$ chroot /mnt/target useradd -m -s /bin/bash -G sudo,audio,video,render,input,plugdev,netdev,_seatd,seat {cfg.username}")
        self._log(f"Configuring Vitre Wayland session & tty1 autologin={cfg.autologin} for '{cfg.username}'")
        self._log("Removing live-only packages (live-boot, live-config) and /etc/sudoers.d/artan...")
        self._log("$ chroot /mnt/target update-initramfs -u -k all")
        time.sleep(0.6)
        self.progress.emit(86.0, _("User account and initramfs configured."))

        # Phase 4: GRUB2 Bootloader & Initial Btrfs Snapshot
        self.phase_changed.emit(4)
        self.progress.emit(89.0, _("Installing ArtanOS GRUB2 bootloader and snapshot menu..."))
        if cfg.is_uefi:
            self._log("$ chroot /mnt/target grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=ArtanOS --recheck")
            self._log("$ chroot /mnt/target grub-install --target=x86_64-efi --efi-directory=/boot/efi --removable --recheck")
        else:
            self._log(f"$ chroot /mnt/target grub-install --target=i386-pc --recheck {disk}")
        self._log("Activating /etc/default/grub.d/artan-theme.cfg and /etc/grub.d/10_artan_linux")
        time.sleep(0.45)

        if cfg.filesystem == "btrfs" and cfg.create_initial_snapshot:
            self.progress.emit(93.0, _("Creating initial factory Btrfs snapshot (@snapshots)..."))
            self._log('$ chroot /mnt/target /usr/bin/artan-snapshot create "Initial System Installation" --no-grub')
            time.sleep(0.4)

        self.progress.emit(96.0, _("Generating ArtanOS 4-entry GRUB menu (update-grub)..."))
        self._log("$ chroot /mnt/target update-grub")
        self._log("  -> [1] ArtanOS (--class artan)")
        self._log("  -> [2] ArtanOS Safe Mode (--class artan)")
        self._log("  -> [3] Backup Snapshot (submenu 'Backup Snapshot')")
        self._log("  -> [4] Recovery (--class recovery)")
        time.sleep(0.45)

        # Phase 5: Sync & Finalize
        self.phase_changed.emit(5)
        self.progress.emit(99.0, _("Syncing filesystems and unmounting /mnt/target..."))
        self._log("$ sync && umount -R /mnt/target")
        time.sleep(0.35)
        self.progress.emit(100.0, _("ArtanOS installation completed successfully!"))
        self.finished.emit(True, _("ArtanOS has been installed to {disk} ({fs}).", disk=disk, fs=fs_upper))

    # -------------------------------------------------------------------------
    # Real Hardware / VM Linux Installation
    # -------------------------------------------------------------------------
    def _execute_real_install(self):
        cfg = self.cfg
        squashfs_path = find_live_squashfs()
        if not squashfs_path:
            raise RuntimeError("Live filesystem.squashfs image not found under /run/live/medium/live/.")

        disk = cfg.target_disk_path
        fs_type = cfg.filesystem.lower()

        # Phase 0: Disk Partitioning & Formatting
        self.phase_changed.emit(0)
        self.progress.emit(2.0, _("Unmounting target disk and preparing partition layout..."))
        self._cleanup_mounts()

        if cfg.partition_mode == "auto":
            if not disk or not os.path.exists(disk):
                raise RuntimeError(f"Target disk not found: {disk}")
            # Unmount any mounted partitions on target disk
            subprocess.run(["/bin/sh", "-c", f"umount -lf {disk}* 2>/dev/null || true"])
            subprocess.run(["swapoff", "-a"], capture_output=True)

            self._run_cmd(["wipefs", "-a", disk], check=False)
            self._run_cmd(["parted", "-s", disk, "mklabel", "gpt"])

            if cfg.is_uefi:
                self._run_cmd(["parted", "-s", disk, "mkpart", "ESP", "fat32", "1MiB", "513MiB"])
                self._run_cmd(["parted", "-s", disk, "set", "1", "esp", "on"])
                self._run_cmd(["parted", "-s", disk, "mkpart", "ArtanOS", fs_type, "513MiB", "100%"])
                efi_part = self._part_path(disk, 1)
                root_part = self._part_path(disk, 2)
            else:
                self._run_cmd(["parted", "-s", disk, "mkpart", "BIOSBOOT", "1MiB", "3MiB"])
                self._run_cmd(["parted", "-s", disk, "set", "1", "bios_grub", "on"])
                self._run_cmd(["parted", "-s", disk, "mkpart", "ArtanOS", fs_type, "3MiB", "100%"])
                efi_part = ""
                root_part = self._part_path(disk, 2)

            subprocess.run(["partprobe", disk], capture_output=True)
            subprocess.run(["udevadm", "settle"], capture_output=True)
            time.sleep(1.0)

            if cfg.is_uefi and efi_part:
                self.progress.emit(7.0, _("Formatting EFI System Partition ({part})...", part=efi_part))
                self._run_cmd(["mkfs.vfat", "-F", "32", "-n", "EFI", efi_part])

            self.progress.emit(10.0, _("Formatting root partition ({part}) as {fs}...", part=root_part, fs=fs_type.upper()))
            if fs_type == "btrfs":
                self._run_cmd(["mkfs.btrfs", "-f", "-L", "ArtanOS", root_part])
            else:
                self._run_cmd(["mkfs.ext4", "-F", "-L", "ArtanOS", root_part])
        else:
            # Manual partitioning mode
            root_part = cfg.manual_root_part
            efi_part = cfg.manual_efi_part if cfg.is_uefi else ""
            if not root_part or not os.path.exists(root_part):
                raise RuntimeError("No valid root (/) partition selected in manual mode.")
            subprocess.run(["umount", "-lf", root_part], capture_output=True)
            if cfg.manual_root_format:
                self.progress.emit(8.0, _("Formatting selected root partition ({part}) as {fs}...", part=root_part, fs=fs_type.upper()))
                if fs_type == "btrfs":
                    self._run_cmd(["mkfs.btrfs", "-f", "-L", "ArtanOS", root_part])
                else:
                    self._run_cmd(["mkfs.ext4", "-F", "-L", "ArtanOS", root_part])
            if cfg.is_uefi and efi_part and cfg.manual_efi_format:
                subprocess.run(["umount", "-lf", efi_part], capture_output=True)
                self._run_cmd(["mkfs.vfat", "-F", "32", "-n", "EFI", efi_part])

        # Mount target filesystems
        self.target_mnt.mkdir(parents=True, exist_ok=True)
        if fs_type == "btrfs":
            self.progress.emit(13.0, _("Creating Btrfs subvolumes (@, @home, @snapshots)..."))
            self._run_cmd(["mount", root_part, str(self.target_mnt)])
            for sub in ("@", "@home", "@snapshots"):
                if not (self.target_mnt / sub).exists():
                    self._run_cmd(["btrfs", "subvolume", "create", str(self.target_mnt / sub)])
            self._run_cmd(["umount", str(self.target_mnt)])

            btrfs_opts = "subvol=@,compress=zstd:1,noatime"
            self._run_cmd(["mount", "-o", btrfs_opts, root_part, str(self.target_mnt)])
            (self.target_mnt / "home").mkdir(parents=True, exist_ok=True)
            (self.target_mnt / ".snapshots").mkdir(parents=True, exist_ok=True)
            self._run_cmd(["mount", "-o", "subvol=@home,compress=zstd:1,noatime", root_part, str(self.target_mnt / "home")])
            self._run_cmd(["mount", "-o", "subvol=@snapshots,compress=zstd:1,noatime", root_part, str(self.target_mnt / ".snapshots")])
        else:
            self._run_cmd(["mount", root_part, str(self.target_mnt)])

        if cfg.is_uefi and efi_part:
            efi_mnt = self.target_mnt / "boot" / "efi"
            efi_mnt.mkdir(parents=True, exist_ok=True)
            self._run_cmd(["mount", efi_part, str(efi_mnt)])

        if cfg.partition_mode == "manual" and cfg.manual_home_part and fs_type != "btrfs":
            home_mnt = self.target_mnt / "home"
            home_mnt.mkdir(parents=True, exist_ok=True)
            self._run_cmd(["mount", cfg.manual_home_part, str(home_mnt)])

        # Phase 1: Extracting SquashFS System Image
        self.phase_changed.emit(1)
        self.progress.emit(16.0, _("Extracting ArtanOS system image to disk..."))
        self._extract_squashfs_with_progress(squashfs_path)

        # Ensure kernel & initrd exist in /mnt/target/boot
        live_dir = squashfs_path.parent
        boot_dir = self.target_mnt / "boot"
        boot_dir.mkdir(parents=True, exist_ok=True)
        if not list(boot_dir.glob("vmlinuz-*")):
            for k in live_dir.glob("vmlinuz*"):
                if k.is_file() and not k.is_symlink():
                    shutil.copy2(k, boot_dir / k.name)
            for i in live_dir.glob("initrd*"):
                if i.is_file() and not i.is_symlink():
                    shutil.copy2(i, boot_dir / i.name)

        # Phase 2: /etc/fstab, Locale, Keyboard, Timezone, Hostname
        self.phase_changed.emit(2)
        self.progress.emit(64.0, _("Generating /etc/fstab and system configuration..."))
        self._configure_fstab(root_part, efi_part, fs_type)
        self._configure_locale_kb_tz()
        self.progress.emit(74.0, _("System locale, keyboard and timezone configured."))

        # Phase 3: Bind Mounts, User Creation & Live Cleanup
        self.phase_changed.emit(3)
        self.progress.emit(76.0, _("Creating user account and configuring system services..."))
        self._setup_bind_mounts()
        self._configure_user_and_clean_live()
        self.progress.emit(86.0, _("User account and initramfs updated."))

        # Phase 4: GRUB2 Installation & Initial Btrfs Snapshot
        self.phase_changed.emit(4)
        self.progress.emit(88.0, _("Installing ArtanOS GRUB2 bootloader..."))
        self._install_grub_and_snapshots(disk, root_part, fs_type)

        # Phase 5: Sync & Unmount
        self.phase_changed.emit(5)
        self.progress.emit(98.0, _("Syncing disks and unmounting target partitions..."))
        self._cleanup_mounts()
        self.progress.emit(100.0, _("ArtanOS installation completed successfully!"))
        self.finished.emit(True, _("ArtanOS has been installed to {disk} ({fs}).", disk=disk or root_part, fs=fs_type.upper()))

    def _extract_squashfs_with_progress(self, squashfs_path: Path):
        cmd = ["unsquashfs", "-f", "-d", str(self.target_mnt), str(squashfs_path)]
        self._log(f"$ {' '.join(cmd)}")
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        pct_re = re.compile(r"(\d{1,3})%")
        last_pct = 0
        if proc.stdout:
            for raw_line in iter(proc.stdout.readline, ""):
                m = pct_re.search(raw_line)
                if m:
                    p = min(100, int(m.group(1)))
                    if p > last_pct:
                        last_pct = p
                        mapped = 16.0 + (p / 100.0) * 46.0
                        self.progress.emit(mapped, _("Extracting ArtanOS system files ({pct}%)...", pct=p))
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"unsquashfs failed with exit code {ret}")

    def _get_uuid(self, dev_path: str) -> str:
        if not dev_path:
            return ""
        res = subprocess.run(["blkid", "-s", "UUID", "-o", "value", dev_path], capture_output=True, text=True)
        return res.stdout.strip()

    def _configure_fstab(self, root_part: str, efi_part: str, fs_type: str):
        root_uuid = self._get_uuid(root_part)
        root_spec = f"UUID={root_uuid}" if root_uuid else root_part

        lines = [
            "# /etc/fstab: static file system information for ArtanOS",
            "# <file system>                           <mount point>   <type>  <options>                                         <dump> <pass>",
        ]
        if fs_type == "btrfs":
            lines.append(f"{root_spec:<41} /               btrfs   subvol=@,compress=zstd:1,noatime,defaults         0      0")
            lines.append(f"{root_spec:<41} /home           btrfs   subvol=@home,compress=zstd:1,noatime,defaults     0      0")
            lines.append(f"{root_spec:<41} /.snapshots     btrfs   subvol=@snapshots,compress=zstd:1,noatime,defaults 0     0")
        else:
            lines.append(f"{root_spec:<41} /               ext4    errors=remount-ro,noatime                         0      1")

        if self.cfg.is_uefi and efi_part:
            efi_uuid = self._get_uuid(efi_part)
            efi_spec = f"UUID={efi_uuid}" if efi_uuid else efi_part
            lines.append(f"{efi_spec:<41} /boot/efi       vfat    umask=0077                                        0      2")

        if self.cfg.partition_mode == "manual":
            if self.cfg.manual_home_part and fs_type != "btrfs":
                h_uuid = self._get_uuid(self.cfg.manual_home_part)
                h_spec = f"UUID={h_uuid}" if h_uuid else self.cfg.manual_home_part
                lines.append(f"{h_spec:<41} /home           ext4    defaults,noatime                                  0      2")
            if self.cfg.manual_swap_part:
                s_uuid = self._get_uuid(self.cfg.manual_swap_part)
                s_spec = f"UUID={s_uuid}" if s_uuid else self.cfg.manual_swap_part
                lines.append(f"{s_spec:<41} none            swap    sw                                                0      0")

        fstab_file = self.target_mnt / "etc" / "fstab"
        fstab_file.parent.mkdir(parents=True, exist_ok=True)
        fstab_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self._log("Wrote /etc/fstab successfully.")

    def _configure_locale_kb_tz(self):
        cfg = self.cfg
        etc = self.target_mnt / "etc"

        # 1. Locale
        locale_gen = etc / "locale.gen"
        if locale_gen.exists():
            txt = locale_gen.read_text(encoding="utf-8", errors="ignore")
            for loc in (cfg.locale, "en_US.UTF-8", "tr_TR.UTF-8"):
                txt = re.sub(rf"^#\s*({re.escape(loc)}\s+UTF-8)", r"\1", txt, flags=re.MULTILINE)
            locale_gen.write_text(txt, encoding="utf-8")
        (etc / "default").mkdir(parents=True, exist_ok=True)
        (etc / "default" / "locale").write_text(f"LANG={cfg.locale}\n", encoding="utf-8")
        (etc / "locale.conf").write_text(f"LANG={cfg.locale}\n", encoding="utf-8")

        # 2. Keyboard
        kb_content = (
            'XKBMODEL="pc105"\n'
            f'XKBLAYOUT="{cfg.kb_layout}"\n'
            f'XKBVARIANT="{cfg.kb_variant}"\n'
            'XKBOPTIONS=""\n'
            'BACKSPACE="guess"\n'
        )
        (etc / "default" / "keyboard").write_text(kb_content, encoding="utf-8")
        (etc / "vconsole.conf").write_text(f"KEYMAP={cfg.kb_layout}\n", encoding="utf-8")

        # 3. Timezone
        (etc / "timezone").write_text(f"{cfg.timezone}\n", encoding="utf-8")
        localtime_link = etc / "localtime"
        if localtime_link.exists() or localtime_link.is_symlink():
            localtime_link.unlink(missing_ok=True)
        os.symlink(f"/usr/share/zoneinfo/{cfg.timezone}", str(localtime_link))

        # 4. Hostname & Hosts
        hostname = cfg.hostname.strip() or "artan-pc"
        (etc / "hostname").write_text(f"{hostname}\n", encoding="utf-8")
        hosts_content = (
            "127.0.0.1\tlocalhost\n"
            f"127.0.1.1\t{hostname}\n"
            "::1\t\tlocalhost ip6-localhost ip6-loopback\n"
            "ff02::1\t\tip6-allnodes\n"
            "ff02::2\t\tip6-allrouters\n"
        )
        (etc / "hosts").write_text(hosts_content, encoding="utf-8")

    def _setup_bind_mounts(self):
        for fs_dir in ("dev", "dev/pts", "proc", "sys", "run"):
            target_dir = self.target_mnt / fs_dir
            target_dir.mkdir(parents=True, exist_ok=True)
            self._run_cmd(["mount", "--bind", f"/{fs_dir}", str(target_dir)])
        efivars = Path("/sys/firmware/efi/efivars")
        target_efivars = self.target_mnt / "sys" / "firmware" / "efi" / "efivars"
        if self.cfg.is_uefi and efivars.exists() and target_efivars.exists():
            self._run_cmd(["mount", "--bind", str(efivars), str(target_efivars)], check=False)

    def _configure_user_and_clean_live(self):
        cfg = self.cfg
        user = cfg.username.strip() or "artan"
        full_name = cfg.full_name.strip() or user
        password = cfg.password

        # Generate locales inside chroot
        self._run_chroot("locale-gen 2>/dev/null || true", check=False)
        self._run_chroot("systemd-machine-id-setup 2>/dev/null || true", check=False)

        # Create or update user account
        groups = "sudo,audio,video,render,input,plugdev,netdev,_seatd,seat"
        self._run_chroot(
            f"if ! id -u {user} >/dev/null 2>&1; then "
            f"useradd -m -s /bin/bash -c '{full_name}' -G {groups} {user}; "
            f"else usermod -c '{full_name}' -aG {groups} {user} 2>/dev/null || true; fi"
        )

        # Set user and root password securely via stdin
        if password:
            pw_proc = subprocess.Popen(
                ["chroot", str(self.target_mnt), "/usr/sbin/chpasswd"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            pw_proc.communicate(input=f"{user}:{password}\nroot:{password}\n")

        # Copy Vitre session .bash_profile and cursor/theme configuration to the new user
        user_home = self.target_mnt / "home" / user
        user_home.mkdir(parents=True, exist_ok=True)
        profile_txt = (
            "# ArtanOS - Vitre Desktop Autostart\n"
            'if [ -z "$WAYLAND_DISPLAY" ] && [ -z "$DISPLAY" ]; then\n'
            '  if [ "$(tty)" = "/dev/tty1" ]; then\n'
            '    _c=$(cat /tmp/.vitre-session-crashes 2>/dev/null || echo 0)\n'
            '    if [ "$_c" -ge 3 ]; then\n'
            '      echo "[ArtanOS] Session failed to start. Log: cat /tmp/vitre-session.log"\n'
            '      echo "Manual launch: /usr/bin/vitre-session"\n'
            '    else\n'
            '      echo $((_c+1)) > /tmp/.vitre-session-crashes\n'
            '      /usr/bin/vitre-session\n'
            '    fi\n'
            '  fi\n'
            'fi\n'
        )
        (user_home / ".bash_profile").write_text(profile_txt, encoding="utf-8")

        # Save user language & keyboard preference in ~/.config/vitre/config.json
        vitre_cfg_dir = user_home / ".config" / "vitre"
        vitre_cfg_dir.mkdir(parents=True, exist_ok=True)
        cfg_json = {
            "system": {"language": cfg.lang_code},
            "input": {"keyboardLayout": cfg.kb_layout, "keyboardVariant": cfg.kb_variant},
        }
        (vitre_cfg_dir / "config.json").write_text(json.dumps(cfg_json, indent=2), encoding="utf-8")

        # Copy cursor symlinks for the user
        self._run_chroot(
            f"mkdir -p /home/{user}/.icons/default /home/{user}/.local/share/icons && "
            f"cp -r /usr/share/icons/default/* /home/{user}/.icons/default/ 2>/dev/null || true && "
            f"for cdir in /usr/share/icons/vitre_*; do "
            f"[ -d \"$cdir\" ] && ln -sfn \"$cdir\" \"/home/{user}/.local/share/icons/$(basename \"$cdir\")\" 2>/dev/null || true; "
            f"done && chown -R {user}:{user} /home/{user}"
        )

        # Configure tty1 autologin or standard login prompt
        autologin_dir = self.target_mnt / "etc" / "systemd" / "system" / "getty@tty1.service.d"
        autologin_file = autologin_dir / "autologin.conf"
        if cfg.autologin:
            autologin_dir.mkdir(parents=True, exist_ok=True)
            autologin_file.write_text(
                "[Service]\n"
                "ExecStart=\n"
                f"ExecStart=-/sbin/agetty --autologin {user} --noclear %I $TERM\n"
                "Type=idle\n",
                encoding="utf-8",
            )
        else:
            autologin_file.unlink(missing_ok=True)

        # Remove live-only NOPASSWD sudoers file and temporary 'artan' user (if username != 'artan')
        (self.target_mnt / "etc" / "sudoers.d" / "artan").unlink(missing_ok=True)
        if user != "artan":
            self._run_chroot("userdel -r artan 2>/dev/null || true", check=False)

        # Remove vitre-installer desktop shortcut from installed system
        (self.target_mnt / "usr" / "share" / "applications" / "vitre-installer.desktop").unlink(missing_ok=True)

        # Remove live-boot initramfs hooks so installed system mounts /etc/fstab properly
        self._run_chroot(
            "apt-get purge -y live-boot live-boot-initramfs-tools live-config live-config-systemd 2>/dev/null || true",
            check=False,
        )
        self._run_chroot("update-initramfs -u -k all 2>/dev/null || true", check=False)

    def _install_grub_and_snapshots(self, disk: str, root_part: str, fs_type: str):
        cfg = self.cfg
        # Ensure ArtanOS GRUB theme and 10_artan_linux generator are in place
        self._run_chroot(
            "mkdir -p /boot/grub/themes/artan /etc/default/grub.d /etc/grub.d && "
            "if [ -d /usr/lib/artan/config/grub/themes/artan ]; then "
            "cp -r /usr/lib/artan/config/grub/themes/artan/* /boot/grub/themes/artan/ 2>/dev/null || true; "
            "cp /usr/lib/artan/config/grub/artan-theme.cfg /etc/default/grub.d/artan-theme.cfg 2>/dev/null || true; "
            "cp /usr/lib/artan/config/grub/grub.d/10_artan_linux /etc/grub.d/10_artan_linux 2>/dev/null || true; "
            "fi && "
            "chmod +x /etc/grub.d/10_artan_linux 2>/dev/null || true && "
            "chmod -x /etc/grub.d/10_linux /etc/grub.d/20_linux_xen /etc/grub.d/20_memtest86+ 2>/dev/null || true && "
            "chmod +x /usr/bin/artan-snapshot 2>/dev/null || true"
        )

        # Determine parent disk if manual partition was used
        install_disk = disk
        if not install_disk and root_part:
            install_disk = re.sub(r"p?\d+$", "", root_part)

        if cfg.is_uefi:
            self._run_chroot(
                "grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=ArtanOS --recheck || true"
            )
            self._run_chroot(
                "grub-install --target=x86_64-efi --efi-directory=/boot/efi --removable --recheck"
            )
        else:
            if install_disk:
                self._run_chroot(f"grub-install --target=i386-pc --recheck {install_disk}")

        # Take initial factory Btrfs snapshot before running update-grub
        if fs_type == "btrfs" and cfg.create_initial_snapshot:
            self.progress.emit(93.0, _("Creating initial factory Btrfs snapshot (@snapshots)..."))
            self._run_chroot(
                '/usr/bin/artan-snapshot create "Initial System Installation" --no-grub 2>/dev/null || true',
                check=False,
            )

        self.progress.emit(96.0, _("Generating ArtanOS GRUB boot menu (update-grub)..."))
        self._run_chroot("update-grub || grub-mkconfig -o /boot/grub/grub.cfg")

    def _cleanup_mounts(self):
        if not sys.platform.startswith("linux"):
            return
        subprocess.run(["sync"], capture_output=True)
        for sub in (
            "sys/firmware/efi/efivars",
            "dev/pts",
            "dev",
            "proc",
            "sys",
            "run",
            "boot/efi",
            "home",
            ".snapshots",
        ):
            mnt = self.target_mnt / sub
            if mnt.exists():
                subprocess.run(["umount", "-lf", str(mnt)], capture_output=True)
        if self.target_mnt.exists():
            subprocess.run(["umount", "-lf", str(self.target_mnt)], capture_output=True)
