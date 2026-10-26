# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Debian Package Extractor & Inspector
Reads .deb packages using native Python ar/tarfile inspection with dpkg-deb fallback.
Extracts control metadata, dependency trees, and package file listings.
"""

import io
import re
import sys
import shutil
import tarfile
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any

from src.vitre_debinstaller.core.constants import DebStatus
from src.vitre_debinstaller.data.models.package_model import DebPackage


class DebExtractor:
    """Extracts and parses Debian (.deb) package archives."""

    @classmethod
    def parse_deb(cls, deb_path: Path) -> DebPackage:
        deb_path = Path(deb_path).resolve()
        if not deb_path.exists() or not deb_path.is_file():
            raise FileNotFoundError(f"Package file not found: {deb_path}")

        file_size = deb_path.stat().st_size
        if file_size < 68:  # 8 bytes magic + 60 bytes ar header
            raise ValueError(f"File is too small to be a valid Debian package: {deb_path.name}")

        # 1. Attempt pure Python parsing
        try:
            return cls._parse_pure_python(deb_path, file_size)
        except Exception as e:
            # 2. Fallback to dpkg-deb if available on system
            if shutil.which("dpkg-deb"):
                try:
                    return cls._parse_with_dpkg_deb(deb_path, file_size)
                except Exception as dpkg_err:
                    raise ValueError(f"Failed to parse Debian package: {e} (dpkg-deb error: {dpkg_err})")
            raise ValueError(f"Failed to parse Debian package: {e}")

    @classmethod
    def _parse_pure_python(cls, deb_path: Path, file_size: int) -> DebPackage:
        data = deb_path.read_bytes()
        if not data.startswith(b"!<arch>\n"):
            raise ValueError("Not a valid Debian (.deb) archive: invalid ar magic header")

        offset = 8
        members: Dict[str, bytes] = {}
        while offset < len(data):
            header = data[offset:offset + 60]
            if len(header) < 60:
                break
            fname = header[:16].decode("ascii", errors="ignore").strip().rstrip("/")
            try:
                fsize = int(header[48:58].decode("ascii", errors="ignore").strip())
            except ValueError:
                break

            offset += 60
            file_bytes = data[offset:offset + fsize]
            members[fname] = file_bytes
            offset += fsize
            if fsize % 2 != 0:
                offset += 1

        # Locate control.tar archive
        control_tar_bytes = None
        for name, b in members.items():
            if "control.tar" in name:
                control_tar_bytes = b
                break

        if not control_tar_bytes:
            raise ValueError("Missing control.tar member in Debian archive")

        # Parse control metadata
        control_fields = cls._read_control_from_tar(control_tar_bytes)

        # Locate data.tar archive
        data_tar_bytes = None
        for name, b in members.items():
            if "data.tar" in name:
                data_tar_bytes = b
                break

        file_list: List[str] = []
        desktop_entry: Optional[str] = None
        if data_tar_bytes:
            file_list, desktop_entry = cls._read_file_list_from_tar(data_tar_bytes)

        return cls._build_deb_package(deb_path, file_size, control_fields, file_list, desktop_entry)

    @classmethod
    def _read_control_from_tar(cls, tar_bytes: bytes) -> Dict[str, str]:
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
            for member in tf.getmembers():
                name = member.name.lstrip("./")
                if name == "control":
                    extracted = tf.extractfile(member)
                    if extracted:
                        text = extracted.read().decode("utf-8", errors="replace")
                        return cls._parse_rfc822_control(text)
        raise ValueError("No 'control' file found in control.tar")

    @classmethod
    def _read_file_list_from_tar(cls, tar_bytes: bytes) -> Tuple[List[str], Optional[str]]:
        file_list: List[str] = []
        desktop_entry: Optional[str] = None
        try:
            with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
                for member in tf.getmembers():
                    clean_path = "/" + member.name.lstrip("./")
                    if clean_path != "/":
                        file_list.append(clean_path)
                    if clean_path.endswith(".desktop") and "/applications/" in clean_path:
                        desktop_entry = clean_path
        except Exception:
            pass
        return sorted(file_list), desktop_entry

    @classmethod
    def _parse_rfc822_control(cls, text: str) -> Dict[str, str]:
        fields: Dict[str, str] = {}
        current_key: Optional[str] = None
        lines = text.splitlines()

        for line in lines:
            if not line.strip():
                continue
            if line.startswith((" ", "\t")) and current_key:
                # Continuation line
                val = line.strip()
                if val == ".":
                    fields[current_key] += "\n\n"
                else:
                    fields[current_key] += " " + val
            elif ":" in line:
                k, v = line.split(":", 1)
                current_key = k.strip().capitalize()
                fields[current_key] = v.strip()

        return fields

    @classmethod
    def _parse_with_dpkg_deb(cls, deb_path: Path, file_size: int) -> DebPackage:
        # Run dpkg-deb -I to extract control
        res_ctrl = subprocess.run(
            ["dpkg-deb", "-I", str(deb_path)],
            capture_output=True, text=True, check=True
        )
        control_fields = cls._parse_rfc822_control(res_ctrl.stdout)

        # Run dpkg-deb -c to extract file list
        res_files = subprocess.run(
            ["dpkg-deb", "-c", str(deb_path)],
            capture_output=True, text=True, check=False
        )
        file_list = []
        desktop_entry = None
        for line in res_files.stdout.splitlines():
            parts = line.split()
            if parts:
                p = "/" + parts[-1].lstrip("./")
                if p != "/":
                    file_list.append(p)
                if p.endswith(".desktop") and "/applications/" in p:
                    desktop_entry = p

        return cls._build_deb_package(deb_path, file_size, control_fields, sorted(file_list), desktop_entry)

    @classmethod
    def _build_deb_package(
        cls,
        deb_path: Path,
        file_size: int,
        fields: Dict[str, str],
        file_list: List[str],
        desktop_entry: Optional[str]
    ) -> DebPackage:
        pkg_name = fields.get("Package", deb_path.stem.split("_")[0])
        version = fields.get("Version", "1.0.0")
        arch = fields.get("Architecture", "all")
        section = fields.get("Section", "utils")
        priority = fields.get("Priority", "optional")
        maintainer = fields.get("Maintainer", "")
        homepage = fields.get("Homepage", "")

        # Installed Size (Debian control provides this in KB)
        try:
            inst_size_kb = int(fields.get("Installed-size", 0))
            inst_size_bytes = inst_size_kb * 1024
        except ValueError:
            inst_size_bytes = 0

        # Dependencies
        depends_raw = fields.get("Depends", "")
        depends = [d.strip() for d in depends_raw.split(",") if d.strip()] if depends_raw else []

        recommends_raw = fields.get("Recommends", "")
        recommends = [r.strip() for r in recommends_raw.split(",") if r.strip()] if recommends_raw else []

        conflicts_raw = fields.get("Conflicts", "")
        conflicts = [c.strip() for c in conflicts_raw.split(",") if c.strip()] if conflicts_raw else []

        # Description
        desc_raw = fields.get("Description", "")
        desc_parts = desc_raw.split("\n", 1)
        short_desc = desc_parts[0].strip() if desc_parts else ""
        long_desc = desc_parts[1].strip() if len(desc_parts) > 1 else ""

        # Check installed version
        installed_version = cls.get_installed_version(pkg_name)
        status = cls.resolve_status(version, installed_version)

        return DebPackage(
            file_path=deb_path,
            file_size_bytes=file_size,
            package_name=pkg_name,
            version=version,
            architecture=arch,
            section=section,
            priority=priority,
            installed_size_bytes=inst_size_bytes,
            maintainer=maintainer,
            homepage=homepage,
            depends=depends,
            recommends=recommends,
            conflicts=conflicts,
            short_description=short_desc,
            long_description=long_desc,
            file_list=file_list,
            desktop_entry=desktop_entry,
            installed_version=installed_version,
            status=status,
        )

    @classmethod
    def get_installed_version(cls, pkg_name: str) -> Optional[str]:
        if not sys.platform.startswith("linux"):
            return None
        if not shutil.which("dpkg-query"):
            return None

        try:
            res = subprocess.run(
                ["dpkg-query", "-W", "-f=${Version}", pkg_name],
                capture_output=True, text=True, timeout=2
            )
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
        except Exception:
            pass
        return None

    @classmethod
    def resolve_status(cls, pkg_version: str, installed_version: Optional[str]) -> DebStatus:
        if not installed_version:
            return DebStatus.NOT_INSTALLED
        cmp = cls.compare_versions(pkg_version, installed_version)
        if cmp == 0:
            return DebStatus.INSTALLED_SAME
        elif cmp > 0:
            return DebStatus.INSTALLED_OLDER  # Package is newer than installed -> upgrade
        else:
            return DebStatus.INSTALLED_NEWER  # Package is older than installed -> downgrade

    @classmethod
    def compare_versions(cls, ver1: str, ver2: str) -> int:
        """Compares two Debian versions. Returns 1 if ver1 > ver2, -1 if ver1 < ver2, 0 if equal."""
        if ver1 == ver2:
            return 0
        if sys.platform.startswith("linux") and shutil.which("dpkg"):
            try:
                res_gt = subprocess.run(["dpkg", "--compare-versions", ver1, "gt", ver2], check=False)
                if res_gt.returncode == 0:
                    return 1
                res_lt = subprocess.run(["dpkg", "--compare-versions", ver1, "lt", ver2], check=False)
                if res_lt.returncode == 0:
                    return -1
                return 0
            except Exception:
                pass

        # Pure-Python version comparison fallback
        return cls._simple_version_cmp(ver1, ver2)

    @classmethod
    def _simple_version_cmp(cls, v1: str, v2: str) -> int:
        def parse_version(v: str) -> Tuple[int, str, str]:
            if ":" in v:
                epoch_str, remainder = v.split(":", 1)
                try:
                    epoch = int(epoch_str)
                except ValueError:
                    epoch = 0
            else:
                epoch = 0
                remainder = v

            if "-" in remainder:
                upstream, revision = remainder.rsplit("-", 1)
            else:
                upstream, revision = remainder, ""

            return epoch, upstream, revision

        def order_char(c: Optional[str]) -> int:
            if c is None:
                return 0
            if c == "~":
                return -1
            if c.isalpha():
                return ord(c)
            return ord(c) + 256

        def cmp_string_part(s1: str, s2: str) -> int:
            i1, i2 = 0, 0
            n1, n2 = len(s1), len(s2)
            while i1 < n1 or i2 < n2:
                while (i1 < n1 and not s1[i1].isdigit()) or (i2 < n2 and not s2[i2].isdigit()):
                    c1 = s1[i1] if (i1 < n1 and not s1[i1].isdigit()) else None
                    c2 = s2[i2] if (i2 < n2 and not s2[i2].isdigit()) else None
                    if c1 != c2:
                        o1 = order_char(c1)
                        o2 = order_char(c2)
                        if o1 < o2:
                            return -1
                        elif o1 > o2:
                            return 1
                    if c1 is not None:
                        i1 += 1
                    if c2 is not None:
                        i2 += 1

                d1_start = i1
                while i1 < n1 and s1[i1].isdigit():
                    i1 += 1
                d1 = int(s1[d1_start:i1]) if i1 > d1_start else 0

                d2_start = i2
                while i2 < n2 and s2[i2].isdigit():
                    i2 += 1
                d2 = int(s2[d2_start:i2]) if i2 > d2_start else 0

                if d1 < d2:
                    return -1
                elif d1 > d2:
                    return 1

            return 0

        e1, u1, r1 = parse_version(v1)
        e2, u2, r2 = parse_version(v2)

        if e1 != e2:
            return 1 if e1 > e2 else -1

        u_cmp = cmp_string_part(u1, u2)
        if u_cmp != 0:
            return u_cmp

        return cmp_string_part(r1, r2)
