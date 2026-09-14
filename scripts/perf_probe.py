#!/usr/bin/env python3
"""
Vitre performans ölçüm betiği (Faz 0 - tasarım değişikliği yok).

Kullanım:
    python3 scripts/perf_probe.py
    python3 scripts/perf_probe.py --json

Ne yapar (Qt/PySide6 gerektirmez):
  1. system_info.get_stats() soğuk/sıcak çağrı sürelerini ölçer
     (sıcak çağrı önbellek sonrası hızlı olmalı).
  2. audio/network/battery refresh sürelerini ölçer.
  3. bridge.poll() içindeki subprocess yoğunluğunu statik olarak raporlar.
  4. blur yoğunluk tablosunu ve çalışma-çözünürlüğü kapağını raporlar.

Çıktı, optimizasyon öncesi/sonrası karşılaştırma için kullanılır.
"""

import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _timed(fn, repeats=3):
    best = float("inf")
    last = None
    for _ in range(repeats):
        t0 = time.perf_counter()
        try:
            last = fn()
            ok = True
        except Exception as e:  # noqa: BLE001
            last = f"ERROR: {e}"
            ok = False
        dt = (time.perf_counter() - t0) * 1000.0
        best = min(best, dt)
        if not ok:
            break
    return best, last


def main():
    as_json = "--json" in sys.argv
    out = {"checks": {}}

    # 1. system_info.get_stats (soğuk + sıcak)
    try:
        from src.vitre_shell.services.system_info import system_info_service
        cold_ms, _ = _timed(system_info_service.get_stats, repeats=1)
        warm_ms, stats = _timed(system_info_service.get_stats, repeats=3)
        out["checks"]["system_info_cold_ms"] = round(cold_ms, 1)
        out["checks"]["system_info_warm_ms"] = round(warm_ms, 1)
        out["checks"]["system_info_cached"] = warm_ms < cold_ms * 0.7 or warm_ms < 25.0
    except Exception as e:  # noqa: BLE001
        out["checks"]["system_info_error"] = str(e)

    # 2. servis refresh süreleri
    for name, mod, cls_attr in (
        ("audio", "src.vitre_shell.services.audio", "audio_service"),
        ("network", "src.vitre_shell.services.network", "network_service"),
        ("battery", "src.vitre_shell.services.battery", "battery_service"),
    ):
        try:
            mod_o = __import__(mod, fromlist=[cls_attr])
            svc = getattr(mod_o, cls_attr)
            ms, _ = _timed(svc.refresh, repeats=2)
            out["checks"][f"{name}_refresh_ms"] = round(ms, 1)
        except Exception as e:  # noqa: BLE001
            out["checks"][f"{name}_refresh_error"] = str(e)

    # 3. bridge poll aralıkları (statik/provider raporu)
    try:
        import re
        bridge_src = (PROJECT_ROOT / "src" / "vitre_shell" / "bridge.py").read_text(encoding="utf-8")
        out["checks"]["bridge_fast_poll_ms"] = (
            int(m.group(1)) if (m := re.search(r"FAST_POLL_MS\s*=\s*(\d+)", bridge_src)) else None
        )
        out["checks"]["bridge_slow_poll_ms"] = (
            int(m.group(1)) if (m := re.search(r"SLOW_POLL_MS\s*=\s*(\d+)", bridge_src)) else None
        )
        out["checks"]["bridge_split_poll"] = (
            out["checks"]["bridge_fast_poll_ms"] is not None
            and out["checks"]["bridge_slow_poll_ms"] is not None
        )
    except Exception as e:  # noqa: BLE001
        out["checks"]["bridge_error"] = str(e)

    # 4. blur tablosu + çalışma çözünürlüğü kapağı (PySide6'sız, statik okuma)
    try:
        import re
        blur_src = (PROJECT_ROOT / "src" / "vitre_shell" / "core" / "blur.py").read_text(encoding="utf-8")
        m = re.search(r"BLUR_WORKING_MAX_DIM\s*=\s*(\d+)", blur_src)
        out["checks"]["blur_working_max_dim"] = int(m.group(1)) if m else None
        out["checks"]["blur_passes"] = {
            k: int(p) for k, p in re.findall(r'"(low|medium|high|very_high|ultra)"\s*:\s*\{\s*"passes"\s*:\s*(\d+)', blur_src)
        }
    except Exception as e:  # noqa: BLE001
        out["checks"]["blur_error"] = str(e)

    # 5. gürültü döşeme önbelleği var mı
    try:
        blur_src = (PROJECT_ROOT / "src" / "vitre_shell" / "core" / "blur.py").read_text(encoding="utf-8")
        out["checks"]["noise_tile_cache"] = "_tiled_noise_cache" in blur_src
        main_src = (PROJECT_ROOT / "src" / "vitre_shell" / "main.py").read_text(encoding="utf-8")
        out["checks"]["blur_debounce"] = "_blur_rebuild_timer" in main_src
        out["checks"]["snapshot_diff"] = "_last_panel_sig" in main_src and "_last_qs_sig" in main_src
        anim_src = (PROJECT_ROOT / "src" / "vitre_shell" / "qvitre" / "animation.py").read_text(encoding="utf-8")
        out["checks"]["anim_low_end"] = "low_end_mode" in anim_src
        svg_src = (PROJECT_ROOT / "src" / "vitre_shell" / "qvitre" / "svgicons.py").read_text(encoding="utf-8")
        out["checks"]["icon_cache"] = "_pixmap_cache" in svg_src
        widgets_src = (PROJECT_ROOT / "src" / "vitre_shell" / "widgets.py").read_text(encoding="utf-8")
        out["checks"]["widget_state_guards"] = widgets_src.count("_last_state_sig") >= 4
    except Exception as e:  # noqa: BLE001
        out["checks"]["static_error"] = str(e)

    if as_json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0

    print("=" * 60)
    print("  Vitre Performans Ölçümü (Faz 0)")
    print("=" * 60)
    for k, v in out["checks"].items():
        print(f"  {k:<28}: {v}")
    print("-" * 60)
    ok = out["checks"].get("system_info_cached") and out["checks"].get("bridge_split_poll") \
        and out["checks"].get("noise_tile_cache") and out["checks"].get("blur_debounce")
    print("  Faz0 aktif:", "EVET" if ok else "HAYIR (henüz optimize edilmedi)")
    ok1 = out["checks"].get("icon_cache") and out["checks"].get("anim_low_end") \
        and out["checks"].get("snapshot_diff") and out["checks"].get("widget_state_guards")
    print("  Faz1 aktif:", "EVET" if ok1 else "HAYIR")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
