### Alarm clocks from a wall panel

- New action `roomcontrol.get_alarm_clocks`: a room's alarm clocks and what a clock can use there (light bundles, curtains, media players, music).
- New action `roomcontrol.save_alarm_clock`: change an alarm clock or add one, for example from an NSPanel.
- Fix: an open RoomControl page no longer puts back old settings of a room (such as an alarm clock) that were changed elsewhere since it was opened. The page now also shows such a change by itself.
- An alarm clock's switch has a new attribute `once`, and a clock now remembers the title of the music you choose.
