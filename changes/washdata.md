### WashData: washing machine, dryer and dishwasher status

RoomControl now reads [WashData](https://github.com/3dg1luk43/ha_washdata) (`ha_washdata`) when it is installed. It needs no setup: a WashData device is linked to the RoomControl switch or meter with the same power sensor.

- **Home page**: a room tile shows each WashData device that is busy or waiting, with the program, minutes left, when it is done and a progress bar ("Eco 50 · 35 min left · done 18:43"), "loaded, starts later" for a delayed start and "done, still to unload".
- **Planning**: a "task" device (dishwasher, washing machine) is planned with the program's real duration and kWh (median of the last runs WashData reported, else its last-cycle sensors), and its summary shows the WashData status. A device WashData follows is proposed as a "task".
- **Never cut off a running program**: Planning keeps the plug on after its stretch while WashData says a program is still running, and an energy rule that wants the plug off loses to the new safety reason "a program is running".
- **One "done" message**: RoomControl no longer sends its own "done" message for a WashData device. When WashData has no finish notification of its own, RoomControl sends it at WashData's end of the program, with the program name, kWh and cost.
- **What happened**: program started / done (with the program name) in the room and the house debug log.
- RoomControl only reads WashData; it does not pause or resume programs.
