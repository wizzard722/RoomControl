### Light bundles: periodic lamp check

- Every 5 minutes (and 30 seconds after a lamp is reachable again) RoomControl
  compares the lamps of the light bundles with what its rules want now: a
  running time slot after sunset, "Later thuis", the motion that switched
  them on, or the last "off". A lamp that missed a command (e.g. Zigbee
  briefly gone) or came back on by itself after a power cut is put back.
- A lamp switched on or off by hand (wall switch, another app or automation,
  the panel or RoomControl's own lights) is left as it is until RoomControl
  itself switches it again. This now also holds during a time slot after
  sunset: a bundle switched off by hand is no longer switched back on every
  minute.
- Both survive a restart of Home Assistant: lamps switched by hand stay
  left alone (a time slot running at startup doesn't switch them back on),
  and RoomControl's last command per lamp is remembered for the check.
- Left alone: lux control's lamps, alarm clocks, manual control, smoke,
  armed home, rooms with full control, lamps that changed less than a minute
  ago and brightness. A lamp that keeps refusing is tried at most 3 times an
  hour (shown in the room's Debug log).
