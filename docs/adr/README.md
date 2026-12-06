# Architecture Decision Records

Decisions about how RoomControl is built. Each ADR has a status, the context, the decision and its consequences.

| ADR | Title | Status |
| --- | --- | --- |
| [0001](0001-follow-home-assistant-quality-scale.md) | Follow the Home Assistant Integration Quality Scale | Accepted |
| [0002](0002-quality-scale-bronze.md) | Quality scale – Bronze rules | Accepted |
| [0003](0003-quality-scale-silver.md) | Quality scale – Silver rules | Accepted |
| [0004](0004-quality-scale-gold.md) | Quality scale – Gold rules | Accepted |
| [0005](0005-quality-scale-platinum.md) | Quality scale – Platinum rules | Accepted |

## Quality scale at a glance

State on 2026-12-06 (version 4.3.0), 54 rules: 41 done · 0 partial · 1 todo · 12 exempt.

| Tier | Done | Partial | Todo | Exempt |
| --- | --- | --- | --- | --- |
| Bronze | 16 | 0 | 0 | 4 |
| Silver | 6 | 0 | 1 | 3 |
| Gold | 18 | 0 | 0 | 3 |
| Platinum | 1 | 0 | 0 | 2 |

Open items (partial or todo), per tier:

- **Bronze:** `common-modules`, `config-flow-test-coverage`, `docs-actions`, `docs-removal-instructions`, `runtime-data`
- **Silver:** `action-exceptions`, `docs-configuration-parameters`, `entity-unavailable`, `parallel-updates`, `test-coverage`
- **Gold:** `diagnostics`, `docs-data-update`, `docs-examples`, `docs-known-limitations`, `docs-supported-devices`, `docs-supported-functions`, `docs-troubleshooting`, `docs-use-cases`, `entity-category`, `entity-device-class`, `entity-disabled-by-default`, `entity-translations`, `exception-translations`, `icon-translations`, `repair-issues`
- **Platinum:** `strict-typing`

## Writing a new ADR

Copy the layout of an existing one: `NNNN-short-title.md`, with **Status** (Proposed, Accepted, Superseded by …), **Date**, then Context, Decision and Consequences. Add it to the table above.
