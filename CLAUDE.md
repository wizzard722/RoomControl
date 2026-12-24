# RoomControl – notes for Claude

Home Assistant custom integration (HACS) that controls rooms: light bundles,
motion, time slots, curtains, fan, alarm clocks, vacuum, smoke, layout.

- Code: `custom_components/roomcontrol/` (Python backend) and
  `frontend/roomcontrol-panel.js` (the built panel; there is no source tree,
  edit the bundle in place and check it with `node --check`).
- Texts live in the panel's `Ne={en:{…},nl:{…}}` block: always add a key in
  **both** English and Dutch. Dutch is the user's language.
- Words: say **lichtbundel / light bundle** (never "bundel"), **tijdvak** for
  time slots, **melding in Home Assistant** for persistent notifications
  (not "telefoon"/push).
- Version lives in three places that must match: `manifest.json`,
  `const.py` `VERSION`, and the panel constant `Kt`.

## UI layout (keep this for all future screens)

The user approved this layout; new screens and settings follow it.

1. **Page head**: back button (and the HA menu button when `narrow`), page
   title, a status on the right (e.g. "Opgeslagen").
2. **Tabs** where a page has views (room: Overzicht · Instellingen ·
   Analyse · Debug; Overzicht first and default). Status chips may sit in the tab
   bar, right-aligned, wrapping on narrow screens.
3. **Settings pages**: a search field on top ("Zoek een instelling,
   bijv. …"), then one **collapsible group card** per topic:
   - head: 36 px rounded icon tile with a tone colour (`on` amber, `info`
     blue, `alarm` red, `green`, `teal`, `purple`, `indigo`, `yellow`,
     `plain` grey), title, and a **one-line summary of the current
     settings** when closed (e.g. "Dim-niveau 1% · Alles dim 23:00–07:00"),
     chevron on the right;
   - open card: blue border, body below a divider; every card starts
     closed (room settings, general settings and the Alarm page alike; the
     user asked for this);
   - search matches title + summary + keywords (`…kw_<id>` texts) and shows
     the matching cards opened;
   - hide cards that don't apply (no curtains → no Curtains card);
   - use singular/plural summaries (`…_one` keys).
   Implemented as `_grp()` + a summary function in `vr-room-detail`
   (`_grpSum`) and `vr-settings` (`_gsum`), styles `.grp*`.
4. **Time slots (tijdvakken)** always use the light-bundle slot editor
   (`_renderSlots` in `vr-room-detail`, `_renderDimSlots` in `vr-settings`):
   a list of slots, each collapsed to "name · days · start–end" and opened
   to edit name, day chips (ma–zo), start (time / schemer / donker), end
   (time / zonsopkomst), Normaal/Vakantie and a remove button; "+ Tijdvak"
   adds one; several slots are allowed. Data format and logic are shared
   (`slots.py`: `slot_part`, `mode_slots`); a slot ending before it starts
   (or at sunrise) runs into the next day.
5. **Situation cards** for paired things (e.g. texts: speakers and Home
   Assistant notification side by side), collapsed with a summary, with a
   live preview and test buttons.
6. **Overview pages**: status chips, quick-control tiles (tap = switch),
   action buttons (Dim · Overnemen · Alles uit), a visual (floor plan),
   then "Straks" (upcoming) and "Wat er gebeurde" (recent, with reason).
   The panel home page (mockup C, Dec 2026) is `vr-settings` with
   `page="home"` (`_renderHomeC`): "Huis nu" (Dec 2026 compact, mockup B:
   meter strip Zon · Net · Huis · Fasen with small split rings, export in
   the sun colour; "Ruimten" = a tile for every room (light on first, then
   by W), optional "Per etage" sections (setting `group_by_floor`), tiles
   with switch icons (bundles amber, switches blue; max 4, else "+n") and
   tap to fold out details + "Ruimte openen" (an open tile spans 2 columns
   when there is room); energy rules with on/off switch, fold out, Bewerken →
   Rules tab via `open-view` detail `tab`; styles `.hb-*`), EV card,
   Today (folds out cost per day) and the Planning 24-hour chart
   (`_renderPlanChart`); events `open-room` / `open-view`. The panel's
   compact Linked card is slotted into the left column under Huis nu
   (`slot="links"`, `.hc-main`). With energy on
   there are no tabs below it any more; without energy the home page is the
   same `vr-settings` page with the same room tiles (no meter strip, no W).
7. **Entity pickers**: always Home Assistant's own `ha-entity-picker`
   (helper `Hpk(hass, {value, include, label, onChange, add})`, which
   falls back to a plain `<select>` only when the element isn't loaded).
   Plain selects stay only for choices that are not entities (a state,
   a phase, a room, a notify service).
8. **Look**: Home Assistant CSS variables with fallbacks, light cards on a
   grey ground, 12 px radii, amber for "on", blue for motion/selection, red
   for alarm. Touch targets ≥ 44 px, real `<button>`s with
   `aria-expanded`/`aria-pressed`, labels on inputs.

9. **Full width**: pages use the whole screen width (no centred max-width
   column). The shared sheet `vrWide` (in `vr-settings` and
   `vr-room-detail`) makes the page a grid of cards, 1–4 columns by width
   (one on phones); header rows, tabs, search, wide views and an opened
   `.grp` span all columns (add `vr-span` to a top-level element that
   should). Inner layouts use `@container` queries on the page (e.g. the
   Energy tabs `.ea-ov/.ea-cost/.ea-use`, room `.ov`). Phone width must stay
   as before.

10. **Tiles (Dec 2026)**: a room is shown only through these named
   tiles (overview: https://claude.ai/artifact/6BnJiDLWbwbrU22GwgdKXK); a new
   screen picks one instead of making its own variant:
   - **Ruimtetegel** (room tile): home page, with and without energy
     (`_renderHomeC` → `tile()`, `.hb-tile`); closed = name, "licht 69%",
     motion, door/smoke, switch icons, W; opened = switches, `_hbScreens`,
     `_hbMore`, device list, today kWh · €, `_hbActs` (Dim · Overnemen ·
     Verbergen), Ruimte openen. Hidden rooms show as tiles under "Verborgen".
     The dashboard room card (`roomcontrol-cards.js` RoomCard) follows it.
   - **Lichtbundeltegel** (`.ov-tile.bt` in the room Overview, `tileHTML` in
     the cards): tap = switch, slide = dim.
   - **Apparaattegel** (`.ov-tile` for a switch / meter / AC, W badge from 1 W).
   - **Apparatenlijst** (device list with W): top 3 + "N andere apparaten"
     (sum W) that folds out to the rest, from 4 devices (Ruimtetegel,
     dashboard room card; Energie → Nu aan: top 6 + the same fold-out line,
     `live_rest.items`). Short name lists show "+n".
   - **Plattegrondvak** (`.lay-room`, FloorplanCard).
   - **Verbruiksrij** (`.eu-room`, UsageCard).
   Shared rules: a room is "on" when any of its lamps is on (`ut`), a light
   that is on never shows 0% (`rcPct`), power always through `rcW`
   (≥ 999.5 W → kW with 1 decimal, below 10 W one decimal; the cards'
   `watts` does the same), devices count from 1 W, names from the HA area.

When the user asks for mockups, make them on a Design canvas first (same
look as above), then build the chosen one in the panel.

## Architecture decisions (ADRs)

`docs/adr/` holds the ADRs. ADR-0001: RoomControl follows Home Assistant's
Integration Quality Scale, target **Platinum** (all rules done or exempt, `test-coverage` included:
95.1% over both test sets). mypy --strict and the coverage floor (95%) run
in CI: new code is fully typed and comes with tests. ADR-0002–0005 list
every rule per tier with RoomControl's state; `custom_components/roomcontrol/
quality_scale.yaml` holds the same state (done / todo / exempt). New code
follows these rules; when a rule's state changes, update the tier ADR and
`quality_scale.yaml` in the same commit.

## Working notes

- Test without a real HA: a headless-browser page that mounts
  `roomcontrol-panel` with a mocked `hass` (states, areas, floors, callWS),
  and Python scripts on a bare `HomeAssistant` instance for backend logic.
- This session type can push the work branch but not tags: GitHub
  (pre-)releases are created by the user in the GitHub UI.
- With every release give a **release title** too ("vX.Y.Z – short name",
  in English) and put it in the release link (`title=` in the URL).
- Release notes are **always in English** (`RELEASE_NOTES.md`, newest
  version on top, and the text given for a GitHub release), even though
  the conversation is in Dutch. Every fix or feature that goes into a
  beta gets a line there.
- **Release notes go in fragments, not in `## Unreleased`:** every PR adds
  its own `changes/<topic>.md` (English, starting with a `### ` heading)
  and does not edit `RELEASE_NOTES.md`, so PRs don't conflict. A follow-up
  PR on the same topic edits that fragment. At a release,
  `python tools/release_notes.py <version> "<name>"` writes the fragments
  into `RELEASE_NOTES.md` and removes them (`changes/README.md`).
- Tests run in parallel (`python tests/run_all.py`, `-j 1` for one at a
  time). CI runs once per PR (pull_request), on pushes only for the
  development branch and tags, and skips changes to only `.md`, `docs/`
  or `changes/`.
- **Always test every panel change at phone width** (360 px, with a
  viewport meta in the test page) as well as wide: nothing may stick out
  of its card, rows wrap instead. Report the phone-width result.
- **WashData** (`washdata.py`, Dec 2026): reads the HACS integration
  `ha_washdata` (config entry `power_sensor`, entity unique ids
  `<entry>_<key>`), links a device to the RoomControl device with the same
  power sensor, `planner.status()["washdata"]` feeds the home tiles
  (`_wdText`/`_wdIcon`, styles `.hb-wd*`) and Planning; never switches off a
  running program; read only (no pause/resume).
- **Use your own sun** (`solar_use.py`, Dec 2026, idea 1 of the smart
  features): `Planner.solar` (SolarUse) works out the good moment now, the
  sun stretches (sun minus `use_profile`) and start / plug-in advice;
  `planner.status()["solar_use"]` feeds the home card (`_renderSolarCard`,
  styles `.su-*`) and the binary sensor `good_moment`; settings
  `energy.solar_use` {min_w, notify} (card `_renderSolarUse`). Advice only.
- **Unusual use** (`unusual.py`, Dec 2026): general setting "unusual" (card
  `unusual` next to Device messages, `_renderUnusual`, texts `un.*`); checks
  base load (energy_meter nights, kept 35 d), standby per device (daily
  snapshot of device_learning standby) and unassigned use per hour
  (energy_meter hours "rest"); one message per episode, mute per device;
  sends through `DeviceWatch._send` (device_notify channels).
- **Screens** (`screens.py`, Dec 2026, mockup B): room option "screens"
  (items with kind zip/venetian/awning/shutter, facing, down; heat / tv /
  always / night / open_at), general setting "screens" (weather sources,
  wind, thresholds). Order: wind > by hand (until sunset) > dark > morning >
  sun on the window + sunny + (too warm via RoomMind | TV glare, asked |
  always). By hand = a cover call not carrying the module's own context, or
  a move without any call. WS `roomcontrol/screens`; panel `_renderScreens`,
  `_scrCard` (room), `_renderScreensGen` (general), styles `.scr-*`.
- **House from the BAG** (`house.py`, Dec 2026, 5.0.0): WS `roomcontrol/house_bag`
  fetches panden + verblijfsobjecten around zone.home at PDOK (OGC API, only on
  the user's button press, NL only: `hsNL`), works out walls (facing, shared
  with a neighbour), the front facade and the plan turn; the panel saves the
  chosen one as general setting `house` {front, front_edge, rotate, outline (m),
  edges, x, y}. Indeling draws it on every floor (`_hsSvg`, card `_hsCard`,
  40 px = 1 m); screens use `side` (front/back/left/right) via `house_front`,
  panel `_scrSide`/`hsFace`. Outside NL the screens keep their own `facing`.
- **Energy history** (`energy_history.py`, Dec 2026, 5.11.0): energy_meter
  days older than KEEP_DAYS (400) move as compact totals (`compact()`) to
  store `roomcontrol.energy_history` (src "rc"), kept `energy.bill.keep_years`
  years (default 10, 0 = always); days RoomControl has nothing for are filled
  once from HA long-term statistics (src "ha": grid/solar, cost from the
  dashboard's cost stats or the contract), button + WS
  `roomcontrol/energy_history_fill`. Read with `EnergyMeter.day()` /
  `day_keys()` (bill, usage); panel card `bill_hist` (`_renderBillHist`, `bh.*`).
- **Phases tab** (`phases.py`, Dec 2026, mockup E on
  https://claude.ai/artifact/Y99nYxdSPdpKvuWGy9n2v2): Energy tab `phases`
  (only with 3 phases); energy_meter day "phase" {L1: total/rest/items
  per hour, peak_w}, kept PARTS_DAYS; `EnergyMeter.phases()` → WS
  `roomcontrol/energy_phases`; panel `_renderEnPh` (group per room / floor /
  device, `_phM`), styles `.fz-*`, texts `fz.*`. Devices count on their
  room's phase; "ac" parts on the outdoor unit's phase, the car on the
  charger's phase.
- **Rooms saved by the panel are merged** (`merge.py`, Dec 2026): `Ie(hass,
  {rooms}, base)` sends the rooms as the page knew them; `set_config` keeps
  what changed elsewhere (per field, alarm clocks per clock). Never save
  rooms without `base`. `roomcontrol/subscribe_config` makes an open page
  reload its rooms.
- **Working agreement:** for a new request or problem, first give an
  analysis (what happens, where in the code) and a proposal (with options
  and a recommendation); build only after the user says so ("bouw").

## Energy management (roadmap)

Mockups A–I are on the Design canvas
https://claude.ai/artifact/MhFGn75eCao84VQkeoZCqq (A dashboard, B planning,
C saving coach, D sun & price + home battery plan, E monitoring & night
mode, F bill & charging, G "does switching off pay?", H settings: energy
contract + home battery + simulation, I device profile / learned use).

Build order agreed with the user (each step: analysis + proposal first):
Done so far: 1 and 2 in 2.3.0 (Nord Pool in 2.3.1), 3, 4 and 4b (learned use → time slots) in 3.0.0, 5a (Energy page → Planning: flexible devices, charging station, CO₂) and 6 (Energy page → Home battery: simulation on the phase sensors checked against the Energy dashboard, linking, strategy, plan) in 3.0.0. 7a (Energy page → Overview: flow now, phases + fuse, rooms now/today, base load, upcoming/recent; energy_meter.py with kWh per room/day and a kWh sensor per room) in 3.0.0. 7b (Energy page → Rekening: month so far, forecast, termijnbedrag, fixed costs, gas from the Energy dashboard) in 3.0.0. 7c (Energy page → Besparen: week costs, waste, tips with Apply/dismiss, going well, cost per room; bundle option idle_off) in 3.0.0. In 3.0.1: the 24-hour chart also on Overview (Phases card removed), and Planning as one overview: battery level and stretch in the chart, "To plan" = battery + car + room switches the user adds (kinds warm / timer / charge / task, keys "sw:<entity>" in energy.plan). In 3.0.2: "Plan on" (price / CO₂) is a general settings card "Plannen" (gs.plan_on), no longer on the Planning tab. Also in 3.0.2: per device "auto" (Automatisch schakelen) instead of Direct/ready time; need.py predicts the ready time per weekday from learned use, hand switch-ons and car unplugging. In 3.0.5: no default ready time; "learning" until the user takes over a suggestion (need_ok = HH:MM per weekday, need.suggestion), sun_run credit for warm + sun. In 3.0.3: plan kind "use" (on during the user's own "slots" + "lead" minutes, off in between; proposal from usage.py windows). In 3.0.7: the Energy page has only Overview and Planning (Saving, Home battery and Bill tabs removed); the home battery is removed (battery.py not started, has_battery ignored). In 3.0.8: Energy tabs Overview · Planning · Rooms (rooms card moved, _renderEnRooms). Room prediction model in 3.0.10 (predict.py; room option "predict": grace/soon/replay/lux/skip; Analysis cards Prediction + Lux sensor; lux response model in light.py, data in learn room "lux"; mockups https://claude.ai/artifact/UdmVNoMSUcbCNbcSRxxyde). In 4.0.0 (first called 3.0.11): Energy tab "Overzicht 2" (chronograph dial, mockup H on https://claude.ai/artifact/5PBXpfYHCKKYSVvWn9JcJe; energy_meter "hours" and "parts" per day, overview2(), _renderEnOv2). Also in 4.0.0: room Heating (RoomMind) card, heating.py (rules on the schedule selector, gas equivalent, room option "heating", general setting "heating"), energy_meter day "heat"; mockups https://claude.ai/artifact/58cEi1rzJsdGrX2LQQrTUN. Also: room heating "devices" (climates, LG ThinQ: fan/swing/horizontal swing/sleep timer number), general heating "outdoor" units split over indoor units (energy_meter day "ac"). Device time slots ("device_slots", with "set"; restored at the end) and schedule helpers edited as time slots in the panel (_htSchedToSlots / _htSlotsToSched, schedule/update); _renderSlots options timeOnly, noHoliday, extra, sum. Outdoor units "mode" meter | phase (estimated like the car: heating.outdoor_split, called from energy.status; part kind "ac" added to rooms; metered_outdoor subtracted from the car estimate). In 4.0.1: the 24-hour chart (_renderPlanChart) with a kW axis left (sun + expected use), a price axis right, tap readout (_plSel); energy_meter.use_profile() (median kWh per hour, last 7 days) in planner status "use_profile"; mockup https://claude.ai/artifact/1joAS4HUUK3h7pZMEvXbnp (D). In 4.0.4: outdoor units estimated via the phase also subtract the unknown phase use learned per hour while the ACs are off (Heating.learn_unknown / unknown_for, store "unknown"). Also 4.0.4: outdoor split by weight (heating.fan_weight; learned watts per unit + "<mode>|<fan>" in Heating.ac_learn while alone), device share_w/outdoor/learned in room_status; Overview AC rows folded (_htQOpen). Still to do: 5b (Zon & prijs tab: own sun use, follow the surplus, negative prices, phase guard).
1. Energy contract (H): dynamic tariffs, feed-in price and costs, net
   metering until a date.
2. Learning devices (I): profile per metered device (standby, running
   power, cycles, programs named by the user, when, trend). Not wanted:
   learning the watts of devices without a meter.
3. Monitoring and night mode (E).
4. Does switching off pay? (G).
5. Planning and sun (B, D).
6. Home battery and simulation (H, D): any battery (number, select+number,
   or scripts), all values set by the user; defaults wear € 0.03/kWh,
   reserve 20 %.
7. Dashboard, coach and bill (A, C, F).
