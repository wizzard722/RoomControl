### Screens: follow the sun on their own window

- New room card **Screens** (room settings): add zip screens, venetian blinds, awnings or roller shutters (the type is suggested from Home Assistant), the direction each window faces and how far it goes down. A screen is never also a curtain.
- **Automatic on the sun**: a screen goes down when the sun is on its window (azimuth within 75°, at least 12° high) and it is sunny, and when the room threatens to get too warm (the room's RoomMind thermostat: target + 1 °C, or warming fast; while RoomMind heats they stay up), when the TV is on with a low sun (asked first on the phones of who is home and on the TV, Yes / No), or always with bright sun (each on/off). Up again when the sun is gone; waits 10 min before down and 20 min before up.
- **Weather from an integration you already have** (General settings › Sun shading): KNMI or Buienradar solar irradiance (W/m²), OpenWeatherMap / Met.no cloud coverage, or a light sensor outside; the first source with a fresh value counts.
- **By hand goes first**: a screen moved by remote, wall switch, Home Assistant or the panel stays until the sun has really set (kept over a restart); "Automatic again" ends it earlier.
- **Wind goes first of all**: wind or gusts above the type's limit (zip 50, venetian 40, awning 30, shutter 70 km/h) raise every screen, also one set by hand, until it has been calm for 20 min.
- **Dark**: closed from sunset, up again at sunrise or a set time (awnings go in).
- Room Overview: a Screens card with Up / Stop / Down, why each screen is where it is, the TV question, "Automatic again" and when the sun is on each window today. Every move with its reason is in "What happened" and the debug log.
