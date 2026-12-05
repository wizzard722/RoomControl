### Dashboard cards (part 1)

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
- The panel opens a room from a link: `/roomcontrol?room=<area id>`.
