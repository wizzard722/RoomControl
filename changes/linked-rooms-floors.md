### Linked rooms across floors: one floor up or down

- Motion in a linked room now spreads like on a staircase: only to linked rooms on the same floor and on the floor directly above or below. With a ground floor, 1st and 2nd floor room linked, motion on the ground floor switches the 1st floor on (not the 2nd), motion on the 1st floor switches both, motion on the 2nd floor only the 1st. Nothing chains on: a room switched on by its neighbour does not pass it further.
- "Directly above or below" counts the floors of the linked rooms (Home Assistant area floors, ordered by level); rooms without a floor, and groups on one floor, work as before (the whole group).
- The grace period works the same way: a room stays on while the sensors that count for it see motion. Each room keeps its own grace period, lux control and time slots.
- Room settings → Motion → Linked rooms explains this and lists the linked rooms that are more than one floor away. New room attribute `motion_rooms`.
