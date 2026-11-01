# -*- coding: utf-8 -*-
"""
Vitre Archive - Backend Engine
7Zip / WinRAR uyumlu arşiv oluşturma + çıkarma + listeleme.

Tasarım ilkeleri:
- zip  -> stdlib `zipfile` (ZIP_DEFLATED, allowZip64, UTF-8 dosya adları).
         7Zip ve WinRAR bu çıktıyı yerel olarak açar.
- tar* -> stdlib `tarfile` (PAX_FORMAT; uzun adlar / utf-8 güvenli).
         GNU tar, bsdtar, 7Zip, WinRAR ile uyumlu.
- 7z   -> önce `py7zr` (kuruluysa), yoksa sistemdeki `7z/7zz/7za` CLI.
- rar  -> RAR biçimi tescilli olduğundan *oluşturma* yalnızca `rar` CLI
         varsa yapılır; *çıkarma/listeleme* için `rarfile` ya da
         `unrar / 7z / bsdtar` CLI denenir. Hiçbiri yoksa anlaşılır hata.
- iso  -> *listeleme/çıkarma* için `pycdlib` ya da `7z/bsdtar` CLI;
         *oluşturma* için `pycdlib` ya da `genisoimage/xorriso` CLI.
- Güvenlik: zip-slip koruması (mutlak yol / `..` içeren girdiler atlanır).

Bu modülde Qt bağımlılığı yoktur; birim testler doğrudan çalışır.
"""

from __future__ import annotations

import bz2
import gzip
import lzma
import os
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Sequence

from src.vitre_archive.core.models import ArchiveEntry, ArchiveInfo, detect_format

ProgressCallback = Callable[[int, int, str], None]  # (yapılan, toplam, oanki_ad)


class ArchiveError(Exception):
    """Kullanıcıya gösterilebilir arşiv hatası."""


class ArchivePasswordError(ArchiveError):
    """Parola gerektiren veya hatalı parola girilen arşiv hatası."""


def is_password_error(err: Exception | str) -> bool:
    """Verilen hatanın şifre / parola kaynaklı olup olmadığını belirler."""
    if isinstance(err, ArchivePasswordError):
        return True
    msg = str(err).lower()
    return any(k in msg for k in (
        "password", "parola", "şifre", "sifre",
        "encrypted", "bad password", "wrong password",
        "passphrase", "parolalı", "şifreli", "sifreli",
        "corrupt input data", "failed the read enough data",
        "bad crc", "crc error",
    ))


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------

def _run_cmd(cmd: Sequence[str], timeout: int = 3600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
    )


def _find_bsdtar() -> Optional[str]:
    """Sistemdeki bsdtar veya libarchive tabanlı tar çalıştırılabilirini bulur."""
    p = shutil.which("bsdtar")
    if p:
        return p
    p = shutil.which("tar")
    if p:
        try:
            res = _run_cmd([p, "--version"], timeout=5)
            out = (res.stdout + res.stderr).lower()
            if "bsdtar" in out or "libarchive" in out:
                return p
        except Exception:
            pass
    return None


_EXTRA_SEARCH_PATHS = [
    Path(r"C:\Program Files\WinRAR"),
    Path(r"C:\Program Files (x86)\WinRAR"),
    Path(r"C:\Program Files\7-Zip"),
    Path(r"C:\Program Files (x86)\7-Zip"),
    Path("/usr/bin"),
    Path("/usr/local/bin"),
    Path("/bin"),
]


def _which(*names: str) -> Optional[str]:
    for n in names:
        if n == "bsdtar":
            b = _find_bsdtar()
            if b:
                return b
        else:
            p = shutil.which(n)
            if p:
                return p
            # Sistemdeki bilinen dizinleri kontrol et (özellikle Windows Program Files)
            for d in _EXTRA_SEARCH_PATHS:
                try:
                    cand = d / n
                    if cand.is_file():
                        return str(cand)
                    if not n.lower().endswith(".exe"):
                        cand_exe = d / f"{n}.exe"
                        if cand_exe.is_file():
                            return str(cand_exe)
                except Exception:
                    pass
    return None


def _find_unrar_tool() -> Optional[str]:
    return _which("unrar", "7z", "7zz", "unar", "WinRAR")


def _find_rar_tool() -> Optional[str]:
    return _which("rar", "WinRAR")


def _emit(progress: Optional[ProgressCallback], done: int, total: int, name: str = "") -> None:
    if progress:
        try:
            res = progress(done, total, name)
            if res is False:
                raise ArchiveError("İşlem kullanıcı tarafından iptal edildi.")
        except ArchiveError:
            raise
        except Exception:
            pass


def _sanitize_member_name(name: str) -> Optional[str]:
    """Zip-slip koruması: güvensiz girdiler için None döndürür."""
    if not name:
        return None
    n = name.replace("\\", "/").lstrip("/")
    if n.startswith("../") or "/../" in n or n == "..":
        return None
    # Sürücü harfi (C:/...) gibi mutlak Windows yollarını ele
    if len(n) >= 2 and n[1] == ":":
        return None
    return n or None


def _iter_source_files(sources: Sequence[Path | str]) -> List[tuple[Path, str]]:
    """Kaynak listesini (dosya/klasör) -> [(gerçek_yol, arşiv_içi_ad)] olarak düzleştirir."""
    out: List[tuple[Path, str]] = []
    for s in sources:
        p = Path(s)
        if not p.exists():
            raise ArchiveError(f"Kaynak bulunamadı: {p}")
        if p.is_file():
            out.append((p, p.name))
        else:
            base = p.name or "folder"
            out.append((p, base + "/"))
            for root, dirs, files in os.walk(p):
                rp = Path(root)
                for d in dirs:
                    dp = rp / d
                    rel = dp.relative_to(p)
                    out.append((dp, f"{base}/{rel.as_posix()}/"))
                for f in files:
                    fp = rp / f
                    rel = fp.relative_to(p)
                    out.append((fp, f"{base}/{rel.as_posix()}"))
    return out


def _unique_path(path: Path) -> Path:
    """Var olan dosyanın üzerine yazmamak için `ad (2).ext` üretir."""
    if not path.exists():
        return path
    stem, suffixes = path.name, "".join(path.suffixes)
    base = stem[: -len(suffixes)] if suffixes else stem
    i = 2
    while True:
        cand = path.with_name(f"{base} ({i}){suffixes}")
        if not cand.exists():
            return cand
        i += 1


# ---------------------------------------------------------------------------
# Listeleme
# ---------------------------------------------------------------------------

def list_archive(path: Path | str, password: Optional[str] = None) -> ArchiveInfo:
    p = Path(path)
    if not p.is_file():
        raise ArchiveError(f"Arşiv bulunamadı: {p}")
    fmt = detect_format(p)
    if not fmt:
        raise ArchiveError(f"Desteklenmeyen arşiv biçimi: {p.suffix or p.name}")
    if fmt in ("zip",):
        return _list_zip(p, password)
    if fmt in ("tar", "tar.gz", "tar.bz2", "tar.xz"):
        return _list_tar(p, fmt)
    if fmt in ("gz", "bz2", "xz"):
        return _list_single(p, fmt)
    if fmt == "7z":
        return _list_7z(p, password)
    if fmt == "rar":
        return _list_rar(p, password)
    if fmt == "iso":
        return _list_iso(p)
    raise ArchiveError(f"Desteklenmeyen arşiv biçimi: {fmt}")


def _list_zip(path: Path, password: Optional[str]) -> ArchiveInfo:
    pwd = password.encode("utf-8", "replace") if password else None
    try:
        with zipfile.ZipFile(path, "r") as zf:
            entries: List[ArchiveEntry] = []
            protected = False
            for info in zf.infolist():
                is_dir = info.is_dir()
                dt = datetime(*info.date_time) if info.date_time else None
                entries.append(
                    ArchiveEntry(
                        name=info.filename,
                        size=info.file_size,
                        compressed_size=info.compress_size,
                        modified=dt,
                        is_dir=is_dir,
                    )
                )
                if info.flag_bits & 0x1:
                    protected = True
            # Parola doğrulaması: korumalıysa küçük bir okuma dene
            if pwd is None and protected:
                pass  # liste yine de gösterilir; çıkarma sırasında parola istenir
            return ArchiveInfo(path=path, format="zip", entries=entries,
                               password_protected=protected)
    except zipfile.BadZipFile as e:
        raise ArchiveError(f"Bozuk ZIP arşivi: {e}")
    except RuntimeError as e:
        # Şifreli dosya parolasız okunmak istendiğinde
        if "password" in str(e).lower() or "encrypted" in str(e).lower():
            return ArchiveInfo(path=path, format="zip", entries=[],
                               password_protected=True)
        raise ArchiveError(str(e))


def _list_tar(path: Path, fmt: str) -> ArchiveInfo:
    try:
        with tarfile.open(path, "r:*") as tf:
            entries: List[ArchiveEntry] = []
            for m in tf.getmembers():
                dt = datetime.fromtimestamp(m.mtime) if m.mtime else None
                entries.append(
                    ArchiveEntry(
                        name=m.name,
                        size=m.size if m.isfile() else 0,
                        compressed_size=0,
                        modified=dt,
                        is_dir=m.isdir(),
                    )
                )
            return ArchiveInfo(path=path, format=fmt, entries=entries)
    except (tarfile.TarError, OSError) as e:
        raise ArchiveError(f"Arşiv açılamadı: {e}")


def _list_single(path: Path, fmt: str) -> ArchiveInfo:
    # .gz/.bz2/.xz tek dosyalık sıkıştırmalar: iç ad = uzantısız hali
    inner = path.name
    for ext in (".gz", ".bz2", ".xz"):
        if inner.lower().endswith(ext):
            inner = inner[: -len(ext)]
            break
    try:
        size = path.stat().st_size
    except OSError:
        size = 0
    return ArchiveInfo(
        path=path, format=fmt,
        entries=[ArchiveEntry(name=inner or "data", size=0,
                              compressed_size=size, modified=None, is_dir=False)],
    )


def _list_7z(path: Path, password: Optional[str]) -> ArchiveInfo:
    # 1) py7zr
    try:
        import py7zr  # type: ignore

        entries: List[ArchiveEntry] = []
        with py7zr.SevenZipFile(path, "r", password=password) as z:
            protected = bool(
                getattr(z, "password_protected", False)
                or (callable(getattr(z, "needs_password", None)) and z.needs_password())
            )
            for info in z.list():
                # py7zr FileInfo: filename, uncompressed, compressed, lastwritetime, is_directory
                dt = getattr(info, "lastwritetime", None)
                entries.append(
                    ArchiveEntry(
                        name=str(getattr(info, "filename", "?")),
                        size=int(getattr(info, "uncompressed", 0) or 0),
                        compressed_size=int(getattr(info, "compressed", 0) or 0),
                        modified=dt if isinstance(dt, datetime) else None,
                        is_dir=bool(getattr(info, "is_directory", False)),
                    )
                )
        return ArchiveInfo(path=path, format="7z", entries=entries,
                           password_protected=protected)
    except ImportError:
        pass
    except Exception as e:
        msg = str(e).lower()
        if (
            is_password_error(msg)
            or "bad7zfile" in type(e).__name__.lower()
            or "passwordrequired" in type(e).__name__.lower()
        ):
            return ArchiveInfo(path=path, format="7z", entries=[], password_protected=True)
        raise ArchiveError(f"7Z arşivi açılamadı: {e}")
    # 2) 7z CLI
    cli = _which("7z", "7zz", "7za")
    if cli:
        try:
            cmd = [cli, "l", "-slt", "-p" + (password or ""), str(path)]
            res = _run_cmd(cmd, timeout=60)
            if res.returncode == 0:
                entries = _parse_7z_list(res.stdout)
                protected = "Encrypted = +" in res.stdout or "Method = 7zAES" in res.stdout
                return ArchiveInfo(path=path, format="7z",
                                   entries=entries, password_protected=protected)
            if any(w in (res.stderr + res.stdout).lower() for w in ("wrong password", "password", "encrypted")):
                return ArchiveInfo(path=path, format="7z", entries=[],
                                   password_protected=True)
            raise ArchiveError(f"7Z listelenemedi: {(res.stderr or res.stdout).strip()[:300]}")
        except subprocess.TimeoutExpired:
            raise ArchiveError("7Z listeleme zaman aşımına uğradı.")
    raise ArchiveError(
        "7Z desteği için 'py7zr' (pip install py7zr) ya da 'p7zip-full' paketini kurun."
    )


def _parse_7z_list(output: str) -> List[ArchiveEntry]:
    entries: List[ArchiveEntry] = []
    cur: dict = {}
    for line in output.splitlines():
        if "=" not in line:
            if cur.get("Path"):
                entries.append(
                    ArchiveEntry(
                        name=cur.get("Path", "?"),
                        size=int(cur.get("Size", 0) or 0),
                        compressed_size=int(cur.get("Packed Size", 0) or 0),
                        modified=None,
                        is_dir=cur.get("Folder", "").strip() == "+",
                    )
                )
                cur = {}
            continue
        k, _, v = line.partition("=")
        cur[k.strip()] = v.strip()
    if cur.get("Path"):
        entries.append(
            ArchiveEntry(
                name=cur.get("Path", "?"),
                size=int(cur.get("Size", 0) or 0),
                compressed_size=int(cur.get("Packed Size", 0) or 0),
                modified=None,
                is_dir=cur.get("Folder", "").strip() == "+",
            )
        )
    # Başlık satırlarını ele (7z çıktısındaki ilk Path genelde arşivin kendisidir)
    return [e for e in entries if e.name and e.name != "-"]


def _list_rar(path: Path, password: Optional[str]) -> ArchiveInfo:
    rf_tool = _find_unrar_tool()
    bsd = _find_bsdtar()
    try:
        import rarfile  # type: ignore

        if bsd:
            try:
                rarfile.BSDTAR_TOOL = bsd
            except Exception:
                pass
        if rf_tool and "UNRAR_TOOL" not in os.environ:
            try:
                rarfile.UNRAR_TOOL = rf_tool  # type: ignore[attr-defined]
            except Exception:
                pass
        with rarfile.RarFile(path) as rf:
            entries = [
                ArchiveEntry(
                    name=i.filename,
                    size=i.file_size,
                    compressed_size=i.compress_size,
                    modified=datetime(*i.date_time) if i.date_time else None,
                    is_dir=i.is_dir(),
                )
                for i in rf.infolist()
            ]
            protected = bool(
                any(getattr(i, "needs_password", lambda: False)() for i in rf.infolist())
                or getattr(rf, "needs_password", lambda: False)()
            )
            return ArchiveInfo(path=path, format="rar", entries=entries,
                               password_protected=protected)
    except ImportError:
        pass
    except Exception as e:
        msg = str(e).lower()
        if is_password_error(msg) or "passwordrequired" in type(e).__name__.lower():
            return ArchiveInfo(path=path, format="rar", entries=[], password_protected=True)
        # rarfile başarısız olduysa aşağıda CLI ile dene
        pass

    cli = rf_tool or _which("unrar", "7z", "7zz", "bsdtar")
    if cli:
        try:
            base = os.path.basename(cli).lower()
            is_bsd = "bsdtar" in base or base.startswith("tar")
            if "unrar" in base or base == "rar" or base == "rar.exe":
                cmd = [cli, "l", "-p" + (password or "-"), str(path)]
            elif "winrar" in base:
                cmd = [cli, "lt", f"-p{password}" if password else "-p-", str(path)]
            elif is_bsd:
                cmd = [cli, "-tf", str(path)]
            else:
                cmd = [cli, "l", "-slt", str(path)]
            res = _run_cmd(cmd, timeout=60)
            if res.returncode == 0:
                if is_bsd:
                    return ArchiveInfo(
                        path=path, format="rar",
                        entries=[ArchiveEntry(name=l.strip().lstrip("./"), is_dir=l.strip().endswith("/"))
                                 for l in res.stdout.splitlines() if l.strip() and l.strip() != "."],
                    )
                return ArchiveInfo(path=path, format="rar",
                                   entries=_parse_7z_list(res.stdout))
            if res.returncode == 11 or is_password_error(res.stderr + res.stdout):
                return ArchiveInfo(path=path, format="rar", entries=[], password_protected=True)
            raise ArchiveError(f"RAR listelenemedi: {(res.stderr or res.stdout).strip()[:300]}")
        except subprocess.TimeoutExpired:
            raise ArchiveError("RAR listeleme zaman aşımına uğradı.")
    raise ArchiveError(
        "RAR desteği için 'unrar', 'WinRAR' ya da 'p7zip-full' kurulu olmalıdır."
    )


def _list_iso(path: Path, _password: Optional[str] = None) -> ArchiveInfo:
    try:
        import pycdlib  # type: ignore

        iso = pycdlib.PyCdlib()
        iso.open(str(path))
        entries: List[ArchiveEntry] = []
        try:
            walk_kw = {}
            if iso.has_joliet():
                walk_kw = {"joliet_path": "/"}
            elif getattr(iso, "rock_ridge", False):
                walk_kw = {"rr_path": "/"}
            else:
                walk_kw = {"iso_path": "/"}
            kw_name = list(walk_kw.keys())[0]

            for dirname, dirlist, filelist in iso.walk(**walk_kw):
                d_clean = dirname.strip("/")
                for d in dirlist:
                    full_d = (d_clean + "/" + d if d_clean else d) + "/"
                    entries.append(ArchiveEntry(name=full_d, size=0, compressed_size=0, is_dir=True))
                for f in filelist:
                    full = (d_clean + "/" + f if d_clean else f)
                    iso_rec_path = ("/" + d_clean + "/" + f).replace("//", "/")
                    size, dt = 0, None
                    try:
                        rec = iso.get_record(**{kw_name: iso_rec_path})
                        size = int(getattr(rec, "data_length", 0) or 0)
                        v = rec.date_time
                        dt = datetime(v.years_since_1900 + 1900, v.month, v.day_of_month,
                                      v.hours, v.minutes, v.seconds)
                    except Exception:
                        pass
                    entries.append(ArchiveEntry(name=full, size=size,
                                                compressed_size=size, modified=dt, is_dir=False))
        finally:
            iso.close()
        return ArchiveInfo(path=path, format="iso", entries=entries)
    except ImportError:
        pass
    except Exception:
        # pycdlib başarısız olursa CLI'ya düş
        pass
    cli = _which("7z", "7zz", "bsdtar")
    if cli:
        try:
            is_bsd = "bsdtar" in cli.lower() or os.path.basename(cli).lower().startswith("tar")
            cmd = [cli, "-tf", str(path)] if is_bsd else [cli, "l", "-slt", str(path)]
            res = _run_cmd(cmd, timeout=60)
            if res.returncode == 0:
                if is_bsd:
                    entries = [ArchiveEntry(name=l.strip().lstrip("./"), is_dir=l.strip().endswith("/"))
                               for l in res.stdout.splitlines() if l.strip() and l.strip() != "."]
                else:
                    entries = _parse_7z_list(res.stdout)
                return ArchiveInfo(path=path, format="iso", entries=entries)
            raise ArchiveError(f"ISO listelenemedi: {(res.stderr or res.stdout).strip()[:300]}")
        except subprocess.TimeoutExpired:
            raise ArchiveError("ISO listeleme zaman aşımına uğradı.")
    raise ArchiveError("ISO desteği için 'pycdlib' ya da 'p7zip-full' kurun.")


# ---------------------------------------------------------------------------
# Çıkarma
# ---------------------------------------------------------------------------

def extract_archive(
    src: Path | str,
    dest_dir: Path | str,
    members: Optional[Sequence[str]] = None,
    password: Optional[str] = None,
    progress: Optional[ProgressCallback] = None,
) -> Path:
    src_p = Path(src)
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    fmt = detect_format(src_p)
    if not fmt:
        raise ArchiveError(f"Desteklenmeyen arşiv biçimi: {src_p.suffix or src_p.name}")
    wanted = set(members) if members else None
    if fmt == "zip":
        _extract_zip(src_p, dest, wanted, password, progress)
    elif fmt in ("tar", "tar.gz", "tar.bz2", "tar.xz"):
        _extract_tar(src_p, dest, wanted, progress)
    elif fmt in ("gz", "bz2", "xz"):
        _extract_single(src_p, dest, fmt, progress)
    elif fmt == "7z":
        _extract_7z(src_p, dest, wanted, password, progress)
    elif fmt == "rar":
        _extract_rar(src_p, dest, wanted, password, progress)
    elif fmt == "iso":
        _extract_iso(src_p, dest, wanted, progress)
    else:
        raise ArchiveError(f"Desteklenmeyen arşiv biçimi: {fmt}")
    return dest


def _extract_zip(src: Path, dest: Path, wanted: Optional[set],
                 password: Optional[str], progress: Optional[ProgressCallback]) -> None:
    pwd = password.encode("utf-8", "replace") if password else None
    if password:
        try:
            import pyzipper  # type: ignore

            with pyzipper.AESZipFile(src, "r") as pzf:
                pzf.setpassword(pwd)
                infos = pzf.infolist()
                targets = [i for i in infos if wanted is None or i.filename in wanted]
                total = len(targets)
                for idx, info in enumerate(targets, 1):
                    clean = _sanitize_member_name(info.filename)
                    if clean is None:
                        _emit(progress, idx, total, info.filename)
                        continue
                    _emit(progress, idx - 1, total, info.filename)
                    try:
                        pzf.extract(info, path=dest, pwd=pwd)
                    except Exception as e:
                        msg = str(e).lower()
                        if "password" in msg or "crc" in msg or "bad password" in msg or "encrypted" in msg:
                            raise ArchivePasswordError("Hatalı parola veya arşiv şifreli.")
                        raise ArchiveError(f"Çıkarma hatası: {e}")
                    _emit(progress, idx, total, info.filename)
                return
        except ImportError:
            pass
        except ArchivePasswordError:
            raise
        except ArchiveError:
            raise
        except Exception:
            pass

    try:
        with zipfile.ZipFile(src, "r") as zf:
            infos = zf.infolist()
            targets = [i for i in infos if wanted is None or i.filename in wanted]
            total = len(targets)
            for idx, info in enumerate(targets, 1):
                clean = _sanitize_member_name(info.filename)
                if clean is None:
                    _emit(progress, idx, total, info.filename)
                    continue
                _emit(progress, idx - 1, total, info.filename)
                try:
                    zf.extract(info, path=dest, pwd=pwd)
                except (RuntimeError, NotImplementedError, zipfile.BadZipFile) as e:
                    if any(w in str(e).lower() for w in ("password", "encrypted", "crc", "bad password")):
                        raise ArchivePasswordError("Bu arşiv parolalıdır veya parola hatalı.")
                    try:
                        import pyzipper  # type: ignore

                        with pyzipper.AESZipFile(src, "r") as pzf:
                            if pwd:
                                pzf.setpassword(pwd)
                            pzf.extract(info.filename, path=dest, pwd=pwd)
                            _emit(progress, idx, total, info.filename)
                            continue
                    except Exception as pe:
                        if any(w in str(pe).lower() for w in ("password", "encrypted", "crc", "bad password")):
                            raise ArchivePasswordError("Bu arşiv parolalıdır veya parola hatalı.")
                        pass
                    raise ArchiveError(f"Çıkarma hatası: {e}")
                _emit(progress, idx, total, info.filename)
    except zipfile.BadZipFile as e:
        if "crc" in str(e).lower():
            raise ArchivePasswordError("Hatalı parola veya bozuk ZIP arşivi.")
        raise ArchiveError(f"Bozuk ZIP arşivi: {e}")


def _extract_tar(src: Path, dest: Path, wanted: Optional[set],
                 progress: Optional[ProgressCallback]) -> None:
    try:
        with tarfile.open(src, "r:*") as tf:
            members = tf.getmembers()
            targets = [m for m in members if wanted is None or m.name in wanted]
            total = len(targets)
            for idx, m in enumerate(targets, 1):
                clean = _sanitize_member_name(m.name)
                if clean is None:
                    _emit(progress, idx, total, m.name)
                    continue
                _emit(progress, idx - 1, total, m.name)
                # Güvenli çıkarma: mutlak yol ve dışarı taşma engelle
                target = (dest / clean).resolve()
                try:
                    target.relative_to(dest.resolve())
                except ValueError:
                    _emit(progress, idx, total, m.name)
                    continue
                try:
                    if hasattr(tarfile, "data_filter"):
                        tf.extract(m, path=dest, filter="data")  # type: ignore[attr-defined]
                    else:
                        tf.extract(m, path=dest)
                except (tarfile.TarError, OSError) as e:
                    raise ArchiveError(f"Çıkarma hatası ({m.name}): {e}")
                _emit(progress, idx, total, m.name)
    except (tarfile.TarError, OSError) as e:
        raise ArchiveError(f"Arşiv açılamadı: {e}")


def _extract_single(src: Path, dest: Path, fmt: str, progress: Optional[ProgressCallback]) -> None:
    inner = src.name
    for ext in (".gz", ".bz2", ".xz"):
        if inner.lower().endswith(ext):
            inner = inner[: -len(ext)]
            break
    out = _unique_path(dest / (inner or "data"))
    opener = {"gz": gzip.open, "bz2": bz2.open, "xz": lzma.open}[fmt]
    _emit(progress, 0, 1, src.name)
    try:
        with opener(src, "rb") as fin, open(out, "wb") as fout:
            shutil.copyfileobj(fin, fout, length=1024 * 256)
    except (OSError, EOFError, lzma.LZMAError) as e:
        raise ArchiveError(f"Çıkarma hatası: {e}")
    _emit(progress, 1, 1, out.name)


def _extract_7z(src: Path, dest: Path, wanted: Optional[set],
                password: Optional[str], progress: Optional[ProgressCallback]) -> None:
    try:
        import py7zr  # type: ignore

        with py7zr.SevenZipFile(src, "r", password=password) as z:
            names = z.getnames()
            targets = [n for n in names if wanted is None or n in wanted]
            _emit(progress, 0, max(len(targets), 1), src.name)
            z.extract(targets=targets if wanted else None, path=dest)
            _emit(progress, max(len(targets), 1), max(len(targets), 1), src.name)
            return
    except ImportError:
        pass
    except Exception as e:
        msg = str(e).lower()
        if (
            isinstance(e, (getattr(py7zr.exceptions, "PasswordRequired", ()),
                           getattr(py7zr.exceptions, "Bad7zFile", ()),
                           getattr(py7zr.exceptions, "DecompressionError", ())))
            or any(w in msg for w in ("password", "encrypted", "corrupt input data", "wrong password"))
        ):
            raise ArchivePasswordError("Bu 7Z arşivi parolalıdır veya parola hatalı.")
        raise ArchiveError(f"7Z çıkarılamadı: {e}")
    cli = _which("7z", "7zz", "7za")
    if not cli:
        raise ArchiveError("7Z çıkarmak için 'py7zr' ya da 'p7zip-full' kurun.")
    cmd = [cli, "x", f"-o{dest}", "-y"]
    cmd += [f"-p{password}"] if password else ["-p"]
    cmd += [str(src), *([] if wanted is None else list(wanted))]
    res = _run_cmd(cmd, timeout=3600)
    if res.returncode != 0:
        out = (res.stderr or res.stdout)
        if any(w in out.lower() for w in ("wrong password", "password", "encrypted", "data error", "crc error")):
            raise ArchivePasswordError("Hatalı parola veya 7Z arşivi parolalı.")
        raise ArchiveError(f"7Z çıkarılamadı: {out.strip()[:400]}")


def _extract_rar(src: Path, dest: Path, wanted: Optional[set],
                 password: Optional[str], progress: Optional[ProgressCallback]) -> None:
    tool = _find_unrar_tool()
    bsd = _find_bsdtar()
    try:
        import rarfile  # type: ignore

        if bsd:
            try:
                rarfile.BSDTAR_TOOL = bsd
            except Exception:
                pass
        if tool and "UNRAR_TOOL" not in os.environ:
            try:
                rarfile.UNRAR_TOOL = tool  # type: ignore[attr-defined]
            except Exception:
                pass
        with rarfile.RarFile(src) as rf:
            infos = rf.infolist()
            targets = [i for i in infos if wanted is None or i.filename in wanted]
            total = len(targets)
            for idx, info in enumerate(targets, 1):
                clean = _sanitize_member_name(info.filename)
                if clean is None:
                    _emit(progress, idx, total, info.filename)
                    continue
                _emit(progress, idx - 1, total, info.filename)
                try:
                    rf.extract(info, path=dest, pwd=password)
                except Exception as e:
                    if (
                        any(w in str(e).lower() for w in ("password", "parola", "encrypted", "failed the read enough data"))
                        or isinstance(e, (getattr(rarfile, "PasswordRequired", ()),
                                          getattr(rarfile, "BadPassword", ()),
                                          getattr(rarfile, "RarCRCError", ())))
                    ):
                        raise ArchivePasswordError("Bu RAR arşivi parolalıdır veya parola hatalı.")
                    raise ArchiveError(f"Çıkarma hatası: {e}")
                _emit(progress, idx, total, info.filename)
            return
    except ImportError:
        pass
    except ArchivePasswordError:
        raise
    except ArchiveError:
        raise
    except Exception as e:
        if (
            any(w in str(e).lower() for w in ("password", "parola", "encrypted", "failed the read enough data"))
            or isinstance(e, (getattr(rarfile, "PasswordRequired", ()),
                              getattr(rarfile, "BadPassword", ()),
                              getattr(rarfile, "RarCRCError", ())))
        ):
            raise ArchivePasswordError("Bu RAR arşivi parolalıdır veya parola hatalı.")
        # rarfile çıkarma başarısız olursa aşağıda CLI ile dene
        pass

    cli = tool or _which("unrar", "7z", "7zz", "bsdtar")
    if not cli:
        raise ArchiveError("RAR çıkarmak için 'unrar', 'WinRAR' ya da 'p7zip-full' kurun.")
    base = os.path.basename(cli).lower()
    is_bsd = "bsdtar" in base or base.startswith("tar")
    if "unrar" in base or base.startswith("rar"):
        cmd = [cli, "x", "-y", f"-p{password}" if password else "-p-", str(src), str(dest) + os.sep]
    elif "winrar" in base:
        cmd = [cli, "x", "-ibck", "-y", f"-p{password}" if password else "-p-", str(src), str(dest) + os.sep]
    elif is_bsd:
        cmd = [cli, "-xf", str(src), "-C", str(dest)]
        if wanted:
            cmd += list(wanted)
    else:
        cmd = [cli, "x", f"-o{dest}", "-y", str(src)]
        if password:
            cmd.insert(2, f"-p{password}")
        if wanted:
            cmd += list(wanted)
    res = _run_cmd(cmd, timeout=3600)
    if res.returncode != 0:
        out = (res.stderr or res.stdout)
        if res.returncode == 11 or any(w in out.lower() for w in ("password", "parola", "encrypted", "wrong password", "bad password", "checksum error", "corrupt or password")):
            raise ArchivePasswordError("Bu RAR arşivi parolalıdır veya parola hatalı.")
        raise ArchiveError(f"RAR çıkarılamadı: {(res.stderr or res.stdout).strip()[:400]}")


def _extract_iso(src: Path, dest: Path, wanted: Optional[set],
                 progress: Optional[ProgressCallback]) -> None:
    # 1) Önce CLI (hızlı ve eksiksiz), yoksa pycdlib
    cli = _which("7z", "7zz", "bsdtar")
    if cli:
        try:
            is_bsd = "bsdtar" in cli.lower() or os.path.basename(cli).lower().startswith("tar")
            if is_bsd:
                cmd = [cli, "-xf", str(src), "-C", str(dest)]
                if wanted:
                    cmd += list(wanted)
            else:
                cmd = [cli, "x", f"-o{dest}", "-y", str(src)]
                if wanted:
                    cmd += list(wanted)
            res = _run_cmd(cmd, timeout=3600)
            if res.returncode == 0:
                return
        except subprocess.TimeoutExpired:
            raise ArchiveError("ISO çıkarma zaman aşımına uğradı.")
    # 2) pycdlib
    try:
        import pycdlib  # type: ignore

        iso = pycdlib.PyCdlib()
        iso.open(str(src))
        try:
            walk_kw = {}
            if iso.has_joliet():
                walk_kw = {"joliet_path": "/"}
            elif getattr(iso, "rock_ridge", False):
                walk_kw = {"rr_path": "/"}
            else:
                walk_kw = {"iso_path": "/"}
            kw_name = list(walk_kw.keys())[0]

            paths: List[str] = []
            for dirname, _d, filelist in iso.walk(**walk_kw):
                d_clean = dirname.rstrip("/")
                for f in filelist:
                    paths.append((d_clean + "/" + f).replace("//", "/"))
            if wanted is not None:
                paths = [p for p in paths if p.lstrip("/") in wanted or p in wanted]
            total = max(len(paths), 1)
            for idx, ipath in enumerate(paths, 1):
                rel = _sanitize_member_name(ipath.lstrip("/"))
                if rel is None:
                    _emit(progress, idx, total, ipath)
                    continue
                _emit(progress, idx - 1, total, rel)
                out = dest / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                try:
                    iso.get_file_from_iso(str(out), **{kw_name: ipath})
                except Exception:
                    pass
                _emit(progress, idx, total, rel)
            return
        finally:
            iso.close()
    except ImportError:
        pass
    except Exception as e:
        raise ArchiveError(f"ISO çıkarılamadı: {e}")
    raise ArchiveError("ISO çıkarmak için 'pycdlib' ya da 'p7zip-full' kurun.")


# ---------------------------------------------------------------------------
# Oluşturma (7Zip / WinRAR uyumlu)
# ---------------------------------------------------------------------------

def create_archive(
    dest: Path | str,
    sources: Sequence[Path | str],
    fmt: str = "zip",
    password: Optional[str] = None,
    level: Optional[int] = None,
    progress: Optional[ProgressCallback] = None,
) -> Path:
    dest_p = Path(dest)
    fmt = (fmt or "zip").lower()
    if fmt == "tgz":
        fmt = "tar.gz"
    if fmt == "tbz2" or fmt == "tbz":
        fmt = "tar.bz2"
    if fmt == "txz":
        fmt = "tar.xz"
    if not sources:
        raise ArchiveError("Sıkıştırılacak dosya seçilmedi.")
    if dest_p.exists() and dest_p.is_dir():
        raise ArchiveError("Hedef bir klasör; lütfen dosya adı girin.")
    dest_p.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "zip":
        return _create_zip(dest_p, sources, password, level, progress)
    if fmt in ("tar", "tar.gz", "tar.bz2", "tar.xz"):
        if password:
            raise ArchiveError("TAR biçimi parola korumayı desteklemez; ZIP ya da 7Z kullanın.")
        return _create_tar(dest_p, sources, fmt, level, progress)
    if fmt in ("gz", "bz2", "xz"):
        if len(list(sources)) != 1 or Path(str(list(sources)[0])).is_dir():
            raise ArchiveError(f"{fmt.upper()} tek dosya sıkıştırır; birden çok öğe için TAR.GZ kullanın.")
        if password:
            raise ArchiveError(f"{fmt.upper()} parola korumayı desteklemez; ZIP ya da 7Z kullanın.")
        return _create_single(dest_p, Path(str(list(sources)[0])), fmt, level, progress)
    if fmt == "7z":
        return _create_7z(dest_p, sources, password, level, progress)
    if fmt == "rar":
        return _create_rar(dest_p, sources, progress)
    if fmt == "iso":
        return _create_iso(dest_p, sources, progress)
    raise ArchiveError(f"Desteklenmeyen biçim: {fmt}")


def _create_zip(dest: Path, sources: Sequence[Path | str], password: Optional[str],
                level: Optional[int], progress: Optional[ProgressCallback]) -> Path:
    if password:
        # stdlib yazarken şifreleme yapamaz; pyzipper varsa kullan
        try:
            import pyzipper  # type: ignore

            return _create_zip_encrypted(dest, sources, password, level, progress)
        except ImportError:
            raise ArchiveError(
                "Parolalı ZIP için 'pyzipper' gerekli (pip install pyzipper). "
                "Ya da parolasız ZIP / parolalı 7Z oluşturun."
            )
    items = _iter_source_files(sources)
    total = len(items)
    lvl = 6 if level is None else max(0, min(9, level))
    # ZIP_DEFLATED + allowZip64 + UTF-8 + standard ZipInfo attributes -> 7Zip/WinRAR ile tam uyumlu
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=lvl, allowZip64=True) as zf:
        for idx, (real, arc) in enumerate(items, 1):
            _emit(progress, idx - 1, total, arc)
            st = real.stat()
            mtime = datetime.fromtimestamp(st.st_mtime).timetuple()[:6]
            if arc.endswith("/") and real.is_dir():
                zinfo = zipfile.ZipInfo(arc, date_time=mtime)
                # Unix mode: 0o40755 in upper 16 bits; MS-DOS directory flag: 0x10 in lower byte
                zinfo.external_attr = (0o40755 << 16) | 0x10
                zinfo.compress_type = zipfile.ZIP_STORED
                zinfo.flag_bits |= 0x800  # UTF-8 filename
                zf.writestr(zinfo, b"")
            else:
                arc_name = arc.replace("\\", "/").rstrip("/")
                zinfo = zipfile.ZipInfo(arc_name, date_time=mtime)
                mode = 0o100755 if (st.st_mode & 0o111) else 0o100644
                zinfo.external_attr = (mode << 16) | 0x20
                zinfo.compress_type = zipfile.ZIP_DEFLATED
                zinfo.compress_level = lvl
                zinfo.flag_bits |= 0x800  # UTF-8 filename
                with open(real, "rb") as fin:
                    with zf.open(zinfo, "w") as fout:
                        shutil.copyfileobj(fin, fout, 1024 * 64)
            _emit(progress, idx, total, arc)
    return dest


def _create_zip_encrypted(dest: Path, sources: Sequence[Path | str], password: str,
                          level: Optional[int], progress: Optional[ProgressCallback]) -> Path:
    import pyzipper  # type: ignore

    items = _iter_source_files(sources)
    total = len(items)
    lvl = 6 if level is None else max(0, min(9, level))
    with pyzipper.AESZipFile(dest, "w", compression=pyzipper.ZIP_DEFLATED,
                             compresslevel=lvl, allowZip64=True,
                             encryption=pyzipper.WZ_AES) as zf:
        zf.setpassword(password.encode("utf-8", "replace"))
        for idx, (real, arc) in enumerate(items, 1):
            _emit(progress, idx - 1, total, arc)
            arc_clean = arc.rstrip("/") if arc.endswith("/") else arc
            zf.write(real, arcname=arc_clean)
            _emit(progress, idx, total, arc)
    return dest


def _create_tar(dest: Path, sources: Sequence[Path | str], fmt: str,
                level: Optional[int], progress: Optional[ProgressCallback]) -> Path:
    mode_map = {"tar": "w", "tar.gz": "w:gz", "tar.bz2": "w:bz2", "tar.xz": "w:xz"}
    mode = mode_map[fmt]
    items = _iter_source_files(sources)
    total = len(items)
    # PAX_FORMAT: uzun dosya adları + UTF-8 -> GNU tar / 7Zip / WinRAR uyumlu
    with tarfile.open(dest, mode, format=tarfile.PAX_FORMAT) as tf:
        seen: set[str] = set()
        for idx, (real, arc) in enumerate(items, 1):
            _emit(progress, idx - 1, total, arc)
            clean = arc.rstrip("/")
            if clean in seen:
                _emit(progress, idx, total, arc)
                continue
            seen.add(clean)
            ti = tf.gettarinfo(str(real), arcname=clean if not arc.endswith("/") else clean)
            # Kök sahipliğini sıfırla (taşınabilirlik + gizlilik)
            ti.uid, ti.gid, ti.uname, ti.gname = 0, 0, "", ""
            st = real.stat()
            ti.mode = 0o755 if ti.isdir() else (0o755 if (st.st_mode & 0o111) else 0o644)
            if ti.isdir():
                tf.addfile(ti)
            elif real.is_file():
                with open(real, "rb") as f:
                    tf.addfile(ti, f)
            _emit(progress, idx, total, arc)
    return dest


def _create_single(dest: Path, src: Path, fmt: str,
                   level: Optional[int], progress: Optional[ProgressCallback]) -> Path:
    lvl = 6 if level is None else max(1, min(9, level))
    opener = {"gz": gzip.open, "bz2": bz2.open, "xz": lzma.open}[fmt]
    kwargs = {"compresslevel": lvl} if fmt in ("gz", "bz2") else {"preset": lvl}
    _emit(progress, 0, 1, src.name)
    with open(src, "rb") as fin, opener(dest, "wb", **kwargs) as fout:  # type: ignore[arg-type]
        shutil.copyfileobj(fin, fout, length=1024 * 256)
    _emit(progress, 1, 1, dest.name)
    return dest


def _create_7z(dest: Path, sources: Sequence[Path | str], password: Optional[str],
               level: Optional[int], progress: Optional[ProgressCallback]) -> Path:
    try:
        import py7zr  # type: ignore

        preset = 6 if level is None else max(0, min(9, level))
        filters = [{"id": py7zr.FILTER_LZMA2, "preset": preset}]
        # py7zr doğrudan kaynakları yazar (geçici klasör kalıntısı bırakmaz)
        total = len(sources)
        with py7zr.SevenZipFile(dest, "w", password=password, filters=filters,
                                header_encryption=bool(password)) as z:
            for idx, s in enumerate(sources, 1):
                sp = Path(s)
                _emit(progress, idx - 1, total, sp.name)
                if sp.is_dir():
                    z.writeall(sp, arcname=sp.name)
                else:
                    z.write(sp, arcname=sp.name)
                _emit(progress, idx, total, sp.name)
        return dest
    except ImportError:
        pass
    cli = _which("7z", "7zz", "7za")
    if not cli:
        raise ArchiveError("7Z oluşturmak için 'py7zr' (pip install py7zr) ya da 'p7zip-full' kurun.")
    cmd = [cli, "a", "-t7z", "-y", f"-mx={6 if level is None else max(0, min(9, level))}"]
    if password:
        cmd.append(f"-p{password}")
        cmd.append("-mhe=on")
    cmd.append(str(dest))
    cmd += [str(Path(s)) for s in sources]
    res = _run_cmd(cmd, timeout=3600)
    if res.returncode != 0:
        raise ArchiveError(f"7Z oluşturulamadı: {(res.stderr or res.stdout).strip()[:400]}")
    return dest


def _create_rar(dest: Path, sources: Sequence[Path | str],
                progress: Optional[ProgressCallback]) -> Path:
    cli = _find_rar_tool()
    if not cli:
        raise ArchiveError(
            "RAR oluşturma tescilli 'rar' aracını gerektirir ve sistemde bulunamadı. "
            "7Zip/WinRAR uyumu için ZIP ya da 7Z oluşturun."
        )
    _emit(progress, 0, len(sources), dest.name)
    base = os.path.basename(cli).lower()
    if "winrar" in base:
        cmd = [cli, "a", "-ibck", "-y", str(dest), *[str(Path(s)) for s in sources]]
    else:
        cmd = [cli, "a", "-y", str(dest), *[str(Path(s)) for s in sources]]
    res = _run_cmd(cmd, timeout=3600)
    if res.returncode != 0:
        raise ArchiveError(f"RAR oluşturulamadı: {(res.stderr or res.stdout).strip()[:400]}")
    _emit(progress, len(sources), len(sources), dest.name)
    return dest


def _create_iso(dest: Path, sources: Sequence[Path | str],
                progress: Optional[ProgressCallback]) -> Path:
    _emit(progress, 0, 1, dest.name)
    # 1) pycdlib (saf Python, Joliet Level 3 - 7Zip/WinRAR/Linux/Windows uyumlu)
    try:
        import pycdlib  # type: ignore

        iso = pycdlib.PyCdlib()
        iso.new(interchange_level=3, joliet=3, vol_ident="VITRE")
        dir_counter = 1
        file_counter = 1
        added_dirs: dict[str, str] = {"/": ""}

        def ensure_iso_dirs(j_dir_path: str) -> str:
            nonlocal dir_counter
            parts = [p for p in j_dir_path.strip("/").split("/") if p]
            cur_j = ""
            cur_iso = ""
            for part in parts:
                cur_j = cur_j + "/" + part
                if cur_j not in added_dirs:
                    iso_name = f"DIR{dir_counter}"
                    dir_counter += 1
                    iso_dir_path = (cur_iso + "/" + iso_name).replace("//", "/")
                    iso.add_directory(iso_path=iso_dir_path, joliet_path=cur_j)
                    added_dirs[cur_j] = iso_dir_path
                cur_iso = added_dirs[cur_j]
            return cur_iso

        total = len(sources)
        for idx, s in enumerate(sources, 1):
            sp = Path(s)
            base = sp.name
            _emit(progress, idx - 1, total, base)
            if sp.is_file():
                iso_name = f"F{file_counter}.DAT;1"
                file_counter += 1
                iso.add_file(str(sp), iso_path="/" + iso_name, joliet_path="/" + base)
            else:
                ensure_iso_dirs("/" + base)
                for root, dirs, files in os.walk(sp):
                    rp = Path(root)
                    rel = rp.relative_to(sp).as_posix()
                    rel_prefix = (rel + "/") if rel != "." else ""
                    for d in dirs:
                        j_sub = ("/" + base + "/" + rel_prefix + d).replace("//", "/")
                        ensure_iso_dirs(j_sub)
                    for f in files:
                        fp = rp / f
                        j_f = ("/" + base + "/" + rel_prefix + f).replace("//", "/")
                        j_parent = "/".join(j_f.split("/")[:-1]) or "/"
                        parent_iso = ensure_iso_dirs(j_parent)
                        iso_name = f"F{file_counter}.DAT;1"
                        file_counter += 1
                        iso.add_file(str(fp), iso_path=parent_iso + "/" + iso_name, joliet_path=j_f)
            _emit(progress, idx, total, base)
        iso.write(str(dest))
        iso.close()
        _emit(progress, 1, 1, dest.name)
        return dest
    except ImportError:
        pass
    except Exception:
        pass

    # 2) Sistem araçları
    cli = _which("genisoimage", "mkisofs", "xorriso")
    if cli:
        base = os.path.basename(cli)
        if base == "xorriso":
            cmd = [cli, "-as", "mkisofs", "-J", "-R", "-o", str(dest),
                   *[str(Path(s)) for s in sources]]
        else:
            cmd = [cli, "-J", "-R", "-o", str(dest), *[str(Path(s)) for s in sources]]
        res = _run_cmd(cmd, timeout=3600)
        if res.returncode == 0:
            _emit(progress, 1, 1, dest.name)
            return dest
        raise ArchiveError(f"ISO oluşturulamadı: {(res.stderr or res.stdout).strip()[:400]}")
    raise ArchiveError(
        "ISO oluşturmak için 'pycdlib' (pip install pycdlib) ya da "
        "'genisoimage/xorriso' paketini kurun."
    )


# ---------------------------------------------------------------------------
# Kolay işlemler (bağlam menüsü + sürükle-bırak için)
# ---------------------------------------------------------------------------

def extract_here(archive: Path | str, password: Optional[str] = None,
                 progress: Optional[ProgressCallback] = None) -> Path:
    """Arşivi bulunduğu klasöre çıkarır."""
    src = Path(archive)
    return extract_archive(src, src.parent, password=password, progress=progress)


def extract_to_folder(archive: Path | str, password: Optional[str] = None,
                      progress: Optional[ProgressCallback] = None) -> Path:
    """Arşiv adında bir alt klasör oluşturup içine çıkarır."""
    src = Path(archive)
    stem = src.name
    for ext in (".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".tbz2", ".tbz", ".txz"):
        if stem.lower().endswith(ext):
            stem = stem[: -len(ext)]
            break
    else:
        stem = src.stem
    dest = _unique_path(src.parent / stem)
    dest.mkdir(parents=True, exist_ok=True)
    return extract_archive(src, dest, password=password, progress=progress)


def compress_to(
    dest: Path | str,
    sources: Sequence[Path | str],
    fmt: str = "zip",
    password: Optional[str] = None,
    level: Optional[int] = None,
    progress: Optional[ProgressCallback] = None,
) -> Path:
    dest_p = Path(dest)
    # Uzantı yoksa biçime göre ekle
    if not detect_format(dest_p):
        from .models import default_extension

        dest_p = dest_p.with_name(dest_p.name + default_extension(fmt))
    return create_archive(dest_p, sources, fmt=fmt, password=password,
                          level=level, progress=progress)


def is_archive_password_protected(path: Path | str) -> bool:
    """Checks whether the archive is encrypted."""
    try:
        info = list_archive(path)
        return bool(info.password_protected)
    except Exception as e:
        return is_password_error(e)


def extract_entries(
    archive: Path | str,
    members: Sequence[str],
    dest: Path | str,
    password: Optional[str] = None,
    progress: Optional[ProgressCallback] = None,
) -> Path:
    """Extracts a subset of archive entries to the destination directory."""
    return extract_archive(archive, dest, members=list(members), password=password, progress=progress)


def extract_single_entry(
    archive: Path | str,
    member: str,
    dest: Path | str,
    password: Optional[str] = None,
) -> Path:
    """Extracts a single member to destination directory and returns its local path."""
    dest_path = Path(dest)
    dest_path.mkdir(parents=True, exist_ok=True)
    extract_archive(archive, dest_path, members=[member], password=password)
    direct = dest_path / Path(member).name
    if direct.exists():
        return direct
    found = list(dest_path.rglob(Path(member).name))
    return found[0] if found else dest_path / member


def add_to_archive(
    archive: Path | str,
    new_paths: Sequence[Path | str],
    fmt: Optional[str] = None,
    password: Optional[str] = None,
    progress: Optional[ProgressCallback] = None,
) -> None:
    """Adds new files or folders to an existing archive."""
    arc_path = Path(archive)
    if fmt is None:
        fmt = detect_format(arc_path) or "zip"
    valid_paths = [Path(p) for p in new_paths if Path(p).exists()]
    if not valid_paths:
        return

    if fmt == "zip":
        existing = set()
        try:
            with zipfile.ZipFile(arc_path, "r") as zf:
                existing = set(zf.namelist())
        except Exception:
            existing = set()
        total = sum(1 for _ in valid_paths)
        with zipfile.ZipFile(arc_path, "a", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            for idx, p in enumerate(valid_paths, 1):
                items = _iter_source_files([p])
                for real, rel_arc in items:
                    arc = rel_arc
                    if arc in existing:
                        continue
                    existing.add(arc)
                    st = real.stat()
                    mtime = datetime.fromtimestamp(st.st_mtime).timetuple()[:6]
                    if arc.endswith("/") and real.is_dir():
                        zinfo = zipfile.ZipInfo(arc, date_time=mtime)
                        zinfo.external_attr = (0o40755 << 16) | 0x10
                        zinfo.compress_type = zipfile.ZIP_STORED
                        zinfo.flag_bits |= 0x800
                        zf.writestr(zinfo, b"")
                    else:
                        arc_name = arc.replace("\\", "/").rstrip("/")
                        zinfo = zipfile.ZipInfo(arc_name, date_time=mtime)
                        mode = 0o100755 if (st.st_mode & 0o111) else 0o100644
                        zinfo.external_attr = (mode << 16) | 0x20
                        zinfo.compress_type = zipfile.ZIP_DEFLATED
                        zinfo.flag_bits |= 0x800
                        with open(real, "rb") as fin:
                            with zf.open(zinfo, "w") as fout:
                                shutil.copyfileobj(fin, fout, 1024 * 64)
                if progress:
                    progress(idx, max(total, 1), p.name)
        return

    if fmt in ("tar", "tar.gz", "tar.bz2", "tar.xz"):
        with tempfile.TemporaryDirectory(prefix="vitre-archive-add-") as tmp:
            tmp_p = Path(tmp) / "content"
            tmp_p.mkdir()
            extract_archive(arc_path, tmp_p)
            for p in valid_paths:
                target = tmp_p / p.name
                j = 2
                while target.exists():
                    suffix_str = p.suffix if p.is_file() else ""
                    target = tmp_p / f"{p.stem} ({j}){suffix_str}"
                    j += 1
                if p.is_file():
                    shutil.copy2(p, target)
                else:
                    shutil.copytree(p, target)
            merged = [x for x in tmp_p.iterdir()]
            new_file = arc_path.with_name(arc_path.name + ".new")
            create_archive(new_file, merged, fmt=fmt, progress=progress)
            new_file.replace(arc_path)
        return

    raise ArchiveError(f"Adding files to {fmt} archives is not supported; please create a new ZIP or TAR.GZ archive.")


def delete_from_archive(
    archive: Path | str,
    member_names: Sequence[str],
    fmt: Optional[str] = None,
    password: Optional[str] = None,
    progress: Optional[ProgressCallback] = None,
) -> None:
    """Deletes specified member items from an existing archive."""
    arc_path = Path(archive)
    if fmt is None:
        fmt = detect_format(arc_path) or "zip"
    to_delete = set(member_names)

    if fmt == "zip":
        with tempfile.TemporaryDirectory(prefix="vitre-archive-del-") as tmp:
            tmp_arc = Path(tmp) / "repack.zip"
            with zipfile.ZipFile(arc_path, "r") as zin:
                with zipfile.ZipFile(tmp_arc, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zout:
                    infos = zin.infolist()
                    total = len(infos)
                    for idx, item in enumerate(infos, 1):
                        if item.filename in to_delete or any(item.filename.startswith(d.rstrip("/") + "/") for d in to_delete):
                            continue
                        buffer = zin.read(item.filename)
                        zout.writestr(item, buffer)
                        if progress:
                            progress(idx, total, item.filename)
            shutil.copy2(tmp_arc, arc_path)
        return

    if fmt in ("tar", "tar.gz", "tar.bz2", "tar.xz"):
        with tempfile.TemporaryDirectory(prefix="vitre-archive-del-") as tmp:
            tmp_p = Path(tmp) / "content"
            tmp_p.mkdir()
            extract_archive(arc_path, tmp_p)
            for d in to_delete:
                del_target = tmp_p / d
                if del_target.is_file():
                    del_target.unlink()
                elif del_target.is_dir():
                    shutil.rmtree(del_target)
            merged = [x for x in tmp_p.iterdir()]
            new_file = arc_path.with_name(arc_path.name + ".new")
            create_archive(new_file, merged, fmt=fmt, progress=progress)
            new_file.replace(arc_path)
        return

    raise ArchiveError(f"Deleting files from {fmt} archives is not supported.")


__all__ = [
    "ArchiveError",
    "ArchivePasswordError",
    "is_password_error",
    "is_archive_password_protected",
    "ProgressCallback",
    "list_archive",
    "extract_archive",
    "extract_entries",
    "extract_single_entry",
    "extract_here",
    "extract_to_folder",
    "create_archive",
    "compress_to",
    "add_to_archive",
    "delete_from_archive",
]
