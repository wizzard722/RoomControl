### Energy: Phases tab

- New tab **Phases** on the Energy page (only with a 3-phase connection): a card per phase with its power and current against the main fuse, a 24-hour chart of today's use (stacked per group, the hour now outlined) and today's peak. Below it what runs on that phase: per room, per floor or every device, each with the watts now and the kWh today (top 3 + "N other …" that folds out), and "Not assigned" (the phase meter minus everything known). A balance card shows how today's use spread over the phases.
- Rooms without a phase get a notice with a button to the room.
- RoomControl now keeps the kWh per phase per hour (per device, the car and the rest) for the last 8 days; an air conditioner's share counts on its outdoor unit's phase, the car on the charger's phase. New WebSocket command `roomcontrol/energy_phases`.
