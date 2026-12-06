# ADR-0002: Quality scale – Bronze rules

- **Status:** Accepted
- **Date:** 2026-12-03
- **Part of:** [ADR-0001](0001-follow-home-assistant-quality-scale.md)

## Context

The baseline every integration should meet: set up from the UI, basic code standards, tests for setup, and enough documentation to get started. Source: [Integration quality scale rules](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules) (Home Assistant developer docs). The rules are summarised in our own words; the linked rule page is leading.

## Decision

RoomControl meets every Bronze rule that applies. New code must not break a Bronze rule; open items are fixed before new features in the same area.

## Rules

State on 2026-12-06 (version 4.3.0): 16 done · 0 partial · 0 todo · 4 exempt.

| Rule | What it asks | RoomControl | State |
| --- | --- | --- | --- |
| [`action-setup`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/action-setup) | Service actions are registered in `async_setup`, not per config entry. | `roomcontrol.announce` and `roomcontrol.nspanel_message` are registered in `async_setup` (`__init__.py`). | ✅ done |
| [`appropriate-polling`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/appropriate-polling) | A polling integration uses a sensible interval. | RoomControl does not poll: entities set `should_poll = False` and update on state changes and dispatcher signals; the few timers (`async_track_time_interval`) check every 30–60 s and only read Home Assistant states. | ✅ done |
| [`brands`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/brands) | The integration has branding assets. | `custom_components/roomcontrol/brand/` holds `icon.png` and `icon@2x.png`. | ✅ done |
| [`common-modules`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/common-modules) | Shared patterns (coordinator, base entity) live in common modules. | `entity.py` holds the shared base entities (`RoomControlEntity`, `RoomEntity` on a room's device, `GeneralEntity` on the General device) used by every platform; `data.py` holds the shared runtime data. Logic stays split per topic (`rooms.py`, `slots.py`, …). | ✅ done |
| [`config-flow-test-coverage`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/config-flow-test-coverage) | The config flow is fully tested. | `tests/ha/test_config_flow.py` (pytest with Home Assistant's test harness) covers the user step and the abort when already set up. | ✅ done |
| [`config-flow`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/config-flow) | The integration is set up from the UI; `data_description` explains fields; `ConfigEntry.data` / `options` are used correctly. | Set up via Settings → Devices & services. The flow has no fields, so no `data_description` is needed. All settings live in RoomControl's own store and are edited in the panel, not in `ConfigEntry.data`/`options`. | ✅ done |
| [`dependency-transparency`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/dependency-transparency) | Requirements are open source, published on PyPI and built in public CI. | `manifest.json` has no requirements. | ✅ done |
| [`docs-actions`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-actions) | The documentation describes the service actions. | README → Service actions describes both actions with their fields, response, errors and an example. | ✅ done |
| [`docs-triggers`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-triggers) | The documentation describes provided triggers. | RoomControl provides no device or integration triggers. | ➖ exempt |
| [`docs-conditions`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-conditions) | The documentation describes provided conditions. | RoomControl provides no conditions. | ➖ exempt |
| [`docs-high-level-description`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-high-level-description) | The documentation starts with a high-level description of the product. | README starts with what RoomControl is and does. | ✅ done |
| [`docs-installation-instructions`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-installation-instructions) | Step-by-step installation, with prerequisites. | README → Installation (HACS and manual) and Usage (areas and floors as prerequisite). | ✅ done |
| [`docs-removal-instructions`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-removal-instructions) | The documentation explains how to remove the integration. | README → Removal: delete the entry, remove it in HACS (or the folder), restart; where the stored settings are. | ✅ done |
| [`entity-event-setup`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/entity-event-setup) | Entities subscribe to events in `async_added_to_hass` and clean up on removal. | Entities subscribe in `async_added_to_hass` with `async_on_remove` / `async_will_remove_from_hass` (e.g. `switch.py`, `select.py`). | ✅ done |
| [`entity-unique-id`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/entity-unique-id) | Every entity has a unique ID. | All platforms set `_attr_unique_id` (`roomcontrol_<area>_…`). | ✅ done |
| [`has-entity-name`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/has-entity-name) | Entities use `has_entity_name = True`. | Every entity class sets `_attr_has_entity_name = True`; names are relative to the room or General device. | ✅ done |
| [`runtime-data`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/runtime-data) | Runtime data is stored in `ConfigEntry.runtime_data`. | `data.py`: one typed `RoomControlData` (TypedDict) under the typed key `DATA_KEY`, read through `rc_data(hass)`. The stored rooms and settings are loaded at domain level (`async_setup`: the panel and its WebSocket API); `async_setup_entry` makes the same object `entry.runtime_data` (typed `RoomControlConfigEntry`, used by every platform) and stores the entry's controllers in it; unloading removes them. | ✅ done |
| [`test-before-configure`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/test-before-configure) | The config flow tests the connection before creating the entry. | There is no device, account or connection: RoomControl works on Home Assistant's own areas and entities. | ➖ exempt |
| [`test-before-setup`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/test-before-setup) | Setup checks it can work and raises `ConfigEntryNotReady` / `ConfigEntryAuthFailed`. | Nothing external to reach; missing entities are handled per room at runtime. | ➖ exempt |
| [`unique-config-entry`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/unique-config-entry) | The same device or service cannot be set up twice. | `single_config_entry: true` in `manifest.json` and a fixed unique ID in the flow. | ✅ done |

## Consequences

- Reviews of new code check these rules.
- When a rule's state changes, update this table **and** `custom_components/roomcontrol/quality_scale.yaml` in the same commit.
- An exempt rule keeps its reason here and as a comment in `quality_scale.yaml`.
