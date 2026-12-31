### Heating: switch Holiday schedule

- New switch **Holiday schedule** (Dutch: *Feestdagschema*) on the General device, for automations and dashboards. Switch it off and the heating treats a holiday as an ordinary day: the house and rooms with their own schedule use the schedule for *Disarmed*. Switch it on and the holiday schedule applies again. Both take effect right away.
- It is on by default, so nothing changes until you switch it off, and it keeps its state when Home Assistant restarts.
- **NSPanels**: under Settings → NSPanels you choose per panel whether it shows the holiday messages of NSPanel Control. Every panel is on, also one you add later. The switch has the attribute `nspanels` with the device ids of the panels that are on (an empty list: none), for automations.
