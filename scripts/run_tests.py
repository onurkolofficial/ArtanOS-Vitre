#!/usr/bin/env python3
"""
Artan Linux - Memory-Optimized Fast Test Runner
Discovers and runs unit tests with memory reclamation (QPixmapCache clearing
and generational garbage collection) between suites to prevent memory bloat.
"""

import sys
import os
import gc
import time
import unittest
from pathlib import Path

# Force UTF-8 on Windows CLI
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def flush_memory():
    """Flushes Qt C++ pixmap cache, resets i18n state, and forces Python garbage collection."""
    try:
        from PySide6.QtGui import QPixmapCache
        QPixmapCache.clear()
    except Exception:
        pass
    try:
        from src.vitre_shell.i18n import set_language
        set_language("en")
    except Exception:
        pass
    gc.collect()


def main():
    test_dir = PROJECT_ROOT / "tests"
    test_files = sorted([f.stem for f in test_dir.glob("test_*.py")])

    print("=" * 68)
    print(f"  🚀 Artan Linux Test Runner — {len(test_files)} Test Modülü Keşfedildi")
    print("=" * 68)

    loader = unittest.TestLoader()
    total_tests = 0
    total_failures = 0
    total_errors = 0
    start_total_time = time.time()
    failed_modules = []

    for idx, mod_name in enumerate(test_files, start=1):
        full_mod = f"tests.{mod_name}"
        t0 = time.time()
        try:
            suite = loader.loadTestsFromName(full_mod)
            test_count = suite.countTestCases()
            if test_count == 0:
                continue

            # Run with suppressed per-test noise unless error
            runner = unittest.TextTestRunner(verbosity=0)
            result = runner.run(suite)
            dt = time.time() - t0

            total_tests += result.testsRun
            fails = len(result.failures)
            errs = len(result.errors)
            total_failures += fails
            total_errors += errs

            status = "✅ PASS"
            if fails > 0 or errs > 0:
                status = f"❌ FAIL ({fails} fail, {errs} err)"
                failed_modules.append(full_mod)

            print(f"  [{idx:02d}/{len(test_files):02d}] {mod_name:<42} {test_count:>3} test  {dt:>5.2f}s  {status}")

            if fails > 0 or errs > 0:
                for f in result.failures:
                    print(f"      [FAILURE] {f[0]}: {f[1].splitlines()[-1] if f[1] else ''}")
                for e in result.errors:
                    print(f"      [ERROR] {e[0]}: {e[1].splitlines()[-1] if e[1] else ''}")

        except Exception as exc:
            total_errors += 1
            failed_modules.append(full_mod)
            print(f"  [{idx:02d}/{len(test_files):02d}] {mod_name:<42} ERROR: {exc}")

        # Reclaim memory after each test module
        flush_memory()

    total_duration = time.time() - start_total_time
    print("=" * 68)
    print(f"  Toplam: {total_tests} test koşturuldu | Süre: {total_duration:.1f} saniye")
    if total_failures == 0 and total_errors == 0:
        print(f"  🎉 SONUÇ: %100 BAŞARILI — Tüm testler hatasız tamamlandı!")
        print("=" * 68)
        sys.exit(0)
    else:
        print(f"  ⚠️ SONUÇ: {total_failures} başarısız, {total_errors} hata tespit edildi.")
        print(f"  Hatalı modüller: {', '.join(failed_modules)}")
        print("=" * 68)
        sys.exit(1)


if __name__ == "__main__":
    main()
