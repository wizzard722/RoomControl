### Room overview: dim a light bundle by dragging its tile

- Tap a light bundle tile to switch it on or off, as before. Press and hold
  it (350 ms), then slide left or right to dim it from 0 to 100%. The tile
  fills from left to right in the light's colour (amber, or the colour of a
  colour lamp) up to its level; while dragging, a large percentage shows
  top right. Dragging to 0% switches the bundle off.
- Dragging starts from the current level (a whole tile width is 100%), and
  only vertical swipes scroll the page.
- Keyboard: Enter or Space switches, arrow keys dim by 10% (Shift: 1%),
  Home switches off, End is 100%.
- A dragged level counts as set by hand: it wins over a fixed level and a
  running Dim, lux control pauses for it, and RoomControl takes over again
  after 30 minutes, when the bundle goes off, or with "Back to automatic
  brightness". Starting Dim again dims it as usual.
- New websocket command `roomcontrol/bundle_level`.
