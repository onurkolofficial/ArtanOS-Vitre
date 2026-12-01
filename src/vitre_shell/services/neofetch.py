"""
ArtanOS Neofetch / Artanfetch Service & CLI Engine
Generates authentic, high-fidelity system summary in both CLI ANSI text and GUI format.
"""

import sys
import os
import time
import shutil
import platform
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional


class NeofetchService:
    """Collects and formats system information in classic Neofetch style."""

    LOGO_LINES = [
        "                             ",
        "                             ",
        "██▀██ ██▀██ ██▄▄▄ ██▀██ ██▀██",
        "▄▄▄██ ▓█    ██    ▄▄▄██ █▓ ██",
        "██ ██ ▒▓ ▄  ▓█ █▓ ██ ██ ▓▒ ▓█",
        "▓█ █▓ ░▒▀▄▀ ▒▓ ▓▒ ▓█ █▓ ▒░ ▒▓",
        "▒▓ ▓▒  ░    ░▒ ▒░ ▒▓ ▓▒ ░  ░▒",
        "░▒ ▒░        ░▄▀▄ ░▒ ▒░     ░",
        "  ▄           ▄▀    ▄        ",
    ]

    # Gradient colors for the logo (RGB: sky blue to indigo)
    LOGO_COLORS = [
        (0, 0, 0),
        (0, 0, 0),
        (56, 189, 248),   # #38bdf8 sky blue
        (56, 189, 248),   # #38bdf8
        (14, 165, 233),   # #0ea5e9 cyan blue
        (2, 132, 199),    # #0284c7 ocean blue
        (37, 99, 235),    # #2563eb royal blue
        (79, 70, 229),    # #4f46e5 indigo
        (99, 102, 241),   # #6366f1 violet
    ]

    def __init__(self):
        pass

    def get_info(self) -> Dict[str, Any]:
        """Collects dynamic system details."""
        dev_developer = "Onur KOL"
        dev_country = "Turkey (Türkiye)"

        user = os.environ.get("USER") or os.environ.get("USERNAME") or "artan"
        hostname = platform.node() or "artan-pc"
        arch = platform.machine() or "x86_64"

        # OS
        os_name = f"{platform.system()} {platform.release()}".strip() or "Unknown OS"
        os_release_paths = ["/etc/os-release", "/usr/lib/os-release"]
        for p in os_release_paths:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8", errors="ignore") as f:
                        for line in f:
                            if line.startswith("PRETTY_NAME="):
                                os_name = line.split("=", 1)[1].strip().strip('"').replace("ArtanOS", "ArtanOS")
                                break
                except Exception:
                    pass

        # Host
        host_name = ""
        for p in ["/sys/devices/virtual/dmi/id/product_name", "/sys/class/dmi/id/product_name"]:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8", errors="ignore") as f:
                        host_name = f.read().strip()
                        if host_name:
                            break
                except Exception:
                    pass
        if not host_name:
            host_name = platform.node() or "Unknown"

        # Kernel
        kernel = platform.release() or "Unknown"

        # Uptime
        uptime_str = "Unknown"
        if os.path.exists("/proc/uptime"):
            try:
                with open("/proc/uptime", "r") as f:
                    up_sec = int(float(f.read().split()[0]))
                    days, rem = divmod(up_sec, 86400)
                    hours, rem = divmod(rem, 3600)
                    mins, _ = divmod(rem, 60)
                    parts = []
                    if days > 0:
                        parts.append(f"{days} day{'s' if days > 1 else ''}")
                    if hours > 0:
                        parts.append(f"{hours} hour{'s' if hours > 1 else ''}")
                    parts.append(f"{mins} min{'s' if mins > 1 else ''}")
                    uptime_str = ", ".join(parts)
            except Exception:
                pass

        # Packages
        packages_str = "Unknown"
        if os.path.exists("/var/lib/dpkg/status"):
            try:
                with open("/var/lib/dpkg/status", "r", encoding="utf-8", errors="ignore") as f:
                    count = sum(1 for line in f if line.startswith("Package: "))
                    if count > 0:
                        packages_str = f"{count} (dpkg)"
            except Exception:
                pass

        # Shell
        shell_path = os.environ.get("SHELL", "/bin/bash")
        shell_name = Path(shell_path).name or "bash"
        shell_str = shell_name
        try:
            if shell_name == "bash":
                v = subprocess.check_output(["bash", "--version"], text=True, timeout=1.0).splitlines()[0]
                v_words = v.split()
                if len(v_words) >= 4:
                    shell_str = f"bash {v_words[3].split('(')[0]}"
        except Exception:
            pass

        # Resolution
        resolution = "—"
        try:
            from PySide6.QtGui import QGuiApplication
            app = QGuiApplication.instance()
            if app:
                scr = app.primaryScreen()
                if scr:
                    geo = scr.geometry()
                    resolution = f"{geo.width()}x{geo.height()}"
        except Exception:
            pass

        # DE & WM & Theme
        de_str = "Vitre Shell (Qt6 / PySide6)"
        wm_str = "Arvit (Artan Wayland Compositor)" if os.name != "nt" else "Arvit Compositor (Windows)"
        try:
            from src.vitre_shell.core.config import config as _cfg
            _theme_mode = str(_cfg.get("theme.mode", "dark")).title()
        except Exception:
            _theme_mode = "Dark"
        theme_str = f"Vitre Acrylic Glass [{_theme_mode}]"
        icons_str = "—"
        terminal_str = "Vitre Terminal"

        # CPU
        cpu_model = platform.processor() or "Unknown"
        if os.path.exists("/proc/cpuinfo"):
            try:
                models = []
                cores = 0
                with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if "model name" in line:
                            models.append(line.split(":", 1)[1].strip())
                        elif "processor" in line:
                            cores += 1
                if models:
                    cpu_model = f"{models[0]} ({cores or os.cpu_count() or 4})"
            except Exception:
                pass
        elif platform.processor():
            cpu_model = f"{platform.processor()} ({os.cpu_count() or 4} Cores)"

        # GPU
        gpu_str = "Unknown"
        if shutil.which("lspci"):
            try:
                out = subprocess.check_output(["lspci"], text=True, timeout=1.0)
                gpus = []
                for line in out.splitlines():
                    if any(w in line.lower() for w in ["vga compatible controller", "3d controller", "display controller"]):
                        parts = line.split(":", 2)
                        if len(parts) >= 3:
                            gpus.append(parts[2].strip())
                if gpus:
                    gpu_str = " + ".join(gpus)
            except Exception:
                pass

        # Memory
        mem_used_mb = 0
        mem_total_mb = 0
        mem_percent = 0
        if os.path.exists("/proc/meminfo"):
            try:
                meminfo = {}
                with open("/proc/meminfo", "r") as f:
                    for line in f:
                        p = line.split(":")
                        if len(p) == 2:
                            meminfo[p[0].strip()] = int(p[1].strip().split()[0])
                total = meminfo.get("MemTotal", 0) // 1024
                avail = meminfo.get("MemAvailable", total) // 1024
                if total > 0:
                    used = max(0, total - avail)
                    mem_total_mb = total
                    mem_used_mb = used
                    mem_percent = int((used / total) * 100)
            except Exception:
                pass

        # Disk
        disk_total_gb = 0
        disk_free_gb = 0
        try:
            root_usage = shutil.disk_usage(os.path.abspath(os.sep))
            disk_total_gb = root_usage.total // (1024 ** 3)
            disk_free_gb = root_usage.free // (1024 ** 3)
        except Exception:
            pass

        return {
            "developer": dev_developer,
            "dev_developer": dev_developer,
            "country": dev_country,
            "dev_country": dev_country,
            "user": user,
            "hostname": hostname,
            "os": os_name,
            "host": host_name,
            "kernel": kernel,
            "uptime": uptime_str,
            "packages": packages_str,
            "shell": shell_str,
            "resolution": resolution,
            "de": de_str,
            "wm": wm_str,
            "theme": theme_str,
            "icons": icons_str,
            "terminal": terminal_str,
            "cpu": cpu_model,
            "gpu": gpu_str,
            "mem_used_mb": mem_used_mb,
            "mem_total_mb": mem_total_mb,
            "mem_percent": mem_percent,
            "disk_total_gb": disk_total_gb,
            "disk_free_gb": disk_free_gb,
            "arch": arch,
        }

    def render_cli(self, colorize: bool = True) -> str:
        """Renders full ASCII logo and colored Neofetch columns for CLI output."""
        info = self.get_info()

        # Color codes
        c_bold = "\033[1m" if colorize else ""
        c_reset = "\033[0m" if colorize else ""
        c_cyan = "\033[38;2;56;189;248m" if colorize else ""
        c_blue = "\033[38;2;37;99;235m" if colorize else ""
        c_key = "\033[1;38;2;56;189;248m" if colorize else ""
        c_gray = "\033[90m" if colorize else ""

        user_host = f"{info['user']}@{info['hostname']}"
        divider = "-" * len(user_host)

        user_host_styled = f"{c_bold}{c_cyan}{info['user']}{c_reset}@{c_bold}{c_blue}{info['hostname']}{c_reset}"
        divider_styled = f"{c_gray}{divider}{c_reset}"

        # Info lines
        mem_str = f"{info['mem_used_mb']}MiB / {info['mem_total_mb']}MiB ({info['mem_percent']}%)"
        disk_used_gb = info['disk_total_gb'] - info['disk_free_gb']
        disk_str = f"{disk_used_gb}GiB / {info['disk_total_gb']}GiB ({int((disk_used_gb/max(1, info['disk_total_gb']))*100)}%)"

        info_lines = [
            user_host_styled,
            divider_styled,
            f"{c_key}OS{c_reset}: {info['os']}",
            f"{c_key}Developer{c_reset}: {info.get('dev_developer', info.get('developer', 'Onur Kol'))}",
            f"{c_key}Dev. Country{c_reset}: {info.get('dev_country', info.get('country', 'Türkiye (TR)'))}",
            f"{c_key}Host{c_reset}: {info['host']}",
            f"{c_key}Kernel{c_reset}: {info['kernel']}",
            f"{c_key}Uptime{c_reset}: {info['uptime']}",
            f"{c_key}Packages{c_reset}: {info['packages']}",
            f"{c_key}Shell{c_reset}: {info['shell']}",
            f"{c_key}Resolution{c_reset}: {info['resolution']}",
            f"{c_key}DE{c_reset}: {info['de']}",
            f"{c_key}WM{c_reset}: {info['wm']}",
            f"{c_key}Theme{c_reset}: {info['theme']}",
            f"{c_key}Icons{c_reset}: {info['icons']}",
            f"{c_key}Terminal{c_reset}: {info['terminal']}",
            f"{c_key}CPU{c_reset}: {info['cpu']}",
            f"{c_key}GPU{c_reset}: {info['gpu']}",
            f"{c_key}Memory{c_reset}: {mem_str}",
            f"{c_key}Disk{c_reset}: {disk_str}",
        ]

        # 16 Color blocks
        if colorize:
            palette1 = "".join(f"\033[{c}m   " for c in range(40, 48)) + c_reset
            palette2 = "".join(f"\033[{c}m   " for c in range(100, 108)) + c_reset
            info_lines.append("")
            info_lines.append(palette1)
            info_lines.append(palette2)
        else:
            info_lines.append("")
            info_lines.append("[Color Palette: 16 ANSI]")

        # Merge logo and info lines
        max_rows = max(len(self.LOGO_LINES), len(info_lines))
        logo_width = max((len(l) for l in self.LOGO_LINES), default=0)
        empty_logo = " " * logo_width

        output_rows = []
        for r in range(max_rows):
            # Left side: Logo
            if r < len(self.LOGO_LINES):
                line_str = self.LOGO_LINES[r].ljust(logo_width)
                if colorize and r < len(self.LOGO_COLORS):
                    cr, cg, cb = self.LOGO_COLORS[r]
                    left = f"\033[38;2;{cr};{cg};{cb}m{line_str}{c_reset}"
                else:
                    left = line_str
            else:
                left = empty_logo

            # Right side: Info
            right = info_lines[r] if r < len(info_lines) else ""
            output_rows.append(f"{left}   {right}")

        return "\n".join(output_rows)

    def render_plain_text(self) -> str:
        """Renders plain text (no ANSI escape codes) suitable for clipboard."""
        return self.render_cli(colorize=False)


neofetch_service = NeofetchService()


def main():
    """CLI Entry point for artanfetch / neofetch."""
    import argparse
    import json

    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    parser = argparse.ArgumentParser(
        prog="artanfetch",
        description="ArtanOS Neofetch System Information Tool"
    )
    parser.add_argument("--json", action="store_true", help="Output system information as JSON")
    parser.add_argument("--raw", action="store_true", help="Output plain text without ANSI color codes")
    parser.add_argument("--ascii-only", action="store_true", help="Output only the ASCII art logo")
    parser.add_argument("--version", action="version", version="artanfetch 1.0.0.202612 (ArtanOS 1.0.0.202612)")

    args = parser.parse_args()

    if args.json:
        print(json.dumps(neofetch_service.get_info(), indent=2, ensure_ascii=False))
        return

    if args.ascii_only:
        for line in neofetch_service.LOGO_LINES:
            print(line)
        return

    # Auto-detect if stdout is a tty
    use_colors = not args.raw
    if not sys.stdout.isatty() and not os.environ.get("FORCE_COLOR"):
        use_colors = False

    print(neofetch_service.render_cli(colorize=use_colors))


if __name__ == "__main__":
    main()
