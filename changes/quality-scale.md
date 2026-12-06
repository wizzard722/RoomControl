### Quality: Home Assistant Integration Quality Scale (towards Platinum)

- The actions `roomcontrol.announce` and `roomcontrol.nspanel_message` now fail with a clear, translated message for bad input (empty message, unknown area, unknown panel group, no speech service, no NSPanel) instead of doing nothing. Automations that call them with such input now stop with that error.
- Every platform sets `PARALLEL_UPDATES`.
- README: new sections Service actions and Removal.
- Tests: new pytest tests on Home Assistant's own test harness (`tests/ha`), next to the existing scripts; both run in CI.
- Code: shared base entities (`entity.py`) and one typed runtime data object (`data.py`, `entry.runtime_data`). The General device's name is now translated (English "General", Dutch "Generiek"); entity IDs stay the same.
