### Air conditioner estimate no longer eaten by solar inverters

- Power sensors of solar inverters (e.g. an Envoy and its microinverters), home batteries, the grid meter and the Energy dashboard's grid, solar and battery sources are no longer picked up as a room's meter. They counted as use, so a room such as "Roof" showed kilowatts after dark, and an air conditioner estimated via its phase got 0 W because that use was already taken off the phase.
- A metered outdoor unit's meter no longer counts as a meter of the room it sits in as well; its power goes only to the rooms of its running indoor units.
- The outdoor unit settings now show how an estimate via the phase is made: the phase, minus the rooms on it (with their biggest parts), the car, metered outdoor units and the learned unknown use, and the whole house's limit when that is lower.
