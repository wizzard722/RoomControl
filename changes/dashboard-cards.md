### Dashboard cards

- RoomControl now has its own cards for Home Assistant dashboards, loaded by
  the integration itself (no resource to add). Edit a dashboard, **Add card**,
  search for **RoomControl**. Every card has a visual editor and follows the
  theme (light and dark) and language (English, Dutch).
- **Light bundle** (`custom:roomcontrol-bundle-card`): one light bundle as a
  tile; tap to switch, hold and slide to dim (same as the room overview),
  arrow keys dim too.
- **Room** (`custom:roomcontrol-room-card`): status, lux and temperature,
  light bundles as small tiles, and Dim · Take over · All off.
- **Light bundles** (`custom:roomcontrol-bundles-card`): all light bundles of
  the house or chosen rooms, per room.
- **Quick buttons** (`custom:roomcontrol-actions-card`): All dim, Vacation,
  Leave, Home later, Lock all, All off (tap twice) and your own buttons.
- **Status row** (`custom:roomcontrol-chips-card`): rooms with light, motion,
  who is home, All dim, vacation or leave, alarm.
- **Energy now** (`custom:roomcontrol-energy-flow-card`): sun, house, grid
  and car now, the biggest users, and the current per phase against the main
  fuse.
- **Energy today** (`custom:roomcontrol-energy-today-card`): cost, kWh,
  share from the sun, returned, compared with yesterday, use per hour.
- **Solar panels** (`custom:roomcontrol-solar-card`): now and today, made and
  expected per hour, the next 24 hours.
- **Electricity price** (`custom:roomcontrol-price-card`): price per hour for
  the next 24 hours, the cheapest blocks and the dearest block.
- **Car charging** (`custom:roomcontrol-ev-card`): charging and how fast,
  battery level, full at, this session's kWh and cost, planned charging.
- **Costs this month** (`custom:roomcontrol-cost-card`): so far, forecast,
  advance payment, electricity, gas and fixed costs.
- **Use per room** (`custom:roomcontrol-usage-card`): kWh or € per room for
  today, this week or this month.
- **When do you use power?** (`custom:roomcontrol-heatmap-card`): average use
  per weekday and hour over the last 4 weeks.
- **Energy rules** (`custom:roomcontrol-rules-card`): each rule's state and
  why, and current advice.
- **Air conditioning** (`custom:roomcontrol-climate-card`): mode, temperature,
  power share and on/off per air conditioner.
- **Who is home** (`custom:roomcontrol-presence-card`): every person, home
  or away, distance and since when, with the Later home switch.
- **Alarm** (`custom:roomcontrol-alarm-card`): state, since when, what comes
  next, and buttons to switch it (Away asks for a second tap); also as a
  small tile.
- **Floor plan** (`custom:roomcontrol-floorplan-card`): the Layout with lit
  rooms, motion and open doors; tap to switch a room's light, hold to open it.
- **Log** (`custom:roomcontrol-log-card`): what the lights did and why, per
  room or for the whole house.
- **Attention points** (`custom:roomcontrol-attention-card`): smoke, alarm,
  window open with the air conditioner on, unreachable lamps, low batteries,
  phase nearly full; dismiss until tomorrow; hidden when empty.
- The energy cards share one request per kind, so several on a dashboard
  don't ask RoomControl several times.
- The panel opens a room from a link: `/roomcontrol?room=<area id>`, and the
  Energy page with `/roomcontrol?view=energy`.
