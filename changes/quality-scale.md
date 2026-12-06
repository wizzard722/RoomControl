### Quality: Home Assistant Integration Quality Scale (towards Platinum)

- The actions `roomcontrol.announce` and `roomcontrol.nspanel_message` now fail with a clear, translated message for bad input (empty message, unknown area, unknown panel group, no speech service, no NSPanel) instead of doing nothing. Automations that call them with such input now stop with that error.
- Every platform sets `PARALLEL_UPDATES`.
- README: new sections Service actions and Removal.
- Tests: new pytest tests on Home Assistant's own test harness (`tests/ha`), next to the existing scripts; both run in CI.
- Code: shared base entities (`entity.py`) and one typed runtime data object (`data.py`, `entry.runtime_data`). The General device's name is now translated (English "General", Dutch "Generiek"); entity IDs stay the same.
- Entity names are translated (English and Dutch, after Home Assistant's language): e.g. "Alles dim" is "All dim" in English. Entity IDs do not change. Names you gave in the panel stay as they are.
- Entity icons come from `icons.json` (with state icons, e.g. curtains closed); the Lock all button is found by the dashboard cards through a new attribute `roomcontrol_lock_all`.
- New: **Repairs**. When a room uses a lamp, sensor, curtain, fan, lock or speaker that Home Assistant no longer has, or a heating schedule selector is gone, it shows under Settings → Repairs; it goes away by itself when fixed.
- Diagnostics (Download diagnostics) now also hold the rooms and settings, what each room sees and wants now, and the newest debug log lines, with names and codes redacted.
- Room curtains have device class Curtain; switches device class Switch.
- Fix: a new entity could get an ID without the room name (e.g. `fan.roomcontrol_ventilator`) when its platform started before the room's light.
- RoomControl's entities now go unavailable when all the entities they follow are unavailable (room light, light bundles, curtains, fan, locks, Lock all, lock options), and come back with them.
- README: new sections How RoomControl works, Use cases, Examples, Supported devices, Known limitations and Troubleshooting; the entities table is complete.
- Code: the whole integration now passes `mypy --strict`, and CI checks it on every change. Tests run under coverage.py in CI: 95.1% measured over both test sets, and CI fails below 95%, as the quality scale asks.
