# Arvit session config (F1 MVP)

The Arvit compositor itself is configured via command-line flags and
environment variables — there is no `rc.xml` equivalent in the MVP:

| Source | Key | Effect |
| :--- | :--- | :--- |
| Flag | `arvit -s <cmd>` | Startup command (`vitre-session` passes its autostart hook) |
| Env | `ARVIT_SCALE` | Output scale 1.0–3.0 (default 1.0) |
| Env | `XKB_DEFAULT_LAYOUT` | Keyboard layout (default `us`; e.g. `tr`) |
| Env | `XKB_DEFAULT_VARIANT/OPTIONS` | Passed through to xkbcommon |
| Env | `WLR_*` | Standard wlroots backend toggles (e.g. `WLR_NO_HARDWARE_CURSORS=1`) |
| Env | `VITRE_ANIMATIONS` | Consumed by the Vitre shell (`full` / `minimal`) |

Future phases (F2+) will add an `arvit.conf` for outputs, key policy and
effects. See `arvit/README.md` and `docs/COMPOSITOR.md`.
