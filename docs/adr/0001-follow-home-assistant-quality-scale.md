# ADR-0001: Follow the Home Assistant Integration Quality Scale

- **Status:** Accepted
- **Date:** 2026-12-03

## Context

Home Assistant grades integrations with the [Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/): 54 rules in four tiers (Bronze, Silver, Gold, Platinum). A tier is reached when all its rules **and** the rules of the tiers below are met (or exempt with a reason). The rules describe how a good integration behaves for users (UI setup, devices, translations, unavailable entities, documentation) and for developers (tests, typing, clean setup and unload).

RoomControl is a custom (HACS) integration, so it is not graded by Home Assistant. Following the same rules still makes it more reliable, easier to understand and closer to what users expect from any integration.

RoomControl is special in a few ways that make some rules not apply: it has no device, account or connection of its own (it works on Home Assistant's areas and entities), no external library, and its settings are edited in its own panel rather than in the config entry.

## Decision

1. RoomControl follows the Integration Quality Scale.
2. **Target tier: Platinum** (changed from Silver on 2026-12-06, at the owner's request). All 54 rules are done or exempt with a reason (`test-coverage` was the last one: 95.1% measured over both test sets, CI fails below 95%). Reaching a tier needs the tiers below it too.
3. The rules and RoomControl's state per rule are recorded per tier:
   - [ADR-0002 Bronze](0002-quality-scale-bronze.md)
   - [ADR-0003 Silver](0003-quality-scale-silver.md)
   - [ADR-0004 Gold](0004-quality-scale-gold.md)
   - [ADR-0005 Platinum](0005-quality-scale-platinum.md)
4. The same state is kept machine-readable in `custom_components/roomcontrol/quality_scale.yaml` (Home Assistant's format: `done`, `todo`, or `exempt` with a comment). The ADRs and the YAML file change together.
5. A rule that does not apply is marked **exempt** with the reason; it is not silently skipped.
6. The rules are summarised in our own words with a link to the official rule page; the official page is leading when they differ.

## Consequences

- New code (entities, platforms, services, panel features that add entities) follows the rules of the target tier from the start, and Gold rules where listed above.
- Open items are planned as normal work, each with an analysis and a proposal first (working agreement in `CLAUDE.md`).
- When Home Assistant changes the rules, these ADRs are updated; the date and version in each tier ADR show what the state is based on.
