# ADR-0005: Quality scale – Platinum rules

- **Status:** Accepted
- **Date:** 2026-12-03
- **Part of:** [ADR-0001](0001-follow-home-assistant-quality-scale.md)

## Context

Technical excellence: async dependencies, injected web sessions and strict typing. Source: [Integration quality scale rules](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules) (Home Assistant developer docs). The rules are summarised in our own words; the linked rule page is leading.

## Decision

Platinum is not a target. New modules get full type hints so strict typing stays possible.

## Rules

State on 2026-12-03 (version 4.0.7): 0 done · 0 partial · 1 todo · 2 exempt.

| Rule | What it asks | RoomControl | State |
| --- | --- | --- | --- |
| [`async-dependency`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/async-dependency) | The library used is async. | No external library. | ➖ exempt |
| [`inject-websession`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/inject-websession) | The library accepts Home Assistant's web session. | No external library and no own HTTP calls. | ➖ exempt |
| [`strict-typing`](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/strict-typing) | The code is fully typed and checked with mypy strict. | Python files use type hints, but there is no mypy configuration and the code is not checked strictly. **Next:** Add mypy (strict) for new and changed modules first. | ❌ todo |

## Consequences

- Reviews of new code check these rules.
- When a rule's state changes, update this table **and** `custom_components/roomcontrol/quality_scale.yaml` in the same commit.
- An exempt rule keeps its reason here and as a comment in `quality_scale.yaml`.
