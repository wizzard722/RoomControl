# ADR-0005: Quality scale – Platinum rules

- **Status:** Accepted
- **Date:** 2026-12-03
- **Part of:** [ADR-0001](0001-follow-home-assistant-quality-scale.md)

## Context

Technical excellence: async dependencies, injected web sessions and strict typing. Source: [Integration quality scale rules](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules) (Home Assistant developer docs). The rules are summarised in our own words; the linked rule page is leading.

## Decision

Platinum is RoomControl's target tier (see ADR-0001). The whole integration passes `mypy --strict` (configuration in `pyproject.toml`); CI runs it on every change, so new code must be fully typed. The two dependency rules are exempt: RoomControl has no external library and makes no HTTP calls.

## Rules

State on 2026-12-06 (version 4.3.0): 1 done · 0 partial · 0 todo · 2 exempt.

| Rule | What it asks | RoomControl | State |
| --- | --- | --- | --- |
| [`async-dependency`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/async-dependency) | The library used is async. | No external library. | ➖ exempt |
| [`inject-websession`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/inject-websession) | The library accepts Home Assistant's web session. | No external library and no own HTTP calls. | ➖ exempt |
| [`strict-typing`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/strict-typing) | The code is fully typed and checked with mypy strict. | mypy --strict is clean over the whole integration (pyproject.toml; CI runs it). Typed runtime data, typed events and base entities. | ✅ done |

## Consequences

- Reviews of new code check these rules.
- When a rule's state changes, update this table **and** `custom_components/roomcontrol/quality_scale.yaml` in the same commit.
- An exempt rule keeps its reason here and as a comment in `quality_scale.yaml`.
