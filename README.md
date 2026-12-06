# RoomControl

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/docs/faq/custom_repositories)

RoomControl is a Home Assistant integration that runs your rooms for you: light, motion, curtains, fans, alarm clocks, locks, smoke detectors, the doorbell and more. Each room is set up in a single panel in the sidebar, without writing automations.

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
  - [House-wide modes](#house-wide-modes)
  - [Layout (floor plan)](#layout-floor-plan)
  - [Energy and EV charging](#energy-and-ev-charging)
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
- **Lux control.** With a light sensor in the room, lamps only go on when it is too dark. They dim down when there is enough daylight, and switch off at the lowest level (1%).
- **Dim.**
  - Per room, one button sets the lamps to a low level, with an optional *Dim from* time.
  - **All dim** does this for the whole house, during its own time slots or following the alarm (Armed Home → dim, disarmed → off).
  - Rooms can opt out of Dim.
- **Grace period.** Lights stay on for a set time after the last motion, then go off.
- **Take over / Hand back.** Manual control pauses RoomControl in a room for a chosen time, after which it takes over again.
- **Full control (optional).** Lamps and curtains only follow RoomControl. Any change made elsewhere (wall switch, another app, an automation) is put back.

### Motion and presence

- Several motion sensors per room. Each sensor can have its own **time slots**, with the same editor as light bundles (days, time / dusk / dark, until a time or sunrise, Normal or Vacation). Outside its slots a sensor doesn't switch lights on, but its motion keeps lights that are on from going off.
- **Linked rooms.** Motion in one room keeps a linked room (for example hall and landing) active.
- **Persons.** Link persons to a room. **Home later** keeps a room's lights on until a person who is still away comes home.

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
- **Wake-up light** that rises in steps, and **curtains** that open in steps.
- **Music** on a chosen player that gets louder with every step, optionally on repeat.
- **Snooze** and **stop**, as buttons and switches in Home Assistant. Dim is paused for the clock's lamps until the last step.

### Alarm

A dedicated **Alarm** page in the panel:
- **Time slots** put the alarm in a chosen state (e.g. Armed Home at night).
- **Everyone away**: RoomControl locks up and arms. Beyond a distance you set (default 100 km) the alarm goes to Armed Vacation.
- **Someone comes home**: the alarm is disarmed. When it is dark, the lamps of the rooms set for *Home later* go on. After a wait time (default 10 minutes) they go off again, and during a time slot the alarm goes back to the slot's state.
- **Per state** RoomControl can:
  - speak one text on the speakers of chosen rooms, repeated while the state lasts, and/or send it as a message;
  - stop media;
  - send a message.
- **What the alarm will do** in the next 24 hours, and **what the alarm did**, with the reason for each change.

### Safety: locks, alarm, smoke and doorbell

- **Locks.**
  - RoomControl can lock automatically, for example when everyone has left.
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
  - switch chosen devices off, such as a heater or coffee machine.

  It stays in this state until you press **All safe**. It also sends a notification in Home Assistant when a detector's battery is low or a detector is unavailable.
- **Doorbell.** When it rings, RoomControl can:
  - pause TV and music in rooms where someone is;
  - announce the visitor on the speakers;
  - send a notification in Home Assistant with a camera image.

  There are quiet hours for the night. While nobody is home, the doorbell can show a message on its screen.

### Vacuum

- **Cleaning moments.** Robot vacuums clean at set moments, but only when nobody is home.
- During a smoke alarm, cleaning waits until **All safe**.

### Media and announcements

- **Announcements** on the house's speakers through a text-to-speech service. A room with linked persons only takes part while one of them is home.
- Use it in your own automations with the `roomcontrol.announce` action (a message, optionally limited to some areas), or with the **Announce** notify entity.
- **Texts.** Every spoken text and every notification text can be changed, with a live preview and a test button.

### Smart options

Each smart option can be switched on per room:

- **Grace period learns.** If the lights go off and there is motion again within a minute, the grace period gets longer. It slowly shortens again when the switch-off was right.
- **Media keeps the room in use.** While a player in the room is on, the lights don't go off for lack of motion.
- **Someone is still here.** If the last motion in the house was in this room, the lights stay on longer.
- **Learn brightness.** Brightness you set by hand is remembered per hour of the day.
- **Look lived-in.** When nobody is home and it is dark, lamps go on and off like they did on the same weekday before.
- **Report unusual activity.** After a learning period, motion at unusual moments is reported.

### House-wide modes

These sit on the **General** device in Home Assistant:

- **Vacation.** Time slots marked *Vacation* apply instead of the normal ones.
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

### Switches, power and EV charger

- **Switches** per room (espresso machine, fridge, TV …). Per switch: may it go off, and when (All off, nobody home / Armed Away, smoke). Switches that may never go off, such as a fridge, are never switched off. They show as tiles on the room's overview.
- **Power** per room: per light bundle and switch a power sensor or a fixed power, and with 3 phases the room's phase.
- **EV charger**: with a power sensor per phase, RoomControl estimates whether the car is charging and how fast. With the car's own sensors (e.g. Audi Connect) it also shows the battery level and when it will be full.

### Energy and EV charging

Turn on energy management to see what the house uses, what it costs and when power is cheapest. RoomControl uses the smart meter, solar panels and electricity prices from Home Assistant's Energy dashboard (Nord Pool, Zonneplan and similar).

- **Energy now**: sun, grid, house and car, with the direction power flows, and use per room and per device.
- **Costs**: today, this month so far, a forecast for the month and the cost per day.
- **Planning**: a 24-hour chart with the price, the expected sun and the expected use. The car and flexible devices (dishwasher, boiler …) are planned on the cheapest or sunniest hours.
- **Usage**: kWh per room and device, base load and when in the day you use most.
- **Energy rules**: your own rules that switch devices on sun, price or time, automatically or as advice.
- **EV charging**: whether the car is charging and how fast, battery level, when it will be full and the planned charging. The car gets the name you give it in the EV settings.

### Overview and analysis

- **Dashboard.** Every room at a glance: lights, motion, an *Active* dot, and Dim, Take over and All off.
- **Room overview.**
  - Status chips: light bundles, motion with the grace period left, lux and temperature, Dim, curtains.
  - Quick-control tiles for the light bundles.
  - A floor plan of the room with its lamps and sensors.
  - **Coming up**, which shows what RoomControl will do next.
  - **What happened**, which lists recent switches with the reason.
- **Analysis.** Per room: hours on, times switched on, lights on without motion, brightness and lux. Shown per day or per hour, with a timeline of time slots, sun, light and lux.

---

## Entities RoomControl creates

Names follow Home Assistant's language (English or Dutch); entity IDs always start with `roomcontrol_` and keep the same (Dutch) name, whatever the language. Names you give in the panel (a light bundle, curtain group or fan) are used as they are.

Per room, on the room's device:

| Platform | Entity | When | What it does |
| --- | --- | --- | --- |
| `light` | the room (named after the area) | always | All lamps of the room as one light; its attributes show what RoomControl sees and plans |
| `light` | one per light bundle (*Group n* or your name) | per bundle | The bundle's lamps as one light |
| `cover` | **Curtains**, and one per curtain group | room has curtains | All curtains / a group, device class *curtain* |
| `sensor` | **Curtains status** | room has curtains | Open / closed / partly open, as RoomControl knows it |
| `sensor` | **Energy** | energy management on | The room's estimated use (kWh) |
| `binary_sensor` | **Opening** | room has curtains | On while a curtain is open |
| `binary_sensor` | **Motion** | room has motion sensors | Motion in the room (any of its sensors) |
| `fan` | **Fan** (or your name) | room has fans | The room's fans together, with their steps |
| `switch` | **Dim** | always | The room's dim mode (configuration) |
| `switch` | **Announce** | room has speakers | The room takes part in announcements (configuration) |
| `switch` | **Alarm clock** *name* | per alarm clock | The alarm clock on or off (configuration) |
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
| `select` | **Schedule choice** | The house's heating schedule (RoomMind selector) |

With energy management, every air conditioner and car charger without a meter of its own gets a device with an estimated **Power** (W) and **Energy** (kWh) sensor, for Home Assistant's Energy dashboard.

---

## The panel

Open **RoomControl** in the sidebar.

- **Home page.** House, energy and EV charging together: see [Home page](#home-page).
- **Rooms.** Every area with its status. Rooms can be grouped per floor or hidden.
- **Room page**, with three tabs:
  - **Overview**: status, quick controls, floor plan, Coming up and What happened.
  - **Settings**: grouped cards (Light, Motion & presence, Curtains, Fan, Safety, Alarm clocks, Vacuum, Media & announcements, Smart, Advanced). Each card has a one-line summary, and a search field finds any setting. *Reset room* clears all of a room's RoomControl settings.
  - **Analysis**: usage charts.
- **General settings.** Presence, alarm, sun and dusk, vacation, Dim and All dim, smoke detectors, announcements, texts and display.
- **Layout.** The floor plan editor described above.

The panel is available in **English** and **Dutch**. It follows Home Assistant's language, theme (light and dark) and narrow screens.

### Home page

With energy management on, the home page shows the house, energy and the car in one place:

- **Home now**: a compact overview.
  - A strip of small meters: **Sun** (power now and kWh today, only with solar panels), **Grid** (import ↓ or export ↑ now and today's kWh; the ring shows the split, export in the sun's colour), **House** (use now and how much comes from the sun and the grid) and **Phases** (the use per phase; each part of the ring fills up against the main fuse and turns amber from 70 % and red from 90 %).
  - **Active**: a tile per room with the light on or using power, with its use, light level and small switch icons for its light bundles and switches. Tap a tile for the biggest users, today's kWh and cost, and a button to open the room.
  - **Energy rules**: each rule with what it does now, Auto or Advice and an on/off switch. Tap a rule for the details and the mode; Edit opens the Rules tab.
- **EV charging**: battery level, charging now or the planned start, and when it will be full.
- **Today**: kWh used, cost and the share from the sun. The arrow folds out the cost per day for this month.
- **Next 24 hours**: the Planning chart with price, expected sun and expected use.
- **Rooms · Devices** tabs below:
  - **Rooms** has the room cards, where you control the light.
  - **Devices** lists the switches and meters per floor with their room, power now and state. Switches have an On/Off button.

![Home page, wide, light](docs/images/home-wide-light.png)

| Phone, dark | Devices tab, dark |
| --- | --- |
| ![Home page on a phone](docs/images/home-phone-dark.png) | ![Devices tab](docs/images/home-devices-dark.png) |

*Mockups of the home page; the panel follows them.*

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
- What RoomControl learns (grace periods, brightness per hour, curtain states, energy use) is saved in Home Assistant's storage and kept across restarts.

If a device is slow or offline, RoomControl's entity for it goes unavailable with it, and RoomControl carries on with the rest of the room.

## Use cases

- **Hall and landing light at night.** Motion sensors in hall and landing, linked rooms so both stay on while you walk, a time slot from dark to 23:00 at full brightness and All dim from 23:00 to 07:00, so a night walk only gives a faint light.
- **Living room that follows daylight.** A lux sensor and a target lux: the lamps fade in as it gets darker and back down when the sun comes out, and the curtains close at dusk.
- **Bathroom fan.** The fan goes up a step with motion and humidity/temperature, runs on for ten minutes and switches off; two toilets can share one fan.
- **Away and back.** When the last person leaves, RoomControl locks up, arms the alarm and switches off devices that may go off; the house looks lived-in in the evening. When someone comes home, the alarm is disarmed and the lamps chosen for *Home later* are on.
- **Waking up.** An alarm clock raises the bedroom light and the music in steps and opens the curtains in steps; snooze and stop are buttons you can put on a dashboard or an NFC tag.
- **Energy.** With a smart meter, RoomControl shows use per room, plans the car and devices on cheap or sunny hours, and warns before the main fuse is overloaded.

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
| Lamps | `light` (brightness; colour temperature for *Follow daylight*), WLED presets for the alarm |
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

Used with: WLED, LG ThinQ air conditioners, RoomMind (heating schedules), NSPanel with NSPanel Easy (ESPHome), Bermuda (Bluetooth presence per room), Nord Pool and Zonneplan (electricity prices) and car integrations such as Audi Connect.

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

RoomControl adds two actions you can use in automations and scripts. Both can return a response (`response_variable`).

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
