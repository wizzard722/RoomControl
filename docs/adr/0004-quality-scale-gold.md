# ADR-0004: Quality scale – Gold rules

- **Status:** Accepted
- **Date:** 2026-12-03
- **Part of:** [ADR-0001](0001-follow-home-assistant-quality-scale.md)

## Context

The best user experience: devices, translations, diagnostics, repair issues, complete documentation. Source: [Integration quality scale rules](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules) (Home Assistant developer docs). The rules are summarised in our own words; the linked rule page is leading.

## Decision

Gold rules are adopted where they fit RoomControl (translations, icons, diagnostics, repair issues, documentation). New entities follow them from the start.

## Rules

State on 2026-12-06 (version 4.3.0): 18 done · 0 partial · 0 todo · 3 exempt.

| Rule | What it asks | RoomControl | State |
| --- | --- | --- | --- |
| [`devices`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/devices) | The integration creates devices. | One device per room (identifier = area id) and a General device; sub-devices per light bundle / curtain group. | ✅ done |
| [`diagnostics`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/diagnostics) | The integration implements diagnostics. | `diagnostics.py`: version, the rooms and settings, what every room's light sees and wants now, the newest lines of each room's and the house's debug log, which controllers run, the energy status and the estimated meters. Names, texts, codes and people are redacted. Tested in `tests/ha/test_diagnostics.py`. | ✅ done |
| [`discovery-update-info`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/discovery-update-info) | Discovery info updates network data. | No discovery. | ➖ exempt |
| [`discovery`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/discovery) | Devices can be discovered. | RoomControl is a helper over areas; nothing to discover. | ➖ exempt |
| [`docs-data-update`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-data-update) | The documentation describes how data is updated. | README → How RoomControl works: event-driven, a time check every 30–60 s, changes in the panel apply at once, what is learned is stored. | ✅ done |
| [`docs-examples`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-examples) | The documentation gives automation examples. | README → Examples: four automations/scripts (announce, All dim, schedule choice, vacation and NSPanel message). | ✅ done |
| [`docs-known-limitations`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-known-limitations) | The documentation lists known limitations. | README → Known limitations. | ✅ done |
| [`docs-supported-devices`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-supported-devices) | The documentation lists supported / unsupported devices. | README → Supported devices: the entity types RoomControl works with and the integrations it is used with. | ✅ done |
| [`docs-supported-functions`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-supported-functions) | The documentation describes the functionality, entities and platforms. | README → Features, and Entities RoomControl creates (every platform and entity, per room and General device). | ✅ done |
| [`docs-troubleshooting`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-troubleshooting) | The documentation gives troubleshooting help. | README → Troubleshooting: Debug tabs, Repairs, unavailable entities, failing actions, diagnostics. | ✅ done |
| [`docs-use-cases`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-use-cases) | The documentation shows use cases. | README → Use cases: six complete situations. | ✅ done |
| [`dynamic-devices`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/dynamic-devices) | Devices added later get entities automatically. | New areas and rooms get their devices and entities on `SIGNAL_CONFIG_UPDATED` without a reload. | ✅ done |
| [`entity-category`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/entity-category) | Entities have the right `EntityCategory`. | Reviewed: room and alarm-clock options (Dim, Omroepen, alarm clocks, lock options) are `EntityCategory.CONFIG`; the controls and sensors people use day to day (room light, bundles, curtains, fan, locks, Vacation, Leave, All dim, Later home, energy) have no category. | ✅ done |
| [`entity-device-class`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/entity-device-class) | Entities use device classes where possible. | Reviewed: sensors and binary sensors set device classes (energy, power, enum, opening, motion); room covers are `CoverDeviceClass.CURTAIN`, switches `SwitchDeviceClass.SWITCH`. Buttons, locks, fans, selects and notify have no fitting device class. | ✅ done |
| [`entity-disabled-by-default`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/entity-disabled-by-default) | Less used or noisy entities are disabled by default. | Reviewed: no RoomControl entity is noisy or rarely used; the panel and the dashboard cards read every entity (room light and bundles, covers, motion, energy and meter sensors), so all stay enabled. | ✅ done |
| [`entity-translations`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/entity-translations) | Entity names are translated (`translation_key`). | Every entity has a `translation_key` with en/nl names in `strings.json` (placeholders for the person, alarm clock, lock and group number); names the user gives in the panel (light bundles, curtain groups, fan) win over the translated default. The General device's name is translated too. Entity IDs keep the Dutch names they always had (`_rc_id_name`), whatever Home Assistant's language. Tested in `tests/ha/test_names.py`. | ✅ done |
| [`exception-translations`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/exception-translations) | Exception messages are translatable. | Every exception uses `translation_domain` / `translation_key` with en/nl texts under `exceptions` in `strings.json`. | ✅ done |
| [`icon-translations`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/icon-translations) | Icons come from `icons.json`. | `icons.json` holds every entity icon by translation key, with state icons (curtains closed, motion, alarm clock off) and a range for Car charging, plus the service icons. No entity sets `icon` in Python any more. | ✅ done |
| [`reconfiguration-flow`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/reconfiguration-flow) | A reconfigure flow lets the user change setup values. | The config entry holds no values; everything is changed in the panel. | ➖ exempt |
| [`repair-issues`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/repair-issues) | Repair issues ask for user action when needed. | `repairs.py`: a repair issue per room for entities it uses that Home Assistant no longer has, and one for missing heating schedule selectors; checked after start, after each change in the panel and every 15 minutes, removed when fixed or when the entry is deleted. Tested in `tests/ha/test_repairs.py`. | ✅ done |
| [`stale-devices`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/stale-devices) | Devices that no longer exist are removed. | Devices of areas that are gone, and empty sub-devices, are removed from the entry (`light.py`, `_sync_rooms`). | ✅ done |

## Consequences

- Reviews of new code check these rules.
- When a rule's state changes, update this table **and** `custom_components/roomcontrol/quality_scale.yaml` in the same commit.
- An exempt rule keeps its reason here and as a comment in `quality_scale.yaml`.
