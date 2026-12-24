### More for wall panels and dashboards

- New per room: switch **Take over** (attribute `until`) and sensor **Upcoming** (what RoomControl does next, with the list in `items`).
- New for the house: sensors **Departure check** (what is still on or open) and **Energy now** (house, grid and sun in W, price, cheapest 2 hours, today), and buttons **Departure check all off** and **All safe** (after smoke).
- The room's light has the attributes `climate_entity` (thermostat) and `climate_entities` (thermostat and air conditioners).
- Fixed: a room's **Dim** switch could stay unavailable after a restart until something was saved in the panel.
- **All safe** replaces the smoke message on the NSPanels with a short "All safe".
- On NSPanels with the notify action the smoke message stays until it is closed or **All safe**, and has an **All safe** button (handled by NSPanel Control).
