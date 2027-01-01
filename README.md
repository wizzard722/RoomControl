# RoomControl

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/docs/faq/custom_repositories)

RoomControl is a Home Assistant integration that runs your rooms for you: light, motion, curtains, fans, heating and air conditioning, alarm clocks, locks, the alarm panel, smoke detectors, the doorbell, robot vacuums and room switches. With energy management on, it also shows what the house uses and costs, plans the car and flexible devices on cheap or sunny hours and switches devices with your own energy rules. Everything is set up in one panel in the sidebar, without writing automations.

RoomControl works with the areas and floors you already have in Home Assistant. Every area gets its own RoomControl light and device, and all entities get a `roomcontrol_` entity ID, so they are easy to find and to put on any dashboard.

---

## Contents

- [Features](#features)
  - [Light](#light)
  - [Motion and presence](#motion-and-presence)
  - [Curtains](#curtains)
  - [Fan](#fan)
  - [Alarm clocks](#alarm-clocks)
  - [Safety: locks, alarm, smoke and doorbell](#safety-locks-alarm-smoke-and-doorbell)
  - [Vacuum](#vacuum)
  - [Media and announcements](#media-and-announcements)
  - [Smart options](#smart-options)
  - [Light ahead and prediction](#light-ahead-and-prediction)
  - [Heating and cooling](#heating-and-cooling)
  - [Presence, departure check and messages](#presence-departure-check-and-messages)
  - [House-wide modes](#house-wide-modes)
  - [Layout (floor plan)](#layout-floor-plan)
  - [Switches, power and devices](#switches-power-and-devices)
  - [Energy management](#energy-management)
  - [EV charging](#ev-charging)
  - [Overview and analysis](#overview-and-analysis)
- [Entities RoomControl creates](#entities-roomcontrol-creates)
- [The panel](#the-panel)
  - [Home page](#home-page)
- [Dashboard cards](#dashboard-cards)
- [How RoomControl works](#how-roomcontrol-works)
- [Use cases](#use-cases)
- [Examples](#examples)
- [Supported devices](#supported-devices)
- [Known limitations](#known-limitations)
- [Troubleshooting](#troubleshooting)
- [Service actions](#service-actions)
- [Installation](#installation)
- [Usage](#usage)
- [Removal](#removal)
- [Issues](#issues)

---

## Features

### Light

- **Light bundles.** Group the lamps of a room into light bundles (for example *Ceiling* and *Reading lamp*). Each bundle becomes a light in Home Assistant.
- **Time slots.** A bundle only switches on during its time slots. Each slot has:
  - days (Mon–Sun);
  - a start: a time, dusk or dark;
  - an end: a time or sunrise;
  - Normal or Vacation mode.

  A slot that ends before it starts runs on into the next day. Several slots per bundle are allowed.
- **Lux control.** With a light sensor in the room, lamps only go on when it is too dark. They follow a target lux: brighter as it gets darker and dimmer when there is enough daylight, switching off at the lowest level (1%).
- **Dim.**
  - Per room, one button sets the lamps to a low level, with an optional *Dim from* time.
  - **All dim** does this for the whole house, during its own time slots or following the alarm (Armed Home → dim, disarmed → off).
  - Rooms can opt out of Dim.
- **Grace period.** Lights that motion switched on stay on for a set time after the last motion (0–10 minutes, default 5), then go off.
- **Alarm.** When the alarm goes from Disarmed to Armed Home (the night), the room's lights go off.
- **Take over / Hand back.** Manual control pauses RoomControl in a room for a chosen time, after which it takes over again.
- **Fixed level.** A light bundle can be pinned to a fixed brightness; it then ignores the brightness slider and the lux sensor.
- **Also off when switched on by hand.** Per light bundle: after the grace period without motion it goes off, also when someone switched it on by hand.
- **Colour follows the sun.** Lamps you tick get a warm white when the sun is low or down and a cooler white when it is high. Colour lamps can get the sun's colour as RGB; other lamps stay within their own colour temperature range.
- **Lamps follow your areas.** When a lamp moves to another area in Home Assistant, it leaves its room and its light bundles (and joins the new room when that is a RoomControl room). A removed lamp leaves its room, and a renamed entity ID keeps its place.
- **Full control (optional).** Lamps and curtains only follow RoomControl. Any change made elsewhere (wall switch, another app, an automation, the device itself) is put back. While the room is taken over by hand nothing is put back, and what you set becomes the new state.

### Motion and presence

- Several motion sensors per room. Each sensor can have its own **time slots**, with the same editor as light bundles (days, time / dusk / dark, until a time or sunrise, Normal or Vacation). Outside its slots a sensor doesn't switch lights on, but its motion keeps lights that are on from going off.
- **Linked rooms.** Linked rooms share their motion: motion in one keeps the light on in the other (an open kitchen and living room, or hall and landing). Over floors this works at most one floor up or down, like a staircase.
- **Persons.** Link persons to a room. Motion only switches lights on while someone is home. **Home later** keeps a room's lights on until a person who is still away comes home.

### Curtains

- Curtains close at dusk or when it gets dark, and open again:
  - at sunrise;
  - at a fixed time (**Open at**);
  - or follow the room's light.
- **Curtain groups.** Each group becomes its own cover entity, alongside one cover for all curtains of the room.
- **Reversed curtains.** For curtains that run the wrong way round, RoomControl swaps the open and close commands; positions are left as they are.
- **Curtain state RoomControl knows.** Many curtains report their state badly. RoomControl remembers every open, close and position command given in Home Assistant, whether it came from RoomControl, a dashboard, an app or an automation, and uses that as the state.
  - It is shown in the **Curtains status** sensor (open, closed or partly open) and used everywhere in RoomControl.
  - It is kept across restarts.
  - A curtain that was never commanded uses what the device reports until its first command.
  - Moves made outside Home Assistant (a remote, or by hand) are not seen, so the known state can be out of date until the next command.

### Fan

- The fan goes faster in **steps** while there is activity, judged by motion and optionally temperature. It runs on for a set time after the activity, then switches off.
- **Shared fans.** Two rooms (for example two toilets) can share one fan. The steps continue while any of the linked rooms has motion.

### Alarm clocks

- Several alarm clocks per room, each with its own days and time.
- **Wake-up light** in the chosen light bundles. Without snooze it goes straight to 100%; with snooze the light goes one step brighter each interval by itself (3 snoozes: 25% → 50% → 75% → 100%). Nobody has to press anything.
- **Curtains** that open in the same steps, or in their own number of steps and interval.
- **Music** on a chosen player that gets louder with every step (start and end volume), optionally on repeat.
- **Stop**: a button per alarm clock, and a switch to turn the clock on or off. When nobody reacts, the clock stops by itself one interval after the last step (music off, and optionally the light off). Dim is paused for the clock's lamps until the clock is over.
- An alarm clock only goes off when one of its persons is home, and by default not during vacation or leave (each clock chooses).

### Alarm

A dedicated **Alarm** page in the panel:
- **Time slots** put the alarm in a chosen state (e.g. Armed Home at night).
- **Everyone away**: RoomControl locks up and arms. Beyond a distance you set (default 100 km) the alarm goes to Armed Vacation.
- **Someone comes home**: the alarm is disarmed. When it is dark, the lamps of the rooms set for *Home later* go on. After a wait time (default 10 minutes) they go off again, and during a time slot the alarm goes back to the slot's state.
- **Per state** RoomControl can:
  - speak one text on the speakers of chosen rooms (with its own volume), repeated while the state lasts, and/or send it as a message;
  - stop media;
  - send a message to chosen persons, as a notification in Home Assistant and/or on NSPanels;
  - switch lamps on, for example a WLED strip with a preset. Lamps of the previous state that the new state does not use go off.
- Slots, *everyone away* and the distance are judged when they change, so a state you set by hand in between is left alone.
- **What the alarm will do** in the next 24 hours, and **what the alarm did**, with the reason for each change.

### Safety: locks, alarm, smoke and doorbell

- **Locks.**
  - RoomControl locks at lock times you set (with their own times during vacation), and when nobody has been home for a set time.
  - A lock that doesn't lock (jammed or unavailable) is tried again later. A lock time missed during a restart is caught up after startup.
  - There is an **All locked** button.
  - RoomControl never unlocks a lock by itself; the only exception is smoke while someone is home.
- **Alarm panel.**
  - Armed Home can dim the house.
  - Armed Away counts as nobody home.
  - Disarming can switch All dim off.
- **Smoke detectors.** On smoke anywhere in the house, RoomControl can (each action is optional):
  - switch all lights fully on;
  - switch fans off;
  - open the curtains;
  - unlock locks (only when someone is home);
  - stop media and announce where the smoke is;
  - send the vacuum back to its dock;
  - switch chosen devices off, such as a heater or coffee machine; at **All safe** the ones that were on go on again.

  It stays in this state until you press **All safe**. Until then RoomControl does nothing automatic: rooms act as under manual control, and alarm clocks, cleaning moments and lock times wait. It also sends a notification in Home Assistant when a detector's battery is low or a detector is unavailable.
- **Doorbell.** When it rings, RoomControl can:
  - pause TV and music in rooms where someone is;
  - announce the visitor on the speakers;
  - send a notification in Home Assistant with a camera image;
  - fire the event `roomcontrol_doorbell` for your own automations.

  There are quiet hours for the night (only the notification then). While nobody is home, the doorbell can show a message on its screen. RoomControl never switches lamps for the doorbell.

### Vacuum

- **Cleaning moments.** Robot vacuums clean at set days and times, and only when chosen persons are away or the alarm is in a chosen state. When someone is still home, a moment can wait and start as soon as everyone has left, until a time you set.
- **Alarm.** When a moment starts while nobody is home, RoomControl disarms the alarm first, and arms it again when the vacuum is back. Meanwhile lamps, *Look lived-in* and Vacation act as if the alarm were still armed.
- The panel shows when a room was vacuumed today.
- During a smoke alarm, cleaning waits until **All safe**.

### Media and announcements

- **Announcements** on the house's speakers through a text-to-speech service. A room with linked persons only takes part while one of them is home.
- Use it in your own automations with the `roomcontrol.announce` action (a message, optionally limited to some areas), or with the **Announce** notify entity.
- **Texts.** Every spoken text and every notification text can be changed, with a live preview and a test button.
- **NSPanels.** RoomControl finds NSPanel Easy panels (ESPHome) and can show its messages on them (alarm, car, smoke, doorbell, announcements), on all panels or on groups of panels you make. The message is cleared after a set time. On panels with the NSPanel Custom firmware, smoke, the alarm and the doorbell come first and are heard. Your own automations use `roomcontrol.nspanel_message`.
- **Tags.** Scanning a Home Assistant tag (NFC or QR) switches chosen light bundles, switches, locks, curtains, fans, media players, scenes or scripts: on, off or toggle. A tag can be limited to chosen persons.

### Smart options

Each smart option can be switched on per room:

- **Grace period learns.** If the lights go off and there is motion again within a minute, the grace period gets longer. It slowly shortens again when the switch-off was right.
- **Media keeps the room in use.** While a player in the room is on, the lights don't go off for lack of motion.
- **Someone is still here.** If the last motion in the house was in this room, the lights stay on longer.
- **Learn brightness.** Brightness you set by hand is remembered per hour of the day.
- **Look lived-in.** When nobody is home and it is dark, lamps go on and off like they did on the same weekday before.
- **Report unusual activity.** A notification in Home Assistant for motion at a time nobody is ever there, and when the lamps have been on for 3 hours without motion. The event `roomcontrol_anomaly` is fired too.
- **Comfort profiles per person** (general settings). Learned brightness is kept per person once RoomControl knows who is in the room: from a room sensor such as Bermuda's *Area*, from who last operated a lamp there, from the room's linked person being home, or from being home alone.

### Light ahead and prediction

- **Light ahead.** RoomControl learns from the motion sensors which room people walk into after another room, and from which direction (per part of the day). Entering a room then switches the next room's motion lamps on before its own sensor sees you, when the learned chance is high enough. Without motion there soon after, they go off again. A door sensor between two rooms (in the Layout) that opens right after motion lights the other side as well. At the first start it learns from Home Assistant's motion history.
- **Prediction** per room. Every minute RoomControl notes how the room is used and learns the chance the room is in use soon, and per quarter of the day. Once it is sure enough, each room can use it for: a longer or shorter grace period, *probably in use from …* in Coming up, *Look lived-in* based on when the room is usually in use, and a lux sensor model that waits exactly as long between dimming steps as the sensor needs. The Analysis tab shows how sure the model is.

### Heating and cooling

- **Heating schedules (RoomMind).** RoomControl reads and sets the schedule selector (an `input_number` or `input_boolean`) that RoomMind follows, for a room or for the whole house, as a **Schedule choice** select. Rules per alarm state (Armed Away, Vacation, Home, Night, Disarmed) and holidays (a holiday calendar or your own days) choose the schedule; the previous one comes back when no rule applies.
- **Heating and cooling devices** per room, such as LG ThinQ air conditioners: time slots that set mode, temperature, fan, swing and sleep timer and put it back afterwards, and night settings when the alarm goes to Armed Home.
- **Outdoor units.** The power of an outdoor unit (its own meter, or estimated from its phase) is split over the indoor units that run, by learned watts or fan speed, and counted in their rooms. Units without a meter get an estimated **Power** and **Energy** sensor.
- **Gas comparison.** What an electric heater or heat pump used, shown as what it would have cost on gas.

### Presence, departure check and messages

- **Presence.** The persons RoomControl follows (general settings) decide *nobody home* for lamps, switches, locks, the alarm and the vacuum.
- **Departure check.** When the last person leaves, one message lists what is still open or on and that RoomControl does not take care of itself: doors and windows, air conditioners, devices in the middle of a run, switches, unlocked locks and playing media. The phone message has the buttons **All off** and **Ignore**, and an optional reminder follows when a door or window stays open.
- **Device messages.** For devices with a power meter: a message when a run is done (while someone is home), when a fridge or freezer has no power or uses clearly more than normal, and when a device runs much longer than usual. Messages go to Home Assistant, phones and/or NSPanels.
- **Messages to persons** go to each person's phone through the Home Assistant app, or to a notify service you choose.

### House-wide modes

These sit on the **General** device in Home Assistant:

- **Vacation** (away) and **Leave** (days off at home). Time slots, alarm clocks, lock times, cleaning moments and switches can each be set for normal days, leave or vacation.
- **Holiday schedule** (on by default): off = the heating treats a holiday as an ordinary day, for the house and for rooms with their own schedule.
- **Holiday question.** On 24, 25, 26 and 31 December the NSPanels you choose (NSPanel Control) ask every hour from 9:00 to 20:00 whether you want the holiday schedule, until someone answers. Yes turns the switch on, OK leaves it off; afterwards the switch goes back to what it was.
- **All dim**, **Home later** per person, and **Announce**.

### Layout (floor plan)

A floor plan per floor, built from Home Assistant's floors and areas.

**Rooms and shapes**
- Drag rooms into place; they snap to each other and to the grid.
- **Shape rooms with dots.** Every wall has a dot in the middle and every corner a ring:
  - With **Right angles** on, pulling a wall dot sideways makes an L-step, and pulling it straight out moves the wall. This gives L-, U-, T- and other shapes.
  - With **Right angles** off, a dot becomes a free corner, for example for a bay window.
  - Corners can be moved or removed. There is also Undo and *Back to rectangle*.
- **Dimensions.** Every wall shows its length and can be given one in metres. The plan scales itself so everything fits.
- **Own rooms.** Draw rooms that are not in Home Assistant, such as a garden, corridor or storage room.

**Links, devices and stairs**
- **Doors and passages.** Rooms that touch get a door in the shared wall. The door is shown open or closed by its door sensor, or as a fictitious door when there is no sensor.
- **Lamps and sensors** can be placed in their room and show their state live.
- **Landings and stairs.**
  - Landings on consecutive floors are joined by stairs automatically.
  - The stairs are drawn in the landing and can be moved, stretched and rotated.

The layout is an overview only: a link doesn't switch anything.

### Switches, power and devices

- **Switches** per room (espresso machine, fridge, TV …, also a `remote` such as a media box). Per switch: may it go off, and when:
  - All off, nobody home (Armed Away), everyone linked to the room away, the night (Armed Home), its own time slots, smoke, vacation or leave, and for a heater an open door or window;
  - after that moment it can come back on by itself; *standby* switches it back on but turns off again what a TV wakes up by HDMI-CEC;
  - off by itself after a number of minutes (since it went on, or since the last motion);
  - a heater (infrared panel, electric heater) can go off once the room reaches a temperature.

  Switches that may never go off, such as a fridge, are never switched off. They show as tiles on the room's overview.
- **Power** per room: per light bundle and switch a power sensor or a fixed power, and with 3 phases the room's phase. A light bundle counts its watts times the brightness.
- **What RoomControl learns per metered device**: standby power, power while running, each run (minutes, kWh, pattern), and when in the week it is used. From that it proposes off times as time slots for the switch, and can write them itself once a week.
- **Does switching off pay?** Per metered switch: what switching off saved, minus what it used extra to catch up afterwards (a boiler heating up), at the price of each hour. For a device that keeps something warm it advises when to switch it back on; a trial switches it off every other night to compare.

### Energy management

Turn on energy management (general settings) to see what the house uses, what it costs and when power is cheapest. RoomControl measures with the power sensors per phase of the smart meter, and adds solar panels, the car and the rooms. The **Energy** page has the tabs Overview · Costs · Planning · Usage · Rules · Debug.

- **Overview**: the energy flow now (sun, grid, house and car), today's use, cost and share from the sun, what is on now per room and device, base load, the next 24 hours of prices, and what happened.
- **Costs**: this month so far and the forecast for the month, your advance payment, electricity, gas (from the gas meter in Home Assistant's Energy dashboard) and fixed costs, cost per day and where the money went.
- **Planning**: a 24-hour chart with the price, the expected sun and the expected use. The car and the room switches you add are planned on the cheapest, cleanest (CO₂) or sunniest hours: something that keeps warm, runs on a timer, needs charging, runs a task (dishwasher, washing machine) or is used during your own time slots. RoomControl learns per weekday when a device is needed, and suggests it; it only plans on it once you take the suggestion. Per device: automatic (RoomControl switches) or advice.
- **Usage**: kWh per room and device for a period compared with before, when in the week you use most (a heatmap over 4 weeks), the base load at night and what is not assigned to a room.
- **Rules**: your own energy rules: on with sun surplus, wait for the cheapest hours before a time, on at a negative price, and the cheapest hours for the car. Each rule is Off, Advice or Automatic. A device switched by hand goes first for a while, and minimum on/off times limit switching.
- **Energy contract**: a dynamic price sensor (for example Zonneplan or Nord Pool) or a fixed price, and what a returned kWh brings (market price, derived, or fixed).
- **Solar forecast**: from the forecasts that Home Assistant's Energy dashboard uses (Forecast.Solar, Solcast, Open-Meteo …).
- Per room an **Energy** sensor (kWh) for Home Assistant's Energy dashboard; air conditioners and the car charger without a meter get an estimated device.
- **Phases**: the use per phase against the main fuse.

### EV charging

RoomControl works with a charging station without its own meter. The **EV charger** page has the tabs Overview · Settings · Debug.

- **Is the car charging?** Estimated from the charger's phase: the use on that phase minus the rooms on it. With the car's own sensors it also shows the battery level, whether the cable is plugged in and when the car will be full.
- **Charging sessions** are kept with their kWh, the part from the sun, the cost and what the sun saved.
- **Cheapest time to charge**, optionally with a *ready by* time and the expected sun. A switchable charging station (a switch, or a charging current) can be switched by Planning; otherwise it is advice.
- **Messages** when charging starts, stops, the car is full or cheap hours begin: spoken, as a notification in Home Assistant, on phones or on NSPanels, with your own texts.
- The car gets the name you give it, and the **Car charging** sensor shows its charging power.

### Overview and analysis

- **Dashboard.** Every room at a glance: lights, motion, an *Active* dot, and Dim, Take over and All off.
- **Room overview.**
  - Status chips: light bundles, motion with the grace period left, lux and temperature, Dim, curtains.
  - Heating and cooling, switches and power, when the room has them.
  - Quick-control tiles for the light bundles.
  - A floor plan of the room with its lamps and sensors.
  - **Coming up**, which shows what RoomControl will do next.
  - **What happened**, which lists recent switches with the reason.
- **Analysis.** Per room: hours on, times switched on, lights on without motion, brightness and lux. Shown per day or per hour, with a timeline of time slots, sun, light and lux, plus the prediction model and the lux sensor's reaction time.
- **Debug.** Per room, for the Energy and EV charger pages and for the house: what RoomControl sees now and a log of what it did, with the reason (kept for a week).

---

## Entities RoomControl creates

Names follow Home Assistant's language (English or Dutch); entity IDs always start with `roomcontrol_` and keep the same (Dutch) name, whatever the language. Names you give in the panel (a light bundle, curtain group or fan) are used as they are.

Per room, on the room's device:

| Platform | Entity | When | What it does |
| --- | --- | --- | --- |
| `light` | the room (named after the area) | always | All lamps of the room as one light; its attributes show what RoomControl sees and plans, and the room's thermostat (`climate_entity`) and all its climates (`climate_entities`) |
| `light` | one per light bundle (*Group n* or your name) | per bundle | The bundle's lamps as one light |
| `cover` | **Curtains**, and one per curtain group | room has curtains | All curtains / a group, device class *curtain* |
| `sensor` | **Curtains status** | room has curtains | Open / closed / partly open, as RoomControl knows it |
| `sensor` | **Energy** | energy management on | The room's estimated use (kWh) |
| `sensor` | **Upcoming** | always | When RoomControl does something next in the room; attribute `items` (`at`, `kind`, `names`) lists what comes in the next 24 hours |
| `binary_sensor` | **Opening** | room has curtains | On while a curtain is open |
| `binary_sensor` | **Motion** | room has motion sensors | Motion in the room (any of its sensors) |
| `fan` | **Fan** (or your name) | room has fans | The room's fans together, with their steps |
| `switch` | **Dim** | always | The room's dim mode (configuration) |
| `switch` | **Take over** | always | On: RoomControl leaves the room alone, for the room's own duration (attribute `until`); off: it takes over again |
| `switch` | **Announce** | room has speakers | The room takes part in announcements (configuration) |
| `switch` | **Alarm clock** *name* | per alarm clock | The alarm clock on or off (configuration) |
| `notify` | **Announce** | room has speakers | Speaks a message in this room only |
| `switch` | *lock* – **lock when nobody is home** / **lock times** | per lock | The lock's options (configuration) |
| `button` | **Alarm clock** *name* **stop** | per alarm clock | Stops the alarm clock |
| `button` | **Lock all** | room has several locks | Locks every lock of the room |
| `lock` | one per lock | per lock | The lock, through RoomControl |
| `select` | **Schedule choice** | room has its own heating selector | The heating schedule (RoomMind selector) |

On the **General** device:

| Platform | Entity | What it does |
| --- | --- | --- |
| `switch` | **All dim** | Every room in dim mode |
| `switch` | **Vacation** | Vacation mode (follows the alarm's Armed Vacation) |
| `switch` | **Leave** | Days off at home |
| `switch` | **Home later** *person* | Keeps the chosen lamps on until that person is home |
| `notify` | **Announce** | Speaks a message on the house's speakers |
| `sensor` | **Car charging** | The car's charging power, with its charging details as attributes |
| `binary_sensor` | **Car is charging** | On while the car is charging, off while it is not; unavailable without energy management or a car set up |
| `sensor` | **Departure check** | How many things are still on or open; attribute `items` (`kind`, `entity_id`, `name`, `state`). It looks at what you chose under **Departure check** |
| `sensor` | **Energy now** | What the house uses now (W), with `grid_w` (negative: feeding in), `solar_w`, `price`, `cheapest_start` / `cheapest_end` (the cheapest 2 hours in a row of the coming 24 hours), `today_kwh` and `today_cost`; only with energy management and phase sensors |
| `button` | **Departure check all off** | Switches off what the departure check may switch off (climates, switches, media; not the lamps) |
| `button` | **All safe** | Ends the smoke state: RoomControl takes over again |
| `select` | **Schedule choice** | The house's heating schedule (RoomMind selector) |

With energy management, every air conditioner and car charger without a meter of its own gets a device with an estimated **Power** (W) and **Energy** (kWh) sensor, for Home Assistant's Energy dashboard.

---

## The panel

Open **RoomControl** in the sidebar. The buttons at the top open the other pages.

- **Home page.** Rooms, and with energy management on also the house's energy and the car: see [Home page](#home-page).
- **Room page**, with four tabs:
  - **Overview**: status, quick controls, floor plan, Coming up and What happened.
  - **Settings**: grouped cards (Light, Motion & presence, Light ahead, Curtains, Fan, Heating & cooling, Switches, Power, Safety, Alarm clocks, Vacuum, Media & announcements, Smart, Prediction, Advanced). Each card has a one-line summary, a search field finds any setting, and the order of the cards can be changed. Cards that don't apply are hidden. *Reset room* clears all of a room's RoomControl settings.
  - **Analysis**: usage charts and the prediction model.
  - **Debug**: what RoomControl sees now and why, and its log.
- **Energy** and **EV charger** (with energy management on): see [Energy management](#energy-management) and [EV charging](#ev-charging).
- **Alarm**, with the tabs Overview · Automatic · Per state.
- **Layout.** The floor plan editor described above.
- **General settings.** Presence, departure check, comfort profiles, alarm, sun, energy, energy contract, planning, device messages, EV charger, heating & cooling, leave and vacation, Dim, smoke detectors, announcements, tags, NSPanels, texts and display.

The panel is available in **English** and **Dutch**. It follows Home Assistant's language, theme (light and dark) and narrow screens, and uses the full width of the screen.

### Home page

The home page brings the house together: every room, and with energy management on also the house's energy and the car:

- **Home now**: a compact overview.
  - A strip of small meters: **Sun** (power now and kWh today, only with solar panels), **Grid** (import ↓ or export ↑ now and today's kWh; the ring shows the split, export in the sun's colour), **House** (use now and how much comes from the sun and the grid) and **Phases** (the use per phase; each part of the ring fills up against the main fuse and turns amber from 70 % and red from 90 %).
  - **Rooms**: a tile for every room, with its use, light level and small switch icons for its light bundles and switches (rooms with the light on come first). **Per floor** sorts the tiles into a section per floor. Tap any tile for all its switches, the biggest users, today's kWh and cost, and a button to open the room.
  - **Energy rules**: each rule with what it does now, Auto or Advice and an on/off switch. Tap a rule for the details and the mode; Edit opens the Rules tab.
- **EV charging**: battery level, charging now or the planned start, and when it will be full.
- **Today**: kWh used, cost and the share from the sun. The arrow folds out the cost per day for this month.
- **Next 24 hours**: the Planning chart with price, expected sun and expected use.

![Home page, wide, light](docs/images/home-wide-light.png)

| Phone, dark |
| --- |
| ![Home page on a phone](docs/images/home-phone-dark.png) |

## Dashboard cards

RoomControl brings its own cards for your Home Assistant dashboards. They load
by themselves: no resource to add. Edit a dashboard, choose **Add card** and
search for **RoomControl**. Every card has a visual editor (choose a room, a
light bundle, which buttons…), follows the theme (light and dark) and
Home Assistant's language (English, Dutch).

| Card | Type | What it shows |
|---|---|---|
| Light bundle | `custom:roomcontrol-bundle-card` | One light bundle as a tile. Tap to switch; hold and slide left or right to dim (0–100%, counts as set by hand, like the room overview). Arrow keys dim too. |
| Room | `custom:roomcontrol-room-card` | A room: motion, lux, temperature, Dim or by hand, its light bundles as small tiles, and Dim · Take over · All off. Tap the name to open the room in the panel. |
| Light bundles | `custom:roomcontrol-bundles-card` | All light bundles of the house, or of the rooms you choose, per room. Option: only the ones that are on. |
| Quick buttons | `custom:roomcontrol-actions-card` | All dim, Vacation, Leave, Home later (per person), Lock all, All off (tap twice) and your own switches, scripts or scenes. |
| Status row | `custom:roomcontrol-chips-card` | One row of chips: rooms with light, motion, who is home, All dim, vacation or leave, alarm. On a phone it can be one row you swipe. |
| Energy now | `custom:roomcontrol-energy-flow-card` | Sun → house → grid now, the car, the biggest users and the current per phase against the main fuse (red from 80%). |
| Energy today | `custom:roomcontrol-energy-today-card` | Today's cost and kWh, share from the sun, returned, compared with yesterday, and use per hour (tap a bar). |
| Solar panels | `custom:roomcontrol-solar-card` | Solar now and today, made and expected per hour, and the next 24 hours. Optional peak power (kWp) for a percentage. |
| Electricity price | `custom:roomcontrol-price-card` | Price per hour for the next 24 hours with the cheapest blocks (choose hours per block and how many) and the dearest block. |
| Car charging | `custom:roomcontrol-ev-card` | Is the car charging and how fast, battery level, full at, charged and cost this session, and planned charging. |
| Costs this month | `custom:roomcontrol-cost-card` | This month so far, the forecast, your advance payment (a warning when more than 5% off) and electricity, gas and fixed costs. |
| Use per room | `custom:roomcontrol-usage-card` | kWh or € per room for today, this week or this month (switch in the card), with the car and "Not assigned". |
| When do you use power? | `custom:roomcontrol-heatmap-card` | Average use per weekday and hour over the last 4 weeks, busiest hour and day. Tap a square for its value. |
| Energy rules | `custom:roomcontrol-rules-card` | Each energy rule with its state (Automatic, Advice, active now, Off) and why, plus current advice. |
| Air conditioning | `custom:roomcontrol-climate-card` | Every air conditioner: mode, temperature now and target, its share of the outdoor unit, and an on/off button. |
| Who is home | `custom:roomcontrol-presence-card` | Every person: home or away, distance, since when, and the Later home switch. |
| Alarm | `custom:roomcontrol-alarm-card` | Alarm state, since when, what comes next, and buttons Off · Home · Night · Away (Away asks for a second tap; a panel with a code opens Home Assistant's own dialog). `tile: true` gives a small tile. |
| Floor plan | `custom:roomcontrol-floorplan-card` | Your Layout: rooms with light on in amber, motion as a blue dot, an open door as a red dashed line. Tap switches the room's light, hold opens the room. |
| Log | `custom:roomcontrol-log-card` | What the lights did and why, for one room or the whole house. |
| Attention points | `custom:roomcontrol-attention-card` | Smoke, alarm gone off, window open with the air conditioner on, unreachable lamps, low sensor batteries, phase nearly full. Each with an action and "Until tomorrow"; hidden when there is nothing. |

Example in YAML:

```yaml
type: custom:roomcontrol-bundle-card
area: woonkamer      # area id of the room
group: g1            # light bundle id (the editor picks it for you)
show_pct: true
```

A link `/roomcontrol?room=<area id>` opens that room in the panel.

---

## How RoomControl works

RoomControl doesn't poll devices. It reacts to Home Assistant itself:

- **State changes** of the entities you chose (motion, lux, doors, persons, the alarm, the sun, lamps you switch by hand) are handled at once.
- **Time** is checked every 30 to 60 seconds for time slots, dusk and dark, alarm clocks, grace periods and fan run-on.
- **Changes in the panel** take effect right away: entities for new rooms, bundles or curtains appear without a restart, and entities you remove disappear.
- What RoomControl learns (grace periods, brightness per hour, curtain states, walking routes, prediction, device use, energy use) is saved in Home Assistant's storage and kept across restarts. Its working state (Dim, manual control, Home later, smoke until *All safe* …) is saved every few minutes and when Home Assistant stops, and restored at the next start.
- Entities a room uses that no longer exist show up under **Settings → Repairs**.

If a device is slow or offline, RoomControl's entity for it goes unavailable with it, and RoomControl carries on with the rest of the room.

RoomControl follows Home Assistant's [Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/) up to Platinum: fully typed code, tests with a coverage floor in CI, diagnostics, repairs and translated entities. The decisions behind it are in [docs/adr](docs/adr/README.md).

## Use cases

- **Hall and landing light at night.** Motion sensors in hall and landing, linked rooms so both stay on while you walk, a time slot from dark to 23:00 at full brightness and All dim from 23:00 to 07:00, so a night walk only gives a faint light.
- **Living room that follows daylight.** A lux sensor and a target lux: the lamps fade in as it gets darker and back down when the sun comes out, and the curtains close at dusk.
- **Bathroom fan.** The fan goes up a step with motion and humidity/temperature, runs on for ten minutes and switches off; two toilets can share one fan.
- **Away and back.** When the last person leaves, RoomControl locks up, arms the alarm and switches off devices that may go off; the house looks lived-in in the evening. When someone comes home, the alarm is disarmed and the lamps chosen for *Home later* are on.
- **Waking up.** An alarm clock raises the bedroom light and the music in steps and opens the curtains in steps; snooze and stop are buttons you can put on a dashboard or an NFC tag.
- **Energy.** With a smart meter, RoomControl shows use per room, plans the car and devices on cheap or sunny hours, and shows when a phase gets close to the main fuse.

## Examples

Announce something when the washing machine is done:

```yaml
automation:
  - alias: "Washing machine done"
    triggers:
      - trigger: state
        entity_id: sensor.washing_machine_status
        to: "done"
    actions:
      - action: roomcontrol.announce
        data:
          message: "The washing machine is done"
```

Switch the whole house to dim when the TV goes on in the evening:

```yaml
automation:
  - alias: "Movie night"
    triggers:
      - trigger: state
        entity_id: media_player.tv
        to: "on"
    conditions:
      - condition: sun
        after: sunset
    actions:
      - action: switch.turn_on
        target:
          entity_id: switch.roomcontrol_generiek_alles_dim
```

Choose the heating schedule from an automation (*Schedule choice* select):

```yaml
action: select.select_option
target:
  entity_id: select.roomcontrol_generiek_schemakeuze
data:
  option: "Normal"  # the name of one of your heating schedules
```

Turn vacation on from a script, and show a message on the NSPanels:

```yaml
sequence:
  - action: switch.turn_on
    target:
      entity_id: switch.roomcontrol_generiek_vakantie
  - action: roomcontrol.nspanel_message
    data:
      message: "Vacation mode is on"
      seconds: 60
```

## Supported devices

RoomControl works with Home Assistant entities, not with devices directly, so any device that Home Assistant shows as one of these works:

| What | Entities |
| --- | --- |
| Lamps | `light` (brightness; colour temperature or colour for *Colour follows the sun*), WLED presets for the alarm |
| Motion, doors, windows | `binary_sensor` (motion, occupancy, presence, door, window, opening) |
| Light level, temperature, power | `sensor` (illuminance in lx, temperature, power in W, energy in kWh) |
| Curtains, blinds, screens | `cover` (open/close, position when supported) |
| Fans | `fan` (on/off, percentage) |
| Locks | `lock` |
| Speakers | `media_player` and a `tts` service |
| Alarm | `alarm_control_panel` |
| Persons | `person` (and a distance sensor for the alarm's distance) |
| Vacuum | `vacuum` |
| Switches and plugs | `switch`, `input_boolean` |
| Heating | `climate`, `input_number` / `input_boolean` schedule selectors, `schedule` |

Used with: WLED, LG ThinQ air conditioners, RoomMind (heating schedules), NSPanel with NSPanel Easy (ESPHome), Bermuda (Bluetooth presence per room), Nord Pool and Zonneplan (electricity prices) and car integrations.

## Known limitations

- Rooms must be **areas** in Home Assistant; entities without an area can still be chosen, but the panel is organised by area and floor.
- RoomControl only knows a curtain's position from commands given in Home Assistant; moving it with a remote or by hand is not seen.
- Heating schedules work through **RoomMind**-style selectors: only `input_number` and `input_boolean` selectors are read.
- Without a lux sensor, *Lux control* and dimming on daylight are not available for a room; dusk and dark come from the sun.
- RoomControl has one configuration for the whole house (one entry); it cannot be added twice.
- The panel and the cards are in English and Dutch only.
- RoomControl never unlocks a lock by itself, except on smoke while someone is home.

## Troubleshooting

- **Lights don't do what you expect.** Open the room in the panel and go to the **Debug** tab: it shows per light bundle what RoomControl sees now (motion, lux, time slot, dim, take over) and why a lamp is on or off, and a log of what happened with the reason. **What happened** on the room's overview gives the short version.
- **Something in the whole house** (alarm, vacation, smoke, energy): **General settings → Debug** shows the house's log.
- **A room uses an entity that is gone** (renamed or removed): Home Assistant shows it under **Settings → Repairs**. Choose the new entity in the panel.
- **Entities are unavailable**: RoomControl's entities follow the devices they use; check the devices themselves first.
- **An action fails**: `roomcontrol.announce` needs a speech service under **General settings → Announcements** and speakers in the room (**Media & announcements**); `roomcontrol.nspanel_message` needs an NSPanel with NSPanel Easy.
- **Report a problem**: download the diagnostics (**Settings → Devices & services → RoomControl → ⋮ → Download diagnostics**; names and codes are left out) and attach it to an issue on the [issue tracker](https://github.com/wizzard722/RoomControl/issues). For more detail, enable debug logging for RoomControl on the same page.

---

## Service actions

RoomControl adds four actions you can use in automations and scripts. All can return a response (`response_variable`).

### `roomcontrol.announce`

Speak a message on RoomControl's speakers (set under **General settings → Media & announcements**). Rooms where none of the linked persons is home are skipped.

| Field | Required | Description |
| --- | --- | --- |
| `message` | yes | What is said. |
| `areas` | no | One area id or a list of area ids. Empty: every room with a speaker. |

Response: `players`, the speakers that spoke. The action fails with a clear message when the message is empty, an area does not exist, or no speech service is set.

```yaml
action: roomcontrol.announce
data:
  message: "Dinner is ready"
  areas: [keuken, woonkamer]
```

### `roomcontrol.nspanel_message`

Show a message on the NSPanels (NSPanel Easy) chosen in RoomControl. It disappears again after a while.

| Field | Required | Description |
| --- | --- | --- |
| `message` | yes | The text shown. |
| `label` | no | The title above it (default: RoomControl). |
| `seconds` | no | How long it stays. 0: until the next message; empty: as set in RoomControl. |
| `group` | no | Name or id of a panel group set in RoomControl. Empty: every panel. |

Response: `panels`, the panels that show it. The action fails when the group does not exist, no NSPanel is found, or no panel could show it.

```yaml
action: roomcontrol.nspanel_message
data:
  message: "Washing machine is done"
  seconds: 120
```

### `roomcontrol.get_alarm_clocks`

Return the alarm clocks of a room and what a clock can use there, for example to show them on a wall panel. Only returns a response.

| Field | Required | Description |
| --- | --- | --- |
| `area_id` | yes | The room's area id. |

Response: `clocks` (as stored, with their `id`), `defaults` (the values of a new clock), `bundles` (`id`, `name`), `covers` (the room has curtains), `players` (`entity_id`, `name`) and `media` (music that clocks use, this room's first: `media_content_id`, `media_content_type`, `title`).

### `roomcontrol.save_alarm_clock`

Change an alarm clock, or add one. Fields you leave out stay as they are; a new clock starts from `defaults`.

| Field | Required | Description |
| --- | --- | --- |
| `area_id` | yes | The room's area id. |
| `clock_id` | no | The clock to change. Empty: a new clock. |
| `name` | no | Name of the clock. |
| `time` | no | `"HH:MM"` (in quotes). |
| `days` | no | List of 0 (Monday) to 6 (Sunday). |
| `once`, `enabled` | no | Goes off one time; the clock is on. |
| `bundles` | no | List of light bundle ids of this room. |
| `snooze`, `snoozes`, `snooze_minutes` | no | In steps; extra steps (0–10); minutes per step (1–60). |
| `music`, `media_player`, `media` | no | Play music; where; what (`media_content_id`, `media_content_type`). |
| `volume_start`, `volume_end` | no | Volume at the first and last step (0–100). |
| `covers_open` | no | Open the room's curtains. |

Response: `clock_id`. The action fails with a clear message for an unknown room, clock or light bundle, or an invalid value.

```yaml
action: roomcontrol.save_alarm_clock
data:
  area_id: slaapkamer
  time: "07:15"
  days: [0, 1, 2, 3, 4]
  covers_open: true
```

---

## Installation

### HACS (recommended)

1. In Home Assistant, open **HACS**.
2. Open the menu (⋮) in the top right and choose **Custom repositories**.
3. Enter `https://github.com/wizzard722/RoomControl` as the repository and choose **Integration** as the type, then click **Add**.
4. Search for **RoomControl** in HACS, open it and click **Download**. To try beta versions, switch on *Show beta versions* for RoomControl first.
5. Restart Home Assistant.
6. Go to **Settings → Devices & services → Add integration** and choose **RoomControl**.

### Manual

1. Copy the `custom_components/roomcontrol` folder into the `custom_components` folder of your Home Assistant configuration.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration** and choose **RoomControl**.

## Usage

After setup, open the **RoomControl** panel in the sidebar.

1. Make sure your rooms exist as **areas** in Home Assistant, ideally with **floors**.
2. Open a room. Add its lamps, then group them into light bundles with time slots.
3. Add motion and lux sensors, curtains, a fan, alarm clocks and the rest.
4. Set the house-wide options under **General settings**, such as persons, alarm, sun, smoke detectors and announcements.

Everything is saved as you go, and RoomControl takes over right away.

## Removal

1. Go to **Settings → Devices & services**, open **RoomControl**, open the menu (⋮) of the entry and choose **Delete**. This removes all RoomControl devices and entities.
2. If you installed it with HACS: open **HACS**, open **RoomControl**, choose **Remove** in the menu (⋮). If you installed it by hand: delete the folder `custom_components/roomcontrol`.
3. Restart Home Assistant.

Your room settings and what RoomControl learned stay in the files `.storage/roomcontrol` and `.storage/roomcontrol.*` / `.storage/roomcontrol_*`, so a reinstall picks them up again. Delete those files (with Home Assistant stopped) to start from scratch.

## Issues

Report bugs and feature requests on the [issue tracker](https://github.com/wizzard722/RoomControl/issues).
