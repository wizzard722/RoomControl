### Energy: a meter device per air conditioner and car charger without a meter

- Every air conditioner (indoor unit of an outdoor unit) and the car charger that has **no meter of its own** now gets its own device under Settings → Devices & services → RoomControl, with two sensors: **Power** (W) and **Energy** (kWh). They show RoomControl's existing estimate (the indoor unit's share of its outdoor unit, the car's charging power), so they can be used in Home Assistant's Energy dashboard → Individual devices.
- No device when there is a real meter: an indoor unit with a power sensor on its own device, or the only indoor unit on a metered outdoor unit. A device leaves again when its air conditioner gets a meter or is removed from the settings.
- The device is placed in the room of the air conditioner / the charger, keeps its identity when the climate or the car is renamed, and follows a changed car name.
- The kWh are kept with the other energy totals and the sensor restores its last value, so a restart never makes a total go back or count twice.
- No double counting in RoomControl itself: these sensors (and the room energy sensors) are never picked up as an extra meter of a room, also not when added by hand.
- Diagnostics (download from the integration page) now include the energy settings and the estimated meters.
