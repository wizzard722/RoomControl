### Unusual use and base-load alerts

- New general setting **Unusual use** (Afwijkend verbruik, under the energy settings): a message when the house or a device uses more than normal. Three checks, each on what RoomControl already measures:
  - **Base load at night**: the house between 03:00 and 05:00 is 3 nights in a row (adjustable) more than 50 W (adjustable) above the median of the four weeks before. The message lists the metered devices that use more at night since then, or says it is in the unassigned use.
  - **Devices at rest**: a metered device uses more when it is not running, every day for a week, at least 10 W (adjustable) and 50 % above what it learned.
  - **Unassigned use**: what the house uses beyond the rooms and the car is two full hours in a row more than 300 W (adjustable) above that hour's normal and above its 90th percentile; at most one message a day.
- No false alarms: a check only warns after at least 10 nights / days of history, warns once per episode (again only after use was normal), and devices can be muted one by one. Messages go where the device messages go (Home Assistant notification, phone, NSPanel) and show in the house debug log.
- The settings card shows the last nights against normal, each device's power at rest, and the last messages (WebSocket `roomcontrol/unusual`).
- Energy meter: base-load nights are kept 35 days (was 14) and the unassigned use is kept per hour.
