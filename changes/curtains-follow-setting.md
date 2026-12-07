### Curtains close as set, also during Overnemen and after a restart

- Curtains that follow dark/light now also close (and open) while the room is
  in manual control (Overnemen). Manual control is about the lamps; only smoke
  still keeps the curtains as they are. Whether anyone is home never mattered
  and still doesn't.
- A change of dark/light (or the opening time) that fell while Home Assistant
  was restarting is caught up once it has started; the room's debug log shows
  "Curtains moved after the restart".
- Curtains opened by hand still stay open: RoomControl only moves them at the
  next change of dark/light.
