"""
Vitre Desktop Environment - System Info Service
Monitors CPU, GPU, RAM, Disk, Hostname, Kernel, and generates diagnostic reports.
"""

import time
import os
import shutil
import platform
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional



class SystemInfoService:
    # Faz 0: pahalı statik bilgiler (dpkg taraması, lspci, cpuinfo, os-release)
    # her poll'da tekrar okunmaz; TTL ile önbelleğe alınır. Dinamik bilgiler
    # (mem/disk/uptime) her çağrıda ucuz şekilde okunur. Görünüm değişmez.
    _STATIC_TTL_S = 300.0

    def __init__(self):
        self._boot_time = time.time()
        self._static_cache: Optional[Dict[str, Any]] = None
        self._static_ts: float = 0.0

    def _get_static(self) -> Dict[str, Any]:
        """Statik donanım/dağıtım bilgileri (önbellekli, TTL'li)."""
        now = time.time()
        if self._static_cache is not None and (now - self._static_ts) < self._STATIC_TTL_S:
            return self._static_cache

        cpu_model = "Intel Core i7-13700H @ 5.00 GHz (14 Çekirdek)"
        gpu_name = "Intel Iris Xe Graphics + NVIDIA RTX 4060 Laptop (8GB)"
        os_pretty = "Artan Linux 1.0.0.202609 (Vitre DE)"
        base_distro = "Debian GNU/Linux 13 (Trixie)"
        developer = "Onur KOL"
        country = "Türkiye"
        packages_str = "1420 (dpkg)"

        # Count dpkg packages if available
        if os.path.exists("/var/lib/dpkg/status"):
            try:
                with open("/var/lib/dpkg/status", "r", encoding="utf-8", errors="ignore") as f:
                    count = sum(1 for line in f if line.startswith("Package: "))
                    if count > 0:
                        packages_str = f"{count} (dpkg)"
            except Exception:
                pass

        # Read /proc/cpuinfo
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
                    cpu_model = f"{models[0]} ({cores or os.cpu_count() or 4} Çekirdek)"
            except Exception:
                pass

        # Read GPU via lspci (sıcak yolda çalışmaz; sadece TTL dolunca)
        if shutil.which("lspci"):
            try:
                lspci_out = subprocess.check_output(["lspci"], text=True, timeout=1.0)
                gpus = []
                for line in lspci_out.splitlines():
                    if any(w in line.lower() for w in ["vga compatible controller", "3d controller", "display controller"]):
                        parts = line.split(":", 2)
                        if len(parts) >= 3:
                            gpus.append(parts[2].strip())
                if gpus:
                    gpu_name = " + ".join(gpus)
            except Exception:
                pass

        # Read /etc/os-release or Artan identification
        os_release_paths = ["/etc/os-release", "/usr/lib/os-release"]
        for p in os_release_paths:
            if os.path.exists(p):
                try:
                    rel_name = ""
                    rel_pretty = ""
                    with open(p, "r", encoding="utf-8", errors="ignore") as f:
                        for line in f:
                            if line.startswith("PRETTY_NAME="):
                                rel_pretty = line.split("=", 1)[1].strip().strip('"')
                            elif line.startswith("NAME="):
                                rel_name = line.split("=", 1)[1].strip().strip('"')

                    # If this is Debian, record it as base distribution
                    if "debian" in rel_name.lower() or "debian" in rel_pretty.lower():
                        if rel_pretty:
                            base_distro = rel_pretty
                    elif "artan" in rel_name.lower() or "artan" in rel_pretty.lower():
                        if rel_pretty:
                            if "ver." in rel_pretty:
                                os_pretty = rel_pretty
                            else:
                                os_pretty = rel_pretty.replace("Artan Linux", "Artan Linux ver.")
                except Exception:
                    pass

        self._static_cache = {
            "cpu_model": cpu_model,
            "gpu_name": gpu_name,
            "os_name": os_pretty,
            "base_distro": base_distro,
            "developer": developer,
            "country": country,
            "packages": packages_str,
        }
        self._static_ts = now
        return self._static_cache

    def get_stats(self) -> Dict[str, Any]:
        static = self._get_static()
        cpu_model = static["cpu_model"]
        gpu_name = static["gpu_name"]
        os_pretty = static["os_name"]
        base_distro = static["base_distro"]
        developer = static["developer"]
        country = static["country"]
        packages_str = static["packages"]
        cpu_usage = 12
        mem_used_mb = 2100
        mem_total_mb = 16384
        mem_percent = 18
        disk_total_gb = 512
        disk_free_gb = 214
        disk_percent = 58

        # Read /proc/meminfo
        if os.path.exists("/proc/meminfo"):
            try:
                meminfo = {}
                with open("/proc/meminfo", "r") as f:
                    for line in f:
                        p = line.split(":")
                        if len(p) == 2:
                            meminfo[p[0].strip()] = int(p[1].strip().split()[0])
                total = meminfo.get("MemTotal", 16000000) // 1024
                avail = meminfo.get("MemAvailable", 8000000) // 1024
                used = total - avail
                mem_total_mb = total
                mem_used_mb = used
                mem_percent = int((used / max(1, total)) * 100)
            except Exception:
                pass

        # Read disk usage
        try:
            root_usage = shutil.disk_usage("/")
            disk_total_gb = root_usage.total // (1024 ** 3)
            disk_free_gb = root_usage.free // (1024 ** 3)
            disk_percent = int(((root_usage.total - root_usage.free) / max(1, root_usage.total)) * 100)
        except Exception:
            pass

        # NOT (Faz 0): lspci + os-release artık _get_static() önbelleğinden
        # gelir; sıcak yolda subprocess/dosya taraması yok.

        # Read uptime
        uptime_seconds = int(time.time() - self._boot_time)
        if os.path.exists("/proc/uptime"):
            try:
                with open("/proc/uptime", "r") as f:
                    uptime_seconds = int(float(f.read().split()[0]))
            except Exception:
                pass

        hours, remainder = divmod(uptime_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        uptime_str = f"{hours}s {minutes}dk" if hours > 0 else f"{minutes}dk {seconds}sn"

        return {
            "hostname": platform.node() or "Artan Linux-Host",
            "kernel": platform.release(),
            "os_name": os_pretty,
            "base_distro": base_distro,
            "developer": developer,
            "country": country,
            "packages": packages_str,
            "de": "Vitre Shell (Native Qt6 / PySide6)",
            "wm": "Labwc (Wayland Compositor)" if os.name != "nt" else "Vitre Compositor (Windows)",
            "cpu_model": cpu_model,
            "cpu_percent": cpu_usage,
            "gpu_name": gpu_name,
            "mem_used_mb": mem_used_mb,
            "mem_total_mb": mem_total_mb,
            "mem_percent": mem_percent,
            "disk_total_gb": disk_total_gb,
            "disk_free_gb": disk_free_gb,
            "disk_percent": disk_percent,
            "uptime": uptime_str,
            "arch": platform.machine() or "x86_64"
        }

    def generate_system_report(self, target_dir: Optional[Path] = None) -> str:
        """Generates a diagnostic report file on Desktop or Home."""
        stats = self.get_stats()
        out_dir = target_dir or (Path.home() / "Desktop" if (Path.home() / "Desktop").exists() else Path.home())
        report_file = out_dir / f"Artan Linux_Sistem_Raporu_{int(time.time())}.txt"

        content = [
            "=================================================================",
            "             Artan GNU/Linux - Sistem Teşhis ve Donanım Raporu",
            "=================================================================",
            f"Oluşturulma Tarihi: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"İşletim Sistemi   : {stats['os_name']}",
            f"Taban Dağıtım     : {stats.get('base_distro', 'Debian GNU/Linux')}",
            f"Geliştirici       : {stats.get('developer', 'Onur KOL')}",
            f"Ülke              : {stats.get('country', 'Türkiye')}",
            f"Paketler (dpkg)   : {stats.get('packages', '1420 (dpkg)')}",
            f"Masaüstü Kabuğu   : {stats.get('de', 'Vitre Shell')}",
            f"Pencere Yöneticisi: {stats.get('wm', 'Labwc')}",
            f"Linux Çekirdeği   : {stats['kernel']} ({stats['arch']})",
            f"Cihaz Adı         : {stats['hostname']}",
            f"Çalışma Süresi    : {stats['uptime']}",
            "-----------------------------------------------------------------",
            "DONANIM ÖZELLİKLERİ:",
            f"İşlemci (CPU)     : {stats['cpu_model']}",
            f"Grafik Kartı (GPU): {stats['gpu_name']}",
            f"Bellek (RAM)      : {stats['mem_used_mb']} MB / {stats['mem_total_mb']} MB (%{stats['mem_percent']})",
            f"Depolama (Disk)   : {stats['disk_total_gb']} GB ({stats['disk_free_gb']} GB Boş)",
            "=================================================================",
            "Vitre Masaüstü Ortamı (Vitre Desktop Environment & Control Center)",
            "Geliştirici: Onur Kol - Artan Linux Türkiye",
            "================================================================="
        ]
        report_file.write_text("\n".join(content), encoding="utf-8")
        return str(report_file)


system_info_service = SystemInfoService()

