# ADR-0003: Quality scale – Silver rules

- **Status:** Accepted
- **Date:** 2026-12-03
- **Part of:** [ADR-0001](0001-follow-home-assistant-quality-scale.md)

## Context

Reliability: errors are handled, entities go unavailable when their source does, the entry can be unloaded, and the code is well tested. Source: [Integration quality scale rules](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules) (Home Assistant developer docs). The rules are summarised in our own words; the linked rule page is leading.

## Decision

Silver is RoomControl's target tier (see ADR-0001). New code follows these rules; open items are planned.

## Rules

State on 2026-12-03 (version 4.0.7): 3 done · 4 partial · 1 todo · 2 exempt.

| Rule | What it asks | RoomControl | State |
| --- | --- | --- | --- |
| [`action-exceptions`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/action-exceptions) | Service actions raise `HomeAssistantError` / `ServiceValidationError` on failure. | `roomcontrol.announce` raises `ServiceValidationError` for an empty message, an unknown area or no speech service; `roomcontrol.nspanel_message` for an unknown group or no NSPanel, and `HomeAssistantError` when no panel could show it. Tested in `tests/ha/test_services.py`. | ✅ done |
| [`config-entry-unloading`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/config-entry-unloading) | The config entry can be unloaded. | `async_unload_entry` unloads all platforms and stops the controllers. | ✅ done |
| [`docs-configuration-parameters`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-configuration-parameters) | The documentation describes all configuration options. | RoomControl has no options flow (the config entry has no options); everything is set in the panel. The rule only applies to integrations with an options flow. README → The panel and Features describe the settings anyway. | ➖ exempt |
| [`docs-installation-parameters`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/docs-installation-parameters) | The documentation describes all installation parameters. | Installation asks for nothing; README says so implicitly. | ✅ done |
| [`entity-unavailable`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/entity-unavailable) | Entities are unavailable when their data cannot be fetched. | Every entity that follows other entities goes unavailable when all of them are (`entity.any_available`): room light and light bundles, curtains and their status sensors, fan, locks, the Lock all button and lock options; Schemakeuze when its helper is gone, the Car charging sensor without a car, the estimated meters without a value. Tested in `tests/ha/test_unavailable.py`. | ✅ done |
| [`integration-owner`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/integration-owner) | The integration has a code owner. | `codeowners: ["@wizzard722"]`. | ✅ done |
| [`log-when-unavailable`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/log-when-unavailable) | Log once when a device/service goes unavailable and once when it is back. | RoomControl has no connection of its own; it reacts to other entities, which their integrations log. | ➖ exempt |
| [`parallel-updates`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/parallel-updates) | Platforms set `PARALLEL_UPDATES`. | Every platform sets `PARALLEL_UPDATES = 0`: RoomControl does not poll and its actions go through other integrations, which limit their own calls. | ✅ done |
| [`reauthentication-flow`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/reauthentication-flow) | Re-authentication is possible from the UI. | RoomControl has no credentials. | ➖ exempt |
| [`test-coverage`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/test-coverage) | Above 95 % test coverage for all modules. | `tests/run_all.py` runs 117 behaviour scripts on a bare `HomeAssistant`, but coverage is not measured and the scripts are not pytest tests. **Next:** Measure coverage (coverage.py over run_all.py) before setting a target. | 🟡 partial |

## Consequences

- Reviews of new code check these rules.
- When a rule's state changes, update this table **and** `custom_components/roomcontrol/quality_scale.yaml` in the same commit.
- An exempt rule keeps its reason here and as a comment in `quality_scale.yaml`.
