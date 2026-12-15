/* RoomControl dashboard cards.
 *
 * One file with every RoomControl card for Home Assistant dashboards. The
 * integration loads it itself (frontend.add_extra_js_url), so the cards show
 * up in the card picker ("RoomControl") without adding a resource.
 *
 * Plain custom elements (no build step, no Lit): each card renders HTML into
 * its shadow root when hass changes and skips that while a tile is dragged.
 * Colours come from Home Assistant's theme variables, so light and dark work.
 * Texts: T.en / T.nl (always add both).
 */
(() => {
  if (customElements.get("roomcontrol-bundle-card")) return;

  const DOMAIN = "roomcontrol";

  // ---------------------------------------------------------------- texts
  const T = {
    en: {
      "pick.bundle": "RoomControl light bundle",
      "pick.bundle_d": "One light bundle as a tile: tap to switch, hold and slide to dim.",
      "pick.room": "RoomControl room",
      "pick.room_d": "A room's overview: status, light bundles and Dim · Take over · All off.",
      "pick.bundles": "RoomControl light bundles",
      "pick.bundles_d": "All light bundles of the house (or chosen rooms), per room.",
      "pick.actions": "RoomControl quick buttons",
      "pick.actions_d": "All dim, Vacation, Leave, Home later, All off and your own buttons.",
      "pick.chips": "RoomControl status row",
      "pick.chips_d": "The state of the house in one row of chips.",
      "no_rc": "RoomControl is not loaded.",
      "choose_room": "Choose a room in the card settings.",
      "choose_bundle": "Choose a room and a light bundle in the card settings.",
      "not_found": "Not found: {what}",
      "on": "On",
      "off": "Off",
      "on_pct": "On · {pct}%",
      "n_on": "{n} on",
      "all_off_state": "off",
      "motion": "Motion",
      "motion_ago": "Motion {ago}",
      "no_motion": "No motion",
      "ago_now": "just now",
      "ago_min": "{n} min ago",
      "ago_h": "{n} h ago",
      "dimmed": "Dimmed",
      "manual_until": "By hand until {time}",
      "dim": "Dim",
      "take_over": "Take over",
      "back_auto": "Automatic",
      "all_off": "All off",
      "all_off_sure": "Tap again: all off",
      "bundles_title": "Light bundles",
      "bundles_sum": "{on} of {n} on",
      "no_bundles": "No light bundles.",
      "actions_title": "Quick buttons",
      "b.all_dim": "All dim",
      "b.vacation": "Vacation",
      "b.leave": "Leave",
      "b.late_home": "Home later {name}",
      "b.lock_all": "Lock all",
      "b.all_off": "All off",
      "rooms_on": "{n} rooms on",
      "rooms_on_one": "1 room on",
      "nothing_on": "Everything off",
      "locks": "{n} rooms",
      "locks_one": "1 room",
      "c.lights": "Lights",
      "c.motion": "Motion",
      "c.home": "Home",
      "c.all_dim": "All dim",
      "c.away": "Vacation / leave",
      "c.alarm": "Alarm",
      "chip.lights": "{n} rooms with light",
      "chip.lights_one": "1 room with light",
      "chip.lights_none": "All lights off",
      "chip.motion": "Motion: {rooms}",
      "chip.motion_n": "Motion in {n} rooms",
      "chip.home": "{n} home",
      "chip.home_none": "Nobody home",
      "chip.all_dim_on": "All dim on",
      "chip.all_dim_off": "All dim off",
      "chip.vacation": "Vacation",
      "chip.leave": "Leave",
      "alarm.disarmed": "Alarm off",
      "alarm.armed_home": "Alarm home",
      "alarm.armed_away": "Alarm away",
      "alarm.armed_night": "Alarm night",
      "alarm.armed_vacation": "Alarm vacation",
      "alarm.armed_custom_bypass": "Alarm on",
      "alarm.arming": "Alarm arming",
      "alarm.pending": "Alarm pending",
      "alarm.triggered": "ALARM",
      "alarm.unknown": "Alarm ?",
      "e.room": "Room",
      "e.bundle": "Light bundle",
      "e.name": "Name (optional)",
      "e.show_pct": "Show the percentage",
      "e.show_chips": "Show status chips",
      "e.show_bundles": "Show light bundles",
      "e.show_actions": "Show Dim · Take over · All off",
      "e.show_energy": "Show power and devices",
      "rt.light": "light {v}",
      "rt.light_off": "off",
      "rt.door_open": "{name} open",
      "rt.doors_open": "{n} doors / windows open",
      "rt.smoke": "Smoke!",
      "rt.others": "{n} other devices",
      "rt.others_one": "1 other device",
      "rt.today": "Today {kwh} kWh",
      "e.areas": "Rooms (empty: all)",
      "e.only_on": "Only light bundles that are on",
      "e.title": "Title (optional)",
      "e.buttons": "Buttons",
      "e.entities": "Own buttons (switch, script, scene …)",
      "e.chips": "Chips",
      "e.wrap": "Wrap onto more rows (off: one row you swipe)",
      "e.loading": "Loading RoomControl…",
      "pick.presence": "RoomControl who is home",
      "pick.presence_d": "Who is home, how far away, and the Later home switch.",
      "pick.alarm": "RoomControl alarm",
      "pick.alarm_d": "Alarm state, what comes next, and buttons to switch it.",
      "pick.floorplan": "RoomControl floor plan",
      "pick.floorplan_d": "Your Layout: lit rooms, motion and open doors; tap a room to switch it.",
      "pick.log": "RoomControl log",
      "pick.log_d": "What the lights did and why.",
      "pick.attention": "RoomControl attention points",
      "pick.attention_d": "Smoke, alarm, open window with the air conditioner on, unreachable lamps, low batteries, phase load. Hidden when there is nothing.",
      "pr.title": "Who is home",
      "pr.count": "{n} of {total} home",
      "pr.km": "{km} km",
      "pr.home_since": "home since {time}",
      "pr.away_since": "away since {time}",
      "pr.late": "Later home",
      "pr.home": "Home",
      "pr.away": "Away",
      "pr.none": "No persons found.",
      "al.none": "No alarm panel chosen (RoomControl → General settings → Alarm).",
      "al.next": "next {state} at {time}",
      "al.since": "since {time}",
      "al.choose": "Switch the alarm",
      "al.b_disarmed": "Off",
      "al.b_armed_home": "Home",
      "al.b_armed_night": "Night",
      "al.b_armed_away": "Away",
      "al.b_armed_vacation": "Vacation",
      "al.sure": "Tap again to set {state}",
      "al.all_away": "Nobody home",
      "al.home_n": "{n} home",
      "al.slot": "time slot {name}",
      "fp.none": "No Layout yet. Draw your rooms in RoomControl → Layout.",
      "fp.title": "Floor plan",
      "fp.lit": "{n} rooms lit",
      "fp.lit_one": "1 room lit",
      "fp.open": "door open",
      "fp.legend": "Amber = light on · blue dot = motion · red dashes = door open · hold = open the room",
      "lg.title": "Log",
      "lg.lights": "lights",
      "lg.none": "Nothing happened yet.",
      "lg.more": "Show more",
      "at.title": "Attention",
      "at.none": "Nothing needs attention.",
      "at.k_alarm": "Alarm",
      "at.k_warn": "Warning",
      "at.k_fault": "Fault",
      "at.smoke": "Smoke detected",
      "at.window": "{room}: window open, air conditioner on",
      "at.unavailable": "{room}: {bundle} unreachable",
      "at.unav_n": "{n} of {total} lamps",
      "at.battery": "{name} battery {pct}%",
      "at.b_show": "Show",
      "at.b_ac_off": "Air conditioner off",
      "at.b_open": "Open",
      "at.b_dismiss": "Until tomorrow",
      "e.persons": "Persons (empty: all)",
      "e.show_distance": "Show distance",
      "e.show_late": "Show Later home",
      "e.states": "Buttons",
      "e.tile": "Small tile (state only)",
      "e.floor": "Floor (empty: all)",
      "e.color": "Colour lit rooms",
      "e.tap": "Tap a room",
      "e.tap_toggle": "Switch the light",
      "e.tap_open": "Open the room",
      "e.count": "Number of lines",
      "e.kinds": "What to show",
      "e.hide_empty": "Hide when there is nothing",
      "e.battery_below": "Battery low below (%)",
      "e.max_items": "At most",
      "e.k_smoke": "Smoke",
      "e.k_alarm": "Alarm went off",
      "e.k_window": "Window open, air conditioner on",
      "e.k_unavailable": "Lamps unreachable",
      "e.k_battery": "Low battery",
      "e.k_phase": "Phase almost full",
      "r.walk_ahead": "lit ahead: someone is walking here",
      "r.walk_ahead_miss": "lit ahead, but nobody came",
      "r.departure_sent": "Departure check sent",
      "r.departure_test": "Departure check (test)",
      "r.departure_clear": "Everybody left: everything closed and off",
      "r.departure_remind": "Reminder: still open",
      "r.departure_ignored": "Departure check ignored",
      "r.departure_off": "All off (departure check)",
      "r.sent_departure": "Departure message",
      "r.lux_nobody_home": "nobody home any more (target lux)",
      "r.rule_switch_on": "Switched on by a rule",
      "r.rule_switch_off": "Switched off by a rule",
      "r.rule_switch_failed": "Switching failed",
      "r.rule_release": "Handed back by the rule",
      "r.rule_release_hand": "Switched by hand: the rule lets go",
      "r.rule_release_safety": "Safety: the rule lets go",
      "r.rule_release_gone": "Rule removed: device handed back",
      "r.rule_guard_min_on": "Waits: minimum time on",
      "r.rule_guard_min_off": "Waits: minimum time off",
      "r.rule_guard_max_switches": "Waits: maximum switches an hour",
      "r.rule_surplus": "Surplus: on",
      "r.rule_surplus_wait": "Surplus: waiting",
      "r.rule_surplus_low": "Surplus too low",
      "r.rule_max_reached": "Maximum per day reached",
      "r.rule_no_surplus_sensor": "Surplus unknown",
      "r.rule_price_below": "Price below the limit",
      "r.rule_price_above": "Price above the limit",
      "r.rule_no_price": "No price",
      "r.rule_in_block": "Cheapest stretch started",
      "r.rule_wait_block": "Waiting for the cheapest stretch",
      "r.rule_done": "Stretch done",
      "r.rule_no_prices": "No prices ahead",
      "r.rule_off": "Rule off",
      "r.rule_paused": "Rules paused",
      "r.rule_unknown": "Unknown",
      "r.rule_advice_on": "Advice: would switch on",
      "r.rule_advice_off": "Advice: would switch off",
      "r.alarm_set": "Alarm set",
      "r.alarm_state": "Alarm state changed",
      "r.alarm_set_failed": "Setting the alarm failed",
      "r.alarm_arm_failed": "Alarm did not arm",
      "r.alarm_home_join": "Someone came home",
      "r.alarm_arrive_lights": "Arrival lights on",
      "r.alarm_arrive_lights_off": "Arrival lights off",
      "r.alarm_notify": "Alarm message sent",
      "r.alarm_all_away": "Everybody left: arming after the wait",
      "r.person_home": "Came home",
      "r.person_away": "Left home",
      "r.someone_home": "Someone is home",
      "r.nobody_home_now": "Nobody home any more",
      "r.late_home_on": "Later home on",
      "r.late_home_off": "Later home off",
      "r.vacation_on": "Vacation on",
      "r.vacation_off": "Vacation off",
      "r.leave_on": "Leave on",
      "r.leave_off": "Leave off",
      "r.all_dim_on": "All dim on",
      "r.all_dim_off": "All dim off",
      "r.smoke_detected": "Smoke detected",
      "r.smoke_clear": "All safe: RoomControl takes over again",
      "r.smoke_actions": "Smoke actions",
      "r.smoke_maintenance": "Smoke detector needs attention",
      "r.sent_devices": "Device message",
      "r.sent_doorbell": "Doorbell message",
      "r.sent_ev": "Charging message",
      "r.sent_anomaly": "Unusual activity message",
      "r.sent_smoke": "Smoke message",
      "r.sent_smoke_maint": "Smoke detector maintenance message",
      "r.sent_alarm": "Alarm message",
      "r.doorbell_rang": "Doorbell rang",
      "r.spoken": "Spoken",
      "r.spoken_skipped": "Not spoken",
      "r.spoken_failed": "Speaking failed",
      "r.nspanel_shown": "Shown on NSPanel",
      "r.nspanel_failed": "NSPanel message failed",
      "r.nspanel_none": "No NSPanel to show it on",
      "r.tag_unknown": "Unknown tag scanned",
      "r.tag_refused": "Tag scanned by someone who may not use it",
      "r.tag_run": "Tag action",
      "r.vacuum_moment": "Cleaning moment",
      "r.vacuum_start": "Vacuum start",
      "r.vacuum_start_failed": "Vacuum could not start",
      "r.vacuum_started": "Vacuum started",
      "r.vacuum_started_hand": "Vacuum started (Clean now)",
      "r.vacuum_done": "Vacuum done",
      "r.ev_charging": "Car started charging",
      "r.ev_stopped": "Charging stopped",
      "r.plan_switch_failed": "Planned switching failed",
      "r.prices_fetched": "Prices fetched",
      "r.prices_failed": "Prices could not be fetched",
      "r.sun_failed": "Solar forecast failed",
      "r.sun_empty": "Solar forecast is empty",
      "r.sun_forecast": "Solar forecast for today",
      "r.heating_armed_vacation": "Heating: schedule switched (alarm armed vacation)",
      "r.heating_armed_night": "Heating: schedule switched (alarm armed night)",
      "r.heating_leave": "Heating: schedule switched (leave)",
      "r.heating_disarmed": "Heating: schedule switched (alarm disarmed)",
      "r.heating_slot": "Heating: time slot of the air conditioner starts",
      "r.heating_slot_end": "Heating: time slot of the air conditioner ends (set back)",
      "r.heating_night": "Heating: night settings for the air conditioner (armed home)",
      "r.heating_armed_home": "Heating: schedule switched (alarm armed home)",
      "r.heating_holiday": "Heating: schedule switched (holiday)",
      "r.heating_armed_away": "Heating: schedule switched (alarm armed away)",
      "r.heating_vacation": "Heating: schedule switched (vacation)",
      "r.heating_nobody": "Heating: schedule switched (nobody home)",
      "r.heating_back": "Heating: schedule set back",
      "r.switches_auto_timer": "Off after its time",
      "r.switches_auto_temp": "Off: warm enough",
      "r.switches_auto_window": "Off: window or door open",
      "r.plan_block": "planned stretch",
      "r.plan_wait": "waits for its planned stretch",
      "r.plan_sun": "own sun to spare",
      "r.usage_schedule": "time slots updated to its use",
      "r.switches_slot": "time slot",
      "r.switches_slot_over": "time slot over",
      "r.switches_night": "Night (Armed Home)",
      "r.switches_night_over": "Night over",
      "r.device_done": "device done",
      "r.device_cool_off": "fridge/freezer: no power",
      "r.device_cool_more": "fridge/freezer: more than normal",
      "r.device_forgot": "device forgotten?",
      "r.clock_over": "alarm clock over: the lamps follow the normal rules again",
      "r.media_nobody_home": "Nobody home: media off",
      "r.switches_vacation_home": "Leave",
      "r.switches_vacation_away": "Vacation",
      "r.switches_vacation_over": "Vacation over",
      "r.switches_room_away": "Persons of this room away",
      "r.switches_room_back": "Person of this room home again",
      "r.switches_all_off": "All off",
      "r.switches_armed_away": "Nobody home (Armed Away)",
      "r.switches_nobody_home": "Nobody home",
      "r.switches_back": "Someone home again",
      "r.switches_standby": "Back on in standby: woke by itself, off again",
      "r.motion": "motion",
      "r.time_slot": "time slot",
      "r.time_slot_sun_down": "time slot, sun down",
      "r.time_slot_sun_down_back_on": "time slot, sun down: back on",
      "r.own_times": "time slot started",
      "r.own_times_ended": "time slot ended",
      "r.alarm_off_time_slot_sun_down": "alarm off, time slot, sun down",
      "r.door": "door opened",
      "r.schedule_sun_down": "schedule on, sun down",
      "r.alarm_off_schedule_sun_down": "alarm off, schedule on, sun down",
      "r.schedule_ended": "schedule ended",
      "r.nobody_home": "nobody home",
      "r.no_motion": "no motion (grace period over)",
      "r.alarm_armed_home": "alarm Armed Home",
      "r.alarm_armed_away": "alarm Armed Away",
      "r.lux_dark": "too dark for the target lux",
      "r.lux_nobody": "nobody in the room any more (target lux)",
      "r.hand_set_over": "set by hand: 30 minutes over, RoomControl takes over again",
      "r.lux_bright": "too light, the lamps make no difference",
      "r.lux_brighter": "brighter towards the target lux",
      "r.lux_dimmer": "dimmer towards the target lux",
      "r.alarm_clock": "alarm clock",
      "r.manual_start": "manual control started",
      "r.restart": "Home Assistant restarted: state restored",
      "r.manual_end": "manual control ended",
      "r.manual_control_ended_lights_not_allowed_now": "manual ended: light not allowed now",
      "r.manual_control_ended_motion": "manual ended: motion",
      "r.external_on": "switched on outside RoomControl (switch, app, automation)",
      "r.conditions": "conditions changed",
      "r.schedule": "schedule on",
      "r.arrive": "coming home in the dark (alarm)",
      "r.arrive_wait_over": "coming home: wait time over",
      "r.late_home_arrived": "home later: arrived",
      "r.grace_learned": "grace period adjusted",
      "r.fan_corrected": "fan put back (full control)",
      "r.brightness_learned": "brightness learned",
      "r.replay": "look lived-in",
      "r.replay_end": "look lived-in stopped",
      "r.anomaly_motion": "unusual motion reported",
      "r.anomaly_lights_on": "lamps on long reported",
      "r.brightness_by_hand": "brightness changed by hand",
      "r.restore": "back to automatic",
      "r.door_open": "door opened",
      "r.door_closed": "door closed",
      "r.lock_state_locked": "locked",
      "r.lock_state_unlocked": "unlocked",
      "r.lock_state_open": "open",
      "r.lock_state_jammed": "jammed",
      "r.lock_state_unavailable": "unavailable",
      "r.lock_state_unknown": "unknown",
      "r.lock_time": "locked: lock time",
      "r.lock_away": "locked: nobody home",
      "r.lock_missed": "locked: missed lock time (restart)",
      "r.lock_missed_found": "lock time missed during restart, catching up",
      "r.lock_missed_gave_up": "missed lock time not caught up: lock stayed unavailable",
      "r.lock_unavailable": "lock time, but the lock is unavailable",
      "r.lock_already_locked": "lock time: already locked",
      "r.lock_failed": "locking failed",
      "rw.surplus": "Wants on: surplus {kw} kW",
      "rw.surplus_wait": "Surplus {kw} kW: on from {from} if it lasts",
      "rw.surplus_low": "No wish: surplus {kw} kW is too low",
      "rw.max_reached": "No wish: today's maximum of {max} h is reached",
      "rw.no_surplus_sensor": "No wish: the surplus is unknown (phase sensors)",
      "rw.price_below": "Wants on: price {eur}",
      "rw.price_above": "No wish: price {eur}",
      "rw.no_price": "No wish: no price known",
      "rw.in_block": "Wants on: cheapest stretch {start}–{end} ({eur})",
      "rw.wait_block": "Waits for the cheapest stretch {start}–{end} ({eur})",
      "rw.done": "Done until {until}",
      "rw.no_prices": "No wish: no prices ahead",
      "rw.off": "This rule is off",
      "rw.paused": "All rules are paused",
      "rw.unknown": "Unknown",
      "pick.cost": "RoomControl costs this month",
      "pick.cost_d": "This month so far, the forecast and your advance payment.",
      "pick.usage": "RoomControl use per room",
      "pick.usage_d": "kWh or € per room for a day, week or month.",
      "pick.heatmap": "RoomControl when do you use power",
      "pick.heatmap_d": "Average use per weekday and hour, as a heatmap.",
      "pick.rules": "RoomControl energy rules",
      "pick.rules_d": "What your energy rules do now and what they will do.",
      "pick.climate": "RoomControl air conditioning",
      "pick.climate_d": "All air conditioners: mode, temperature, power, on/off.",
      "co.title": "Costs {month}",
      "co.day": "day {d} of {n}",
      "co.forecast": "expected this month",
      "co.bar_aria": "So far {total}, expected {forecast}",
      "co.termijn": "advance {eur}",
      "co.over": "About {eur} above your advance payment",
      "co.under": "About {eur} below your advance payment",
      "co.elec": "Electricity",
      "co.gas": "Gas",
      "co.fixed": "Fixed costs",
      "us.title": "Use per room",
      "us.period": "Period",
      "us.p_day": "Today",
      "us.p_week": "Week",
      "us.p_month": "Month",
      "us.other": "Other rooms",
      "us.unassigned": "Not assigned",
      "us.none": "No use measured yet.",
      "us.total": "House {kwh} kWh · {eur}",
      "hm.title": "When do you use power?",
      "hm.weeks": "average, last 4 weeks",
      "hm.aria": "Average use per weekday and hour",
      "hm.none": "Not enough days measured yet.",
      "hm.low": "little",
      "hm.high": "a lot",
      "hm.summary": "Busiest hour: {from}–{to}. Busiest day: {day}.",
      "rl.title": "Energy rules",
      "rl.paused": "paused",
      "rl.active": "{n} active",
      "rl.none": "No energy rules yet.",
      "rl.st_auto": "Automatic",
      "rl.st_aact": "Automatic · active now",
      "rl.st_off": "Off",
      "rl.st_adv": "Advice",
      "rl.st_act": "Advice · active now",
      "rl.adv_on": "Advice: switch {dev} on ({rule})",
      "rl.adv_off": "Advice: switch {dev} off ({rule})",
      "cl.title": "Air conditioning",
      "cl.outdoor": "Outdoor units {w}",
      "cl.none": "No air conditioners in RoomControl.",
      "cl.fan": "fan {fan}",
      "cl.target": "target {t}",
      "cl.cool": "Cooling",
      "cl.heat": "Heating",
      "cl.dry": "Drying",
      "cl.fan_only": "Fan",
      "cl.auto": "Auto",
      "cl.heat_cool": "Heat/cool",
      "e.show_termijn": "Show the advance payment",
      "e.show_split": "Show electricity, gas and fixed costs",
      "e.period": "Period",
      "e.max_rooms": "Number of rooms",
      "e.unit": "Show",
      "e.show_rest": "Show 'Not assigned'",
      "e.show_summary": "Show the summary",
      "e.only_active": "Only active and planned rules",
      "e.max": "Number of rules",
      "e.show_watts": "Show power",
      "e.show_outdoor": "Show the outdoor units",
      "pick.energy-flow": "RoomControl energy now",
      "pick.energy-flow_d": "Where your power comes from and goes now: sun, house, grid, car, phases.",
      "pick.energy-today": "RoomControl energy today",
      "pick.energy-today_d": "Today's cost, kWh, share from the sun and use per hour.",
      "pick.solar": "RoomControl solar panels",
      "pick.solar_d": "Solar now and today, made and expected per hour.",
      "pick.price": "RoomControl electricity price",
      "pick.price_d": "Price per hour for the next 24 hours, cheapest and dearest hours.",
      "pick.ev": "RoomControl car charging",
      "pick.ev_d": "Is the car charging, battery level, full at, planned charging.",
      "en.not_set": "Set up energy first (RoomControl → General settings → Energy).",
      "en.sun": "Sun",
      "en.house": "House",
      "en.to_grid": "To grid",
      "en.from_grid": "From grid",
      "en.car": "Car",
      "en.car_now": "{name} charging · {w}",
      "en.phases": "Phases",
      "en.phases_fuse": "Phases · main fuse {a} A",
      "en.fuse_warn": "{phase} nearly full: {a} A",
      "en.flow_aria": "Sun {sun}, house {house}, grid {grid}",
      "en.now_title": "Energy now",
      "en.today": "Today",
      "en.cost_so_far": "cost so far",
      "en.used": "used",
      "en.from_sun": "from the sun",
      "en.returned": "returned",
      "en.more_than_yday": "{kwh} kWh more than yesterday",
      "en.less_than_yday": "{kwh} kWh less than yesterday",
      "en.src_aria": "Sun {sun} kWh, grid {grid} kWh, returned {back} kWh",
      "en.lg_sun": "From sun {kwh} kWh",
      "en.lg_grid": "From grid {kwh} kWh",
      "en.lg_back": "Returned {kwh} kWh",
      "en.hours_aria": "Use per hour today",
      "en.expected": "expected",
      "en.made": "made",
      "en.no_solar": "No solar panels set up in RoomControl.",
      "en.solar": "Solar panels",
      "en.now_pct": "now ({pct}% of peak)",
      "en.now": "now",
      "en.today_expected": "today, expected {kwh}",
      "en.sun_aria": "Solar per hour today: made and expected",
      "en.next24_sun": "Next 24 hours: {kwh} kWh expected.",
      "en.no_prices": "No prices: set up your energy contract or Nord Pool in RoomControl.",
      "en.price": "Electricity price",
      "en.now_price": "Now",
      "en.price_aria": "Price per hour, next 24 hours",
      "en.cheapest": "cheapest",
      "en.dearest": "dearest",
      "en.negative": "Negative price ahead: using power earns money",
      "ev.not_set": "No car charging set up in RoomControl.",
      "ev.phase": "phase",
      "ev.kwh_of": "{kwh} of {total} kWh",
      "ev.full_at": "full at {time}",
      "ev.since": "since {time}: {kwh} kWh",
      "ev.cost": "cost {eur}",
      "ev.plugged": "plugged in",
      "ev.unplugged": "not plugged in",
      "ev.charging": "{name} charging · {kw}",
      "ev.not_charging": "{name} not charging",
      "ev.battery": "Battery",
      "ev.planned": "Planned: charging {from}–{to}",
      "e.show_phases": "Show the phases",
      "e.big": "Big number",
      "e.big_cost": "Cost",
      "e.big_kwh": "kWh",
      "e.show_chart": "Show the chart",
      "e.peak_kw": "Peak power (kWp, optional)",
      "e.show_next": "Show the next 24 hours",
      "e.block_hours": "Hours per block",
      "e.blocks": "Number of cheap blocks",
      "e.show_dear": "Show the dearest block",
      "e.show_plan": "Show planned charging",
    },
    nl: {
      "pick.bundle": "RoomControl lichtbundel",
      "pick.bundle_d": "Eén lichtbundel als tegel: tik om te schakelen, houd vast en schuif om te dimmen.",
      "pick.room": "RoomControl ruimte",
      "pick.room_d": "Het overzicht van een ruimte: status, lichtbundels en Dim · Overnemen · Alles uit.",
      "pick.bundles": "RoomControl lichtbundels",
      "pick.bundles_d": "Alle lichtbundels van het huis (of gekozen ruimten), per ruimte.",
      "pick.actions": "RoomControl snelknoppen",
      "pick.actions_d": "Alles dim, Vakantie, Verlof, Later thuis, Alles uit en eigen knoppen.",
      "pick.chips": "RoomControl statusregel",
      "pick.chips_d": "De stand van het huis in één regel chips.",
      "no_rc": "RoomControl is niet geladen.",
      "choose_room": "Kies een ruimte in de kaartinstellingen.",
      "choose_bundle": "Kies een ruimte en een lichtbundel in de kaartinstellingen.",
      "not_found": "Niet gevonden: {what}",
      "on": "Aan",
      "off": "Uit",
      "on_pct": "Aan · {pct}%",
      "n_on": "{n} aan",
      "all_off_state": "uit",
      "motion": "Beweging",
      "motion_ago": "Beweging {ago}",
      "no_motion": "Geen beweging",
      "ago_now": "net",
      "ago_min": "{n} min geleden",
      "ago_h": "{n} uur geleden",
      "dimmed": "Gedimd",
      "manual_until": "Met de hand tot {time}",
      "dim": "Dim",
      "take_over": "Overnemen",
      "back_auto": "Automatisch",
      "all_off": "Alles uit",
      "all_off_sure": "Tik nog eens: alles uit",
      "bundles_title": "Lichtbundels",
      "bundles_sum": "{on} van {n} aan",
      "no_bundles": "Geen lichtbundels.",
      "actions_title": "Snelknoppen",
      "b.all_dim": "Alles dim",
      "b.vacation": "Vakantie",
      "b.leave": "Verlof",
      "b.late_home": "Later thuis {name}",
      "b.lock_all": "Alles op slot",
      "b.all_off": "Alles uit",
      "rooms_on": "{n} ruimten aan",
      "rooms_on_one": "1 ruimte aan",
      "nothing_on": "Alles is uit",
      "locks": "{n} ruimten",
      "locks_one": "1 ruimte",
      "c.lights": "Licht",
      "c.motion": "Beweging",
      "c.home": "Thuis",
      "c.all_dim": "Alles dim",
      "c.away": "Vakantie / verlof",
      "c.alarm": "Alarm",
      "chip.lights": "{n} ruimten met licht",
      "chip.lights_one": "1 ruimte met licht",
      "chip.lights_none": "Alle lampen uit",
      "chip.motion": "Beweging: {rooms}",
      "chip.motion_n": "Beweging in {n} ruimten",
      "chip.home": "{n} thuis",
      "chip.home_none": "Niemand thuis",
      "chip.all_dim_on": "Alles dim aan",
      "chip.all_dim_off": "Alles dim uit",
      "chip.vacation": "Vakantie",
      "chip.leave": "Verlof",
      "alarm.disarmed": "Alarm uit",
      "alarm.armed_home": "Alarm thuis",
      "alarm.armed_away": "Alarm weg",
      "alarm.armed_night": "Alarm nacht",
      "alarm.armed_vacation": "Alarm vakantie",
      "alarm.armed_custom_bypass": "Alarm aan",
      "alarm.arming": "Alarm gaat aan",
      "alarm.pending": "Alarm wacht",
      "alarm.triggered": "ALARM",
      "alarm.unknown": "Alarm ?",
      "e.room": "Ruimte",
      "e.bundle": "Lichtbundel",
      "e.name": "Naam (optioneel)",
      "e.show_pct": "Percentage tonen",
      "e.show_chips": "Statuschips tonen",
      "e.show_bundles": "Lichtbundels tonen",
      "e.show_actions": "Dim · Overnemen · Alles uit tonen",
      "e.show_energy": "Vermogen en apparaten tonen",
      "rt.light": "licht {v}",
      "rt.light_off": "uit",
      "rt.door_open": "{name} open",
      "rt.doors_open": "{n} deuren / ramen open",
      "rt.smoke": "Rook!",
      "rt.others": "{n} andere apparaten",
      "rt.others_one": "1 ander apparaat",
      "rt.today": "Vandaag {kwh} kWh",
      "e.areas": "Ruimten (leeg: alle)",
      "e.only_on": "Alleen lichtbundels die aan zijn",
      "e.title": "Titel (optioneel)",
      "e.buttons": "Knoppen",
      "e.entities": "Eigen knoppen (schakelaar, script, scène …)",
      "e.chips": "Chips",
      "e.wrap": "Doorlopen op meer regels (uit: één regel om te vegen)",
      "e.loading": "RoomControl laden…",
      "pick.presence": "RoomControl wie is thuis",
      "pick.presence_d": "Wie er thuis is, hoe ver weg, en de schakelaar Later thuis.",
      "pick.alarm": "RoomControl alarm",
      "pick.alarm_d": "Alarmstand, wat er straks gebeurt, en knoppen om te schakelen.",
      "pick.floorplan": "RoomControl plattegrond",
      "pick.floorplan_d": "Je Indeling: ruimten met licht aan, beweging en open deuren; tik een ruimte om te schakelen.",
      "pick.log": "RoomControl logboek",
      "pick.log_d": "Wat het licht deed en waarom.",
      "pick.attention": "RoomControl aandachtspunten",
      "pick.attention_d": "Rook, alarm, raam open met airco aan, onbereikbare lampen, lege batterijen, fasebelasting. Verborgen als er niets is.",
      "pr.title": "Wie is thuis",
      "pr.count": "{n} van {total} thuis",
      "pr.km": "{km} km",
      "pr.home_since": "thuis sinds {time}",
      "pr.away_since": "weg sinds {time}",
      "pr.late": "Later thuis",
      "pr.home": "Thuis",
      "pr.away": "Weg",
      "pr.none": "Geen personen gevonden.",
      "al.none": "Geen alarmpaneel gekozen (RoomControl → Algemene instellingen → Alarm).",
      "al.next": "straks {state} om {time}",
      "al.since": "sinds {time}",
      "al.choose": "Alarm schakelen",
      "al.b_disarmed": "Uit",
      "al.b_armed_home": "Thuis",
      "al.b_armed_night": "Nacht",
      "al.b_armed_away": "Weg",
      "al.b_armed_vacation": "Vakantie",
      "al.sure": "Tik nog eens voor {state}",
      "al.all_away": "Niemand thuis",
      "al.home_n": "{n} thuis",
      "al.slot": "tijdvak {name}",
      "fp.none": "Nog geen Indeling. Teken je ruimten in RoomControl → Indeling.",
      "fp.title": "Plattegrond",
      "fp.lit": "{n} ruimten licht aan",
      "fp.lit_one": "1 ruimte licht aan",
      "fp.open": "deur open",
      "fp.legend": "Amber = licht aan · blauwe stip = beweging · rode streepjes = deur open · vasthouden = ruimte openen",
      "lg.title": "Logboek",
      "lg.lights": "licht",
      "lg.none": "Nog niets gebeurd.",
      "lg.more": "Meer tonen",
      "at.title": "Aandachtspunten",
      "at.none": "Niets vraagt aandacht.",
      "at.k_alarm": "Alarm",
      "at.k_warn": "Let op",
      "at.k_fault": "Storing",
      "at.smoke": "Rook gedetecteerd",
      "at.window": "{room}: raam open, airco aan",
      "at.unavailable": "{room}: {bundle} onbereikbaar",
      "at.unav_n": "{n} van {total} lampen",
      "at.battery": "{name} batterij {pct}%",
      "at.b_show": "Tonen",
      "at.b_ac_off": "Airco uit",
      "at.b_open": "Openen",
      "at.b_dismiss": "Tot morgen",
      "e.persons": "Personen (leeg: alle)",
      "e.show_distance": "Afstand tonen",
      "e.show_late": "Later thuis tonen",
      "e.states": "Knoppen",
      "e.tile": "Kleine tegel (alleen stand)",
      "e.floor": "Verdieping (leeg: alle)",
      "e.color": "Ruimten met licht kleuren",
      "e.tap": "Tik op een ruimte",
      "e.tap_toggle": "Licht schakelen",
      "e.tap_open": "Ruimte openen",
      "e.count": "Aantal regels",
      "e.kinds": "Wat tonen",
      "e.hide_empty": "Verbergen als er niets is",
      "e.battery_below": "Batterij laag onder (%)",
      "e.max_items": "Hoogstens",
      "e.k_smoke": "Rook",
      "e.k_alarm": "Alarm afgegaan",
      "e.k_window": "Raam open, airco aan",
      "e.k_unavailable": "Lampen onbereikbaar",
      "e.k_battery": "Batterij bijna leeg",
      "e.k_phase": "Fase bijna vol",
      "r.walk_ahead": "vooruit aan: er loopt iemand hierheen",
      "r.walk_ahead_miss": "vooruit aan, maar niemand kwam",
      "r.departure_sent": "Vertrekcheck verstuurd",
      "r.departure_test": "Vertrekcheck (test)",
      "r.departure_clear": "Iedereen weg: alles dicht en uit",
      "r.departure_remind": "Herinnering: staat nog open",
      "r.departure_ignored": "Vertrekcheck genegeerd",
      "r.departure_off": "Alles uit (vertrekcheck)",
      "r.sent_departure": "Vertrekbericht",
      "r.lux_nobody_home": "niemand meer thuis (doel-lux)",
      "r.rule_switch_on": "Aangezet door een regel",
      "r.rule_switch_off": "Uitgezet door een regel",
      "r.rule_switch_failed": "Schakelen mislukt",
      "r.rule_release": "Teruggegeven door de regel",
      "r.rule_release_hand": "Met de hand geschakeld: de regel laat los",
      "r.rule_release_safety": "Veiligheid: de regel laat los",
      "r.rule_release_gone": "Regel weg: apparaat teruggegeven",
      "r.rule_guard_min_on": "Wacht: minimale tijd aan",
      "r.rule_guard_min_off": "Wacht: minimale tijd uit",
      "r.rule_guard_max_switches": "Wacht: maximum schakelingen per uur",
      "r.rule_surplus": "Overschot: aan",
      "r.rule_surplus_wait": "Overschot: wacht",
      "r.rule_surplus_low": "Overschot te laag",
      "r.rule_max_reached": "Maximum per dag bereikt",
      "r.rule_no_surplus_sensor": "Overschot onbekend",
      "r.rule_price_below": "Prijs onder de grens",
      "r.rule_price_above": "Prijs boven de grens",
      "r.rule_no_price": "Geen prijs",
      "r.rule_in_block": "Goedkoopste blok begonnen",
      "r.rule_wait_block": "Wacht op het goedkoopste blok",
      "r.rule_done": "Blok klaar",
      "r.rule_no_prices": "Geen prijzen vooruit",
      "r.rule_off": "Regel uit",
      "r.rule_paused": "Regels gepauzeerd",
      "r.rule_unknown": "Onbekend",
      "r.rule_advice_on": "Advies: zou aanzetten",
      "r.rule_advice_off": "Advies: zou uitzetten",
      "r.alarm_set": "Alarm gezet",
      "r.alarm_state": "Alarmstand veranderd",
      "r.alarm_set_failed": "Alarm zetten mislukt",
      "r.alarm_arm_failed": "Alarm is niet ingeschakeld",
      "r.alarm_home_join": "Iemand kwam thuis",
      "r.alarm_arrive_lights": "Thuiskomstlicht aan",
      "r.alarm_arrive_lights_off": "Thuiskomstlicht uit",
      "r.alarm_notify": "Alarmbericht verstuurd",
      "r.alarm_all_away": "Iedereen weg: inschakelen na de wachttijd",
      "r.person_home": "Thuisgekomen",
      "r.person_away": "Van huis weg",
      "r.someone_home": "Er is iemand thuis",
      "r.nobody_home_now": "Niemand meer thuis",
      "r.late_home_on": "Later thuis aan",
      "r.late_home_off": "Later thuis uit",
      "r.vacation_on": "Vakantie aan",
      "r.vacation_off": "Vakantie uit",
      "r.leave_on": "Verlof aan",
      "r.leave_off": "Verlof uit",
      "r.all_dim_on": "Alles dim aan",
      "r.all_dim_off": "Alles dim uit",
      "r.smoke_detected": "Rook gedetecteerd",
      "r.smoke_clear": "Alles veilig: RoomControl neemt het weer over",
      "r.smoke_actions": "Acties bij rook",
      "r.smoke_maintenance": "Rookmelder heeft aandacht nodig",
      "r.sent_devices": "Apparaatbericht",
      "r.sent_doorbell": "Deurbelbericht",
      "r.sent_ev": "Laadbericht",
      "r.sent_anomaly": "Bericht ongewone activiteit",
      "r.sent_smoke": "Rookbericht",
      "r.sent_smoke_maint": "Bericht onderhoud rookmelder",
      "r.sent_alarm": "Alarmbericht",
      "r.doorbell_rang": "Deurbel ging",
      "r.spoken": "Omgeroepen",
      "r.spoken_skipped": "Niet omgeroepen",
      "r.spoken_failed": "Omroepen mislukt",
      "r.nspanel_shown": "Getoond op NSPanel",
      "r.nspanel_failed": "NSPanel-bericht mislukt",
      "r.nspanel_none": "Geen NSPanel om het op te tonen",
      "r.tag_unknown": "Onbekende tag gescand",
      "r.tag_refused": "Tag gescand door iemand die hem niet mag gebruiken",
      "r.tag_run": "Tag-actie",
      "r.vacuum_moment": "Schoonmaakmoment",
      "r.vacuum_start": "Stofzuiger starten",
      "r.vacuum_start_failed": "Stofzuiger kon niet starten",
      "r.vacuum_started": "Stofzuiger gestart",
      "r.vacuum_started_hand": "Stofzuiger gestart (Nu schoonmaken)",
      "r.vacuum_done": "Stofzuiger klaar",
      "r.ev_charging": "Auto begon met laden",
      "r.ev_stopped": "Laden gestopt",
      "r.plan_switch_failed": "Gepland schakelen mislukt",
      "r.prices_fetched": "Prijzen opgehaald",
      "r.prices_failed": "Prijzen konden niet worden opgehaald",
      "r.sun_failed": "Zonneverwachting mislukt",
      "r.sun_empty": "Zonneverwachting is leeg",
      "r.sun_forecast": "Zonneverwachting voor vandaag",
      "r.heating_armed_vacation": "Verwarming: schema gewisseld (alarm Armed Vacation)",
      "r.heating_armed_night": "Verwarming: schema gewisseld (alarm Armed Night)",
      "r.heating_leave": "Verwarming: schema gewisseld (verlof)",
      "r.heating_disarmed": "Verwarming: schema gewisseld (alarm uit)",
      "r.heating_slot": "Verwarming: tijdvak van de airco begint",
      "r.heating_slot_end": "Verwarming: tijdvak van de airco eindigt (teruggezet)",
      "r.heating_night": "Verwarming: nachtstand voor de airco (Armed Home)",
      "r.heating_armed_home": "Verwarming: schema gewisseld (alarm Armed Home)",
      "r.heating_holiday": "Verwarming: schema gewisseld (feestdag)",
      "r.heating_armed_away": "Verwarming: schema gewisseld (alarm afwezig)",
      "r.heating_vacation": "Verwarming: schema gewisseld (vakantie)",
      "r.heating_nobody": "Verwarming: schema gewisseld (niemand thuis)",
      "r.heating_back": "Verwarming: schema teruggezet",
      "r.switches_auto_timer": "Uit na zijn tijd",
      "r.switches_auto_temp": "Uit: warm genoeg",
      "r.switches_auto_window": "Uit: raam of deur open",
      "r.plan_block": "gepland blok",
      "r.plan_wait": "wacht op zijn geplande blok",
      "r.plan_sun": "eigen zon over",
      "r.usage_schedule": "tijdvakken bijgewerkt naar het gebruik",
      "r.switches_slot": "tijdvak",
      "r.switches_slot_over": "tijdvak voorbij",
      "r.switches_night": "Nacht (Armed Home)",
      "r.switches_night_over": "Nacht voorbij",
      "r.device_done": "apparaat klaar",
      "r.device_cool_off": "koelkast/vriezer: geen stroom",
      "r.device_cool_more": "koelkast/vriezer: meer dan normaal",
      "r.device_forgot": "apparaat vergeten?",
      "r.clock_over": "wekker voorbij: de lampen volgen weer de gewone regels",
      "r.media_nobody_home": "Niemand thuis: media uit",
      "r.switches_vacation_home": "Verlof",
      "r.switches_vacation_away": "Vakantie",
      "r.switches_vacation_over": "Vakantie voorbij",
      "r.switches_room_away": "Personen van deze ruimte weg",
      "r.switches_room_back": "Persoon van deze ruimte weer thuis",
      "r.switches_all_off": "Alles uit",
      "r.switches_armed_away": "Niemand thuis (Armed Away)",
      "r.switches_nobody_home": "Niemand thuis",
      "r.switches_back": "Weer iemand thuis",
      "r.switches_standby": "Weer aan in stand-by: vanzelf aangegaan, weer uit",
      "r.motion": "beweging",
      "r.time_slot": "tijdvak",
      "r.time_slot_sun_down": "tijdvak, zon onder",
      "r.time_slot_sun_down_back_on": "tijdvak, zon onder: weer aan",
      "r.own_times": "tijdvak begint",
      "r.own_times_ended": "tijdvak afgelopen",
      "r.alarm_off_time_slot_sun_down": "alarm uit, tijdvak, zon onder",
      "r.door": "deur open",
      "r.schedule_sun_down": "schema aan, zon onder",
      "r.alarm_off_schedule_sun_down": "alarm uit, schema aan, zon onder",
      "r.schedule_ended": "schema afgelopen",
      "r.nobody_home": "niemand thuis",
      "r.no_motion": "geen beweging (grace period voorbij)",
      "r.alarm_armed_home": "alarm Armed Home",
      "r.alarm_armed_away": "alarm Armed Away",
      "r.lux_dark": "te donker voor de doel-lux",
      "r.lux_nobody": "niemand meer in de ruimte (doel-lux)",
      "r.hand_set_over": "met de hand ingesteld: 30 minuten voorbij, RoomControl neemt het weer over",
      "r.lux_bright": "te licht, lampen hebben geen effect",
      "r.lux_brighter": "feller naar de doel-lux",
      "r.lux_dimmer": "zachter naar de doel-lux",
      "r.alarm_clock": "wekker",
      "r.manual_start": "handmatige controle gestart",
      "r.restart": "Home Assistant herstart: stand teruggezet",
      "r.manual_end": "handmatige controle afgelopen",
      "r.manual_control_ended_lights_not_allowed_now": "handmatig afgelopen: licht mag nu niet",
      "r.manual_control_ended_motion": "handmatig afgelopen: beweging",
      "r.external_on": "aangezet buiten RoomControl om (schakelaar, app, automatisering)",
      "r.conditions": "omstandigheden veranderd",
      "r.schedule": "schema aan",
      "r.arrive": "thuiskomst in het donker (alarm)",
      "r.arrive_wait_over": "thuiskomst: wachttijd voorbij",
      "r.late_home_arrived": "later thuis: aangekomen",
      "r.grace_learned": "grace period aangepast",
      "r.fan_corrected": "ventilator teruggezet (volledige controle)",
      "r.brightness_learned": "helderheid geleerd",
      "r.replay": "bewoond lijken",
      "r.replay_end": "bewoond lijken gestopt",
      "r.anomaly_motion": "ongewone beweging gemeld",
      "r.anomaly_lights_on": "lampen lang aan gemeld",
      "r.brightness_by_hand": "helderheid met de hand aangepast",
      "r.restore": "terug naar automatisch",
      "r.door_open": "deur open",
      "r.door_closed": "deur dicht",
      "r.lock_state_locked": "op slot",
      "r.lock_state_unlocked": "van het slot",
      "r.lock_state_open": "open",
      "r.lock_state_jammed": "klemt",
      "r.lock_state_unavailable": "niet bereikbaar",
      "r.lock_state_unknown": "onbekend",
      "r.lock_time": "op slot gedaan: sluittijd",
      "r.lock_away": "op slot gedaan: niemand thuis",
      "r.lock_missed": "op slot gedaan: gemiste sluittijd (herstart)",
      "r.lock_missed_found": "sluittijd gemist tijdens herstart, wordt ingehaald",
      "r.lock_missed_gave_up": "gemiste sluittijd niet ingehaald: slot bleef onbereikbaar",
      "r.lock_unavailable": "sluittijd, maar het slot is niet bereikbaar",
      "r.lock_already_locked": "sluittijd: al op slot",
      "r.lock_failed": "op slot doen mislukt",
      "rw.surplus": "Wil aan: overschot {kw} kW",
      "rw.surplus_wait": "Overschot {kw} kW: aan vanaf {from} als het blijft",
      "rw.surplus_low": "Geen wens: overschot {kw} kW is te laag",
      "rw.max_reached": "Geen wens: het maximum van {max} u is vandaag bereikt",
      "rw.no_surplus_sensor": "Geen wens: het overschot is onbekend (fasesensoren)",
      "rw.price_below": "Wil aan: prijs {eur}",
      "rw.price_above": "Geen wens: prijs {eur}",
      "rw.no_price": "Geen wens: geen prijs bekend",
      "rw.in_block": "Wil aan: goedkoopste blok {start}–{end} ({eur})",
      "rw.wait_block": "Wacht op het goedkoopste blok {start}–{end} ({eur})",
      "rw.done": "Klaar tot {until}",
      "rw.no_prices": "Geen wens: geen prijzen vooruit",
      "rw.off": "Deze regel staat uit",
      "rw.paused": "Alle regels zijn gepauzeerd",
      "rw.unknown": "Onbekend",
      "pick.cost": "RoomControl kosten deze maand",
      "pick.cost_d": "Deze maand tot nu, de verwachting en je termijnbedrag.",
      "pick.usage": "RoomControl verbruik per ruimte",
      "pick.usage_d": "kWh of € per ruimte over een dag, week of maand.",
      "pick.heatmap": "RoomControl wanneer verbruik je",
      "pick.heatmap_d": "Gemiddeld verbruik per weekdag en uur, als heatmap.",
      "pick.rules": "RoomControl energieregels",
      "pick.rules_d": "Wat je energieregels nu doen en straks gaan doen.",
      "pick.climate": "RoomControl airco",
      "pick.climate_d": "Alle airco's: stand, temperatuur, vermogen, aan/uit.",
      "co.title": "Kosten {month}",
      "co.day": "dag {d} van {n}",
      "co.forecast": "verwacht deze maand",
      "co.bar_aria": "Tot nu {total}, verwacht {forecast}",
      "co.termijn": "termijn {eur}",
      "co.over": "Ongeveer {eur} boven je termijnbedrag",
      "co.under": "Ongeveer {eur} onder je termijnbedrag",
      "co.elec": "Stroom",
      "co.gas": "Gas",
      "co.fixed": "Vaste kosten",
      "us.title": "Verbruik per ruimte",
      "us.period": "Periode",
      "us.p_day": "Vandaag",
      "us.p_week": "Week",
      "us.p_month": "Maand",
      "us.other": "Overige ruimten",
      "us.unassigned": "Niet toegewezen",
      "us.none": "Nog geen verbruik gemeten.",
      "us.total": "Huis {kwh} kWh · {eur}",
      "hm.title": "Wanneer verbruik je?",
      "hm.weeks": "gemiddeld, laatste 4 weken",
      "hm.aria": "Gemiddeld verbruik per weekdag en uur",
      "hm.none": "Nog niet genoeg dagen gemeten.",
      "hm.low": "weinig",
      "hm.high": "veel",
      "hm.summary": "Drukste uur: {from}–{to}. Drukste dag: {day}.",
      "rl.title": "Door energieregels gestuurd",
      "rl.paused": "gepauzeerd",
      "rl.active": "{n} actief",
      "rl.none": "Nog geen energieregels.",
      "rl.st_auto": "Automatisch",
      "rl.st_aact": "Automatisch · nu actief",
      "rl.st_off": "Uit",
      "rl.st_adv": "Advies",
      "rl.st_act": "Advies · nu actief",
      "rl.adv_on": "Advies: zet {dev} aan ({rule})",
      "rl.adv_off": "Advies: zet {dev} uit ({rule})",
      "cl.title": "Airco",
      "cl.outdoor": "Buitenunits {w}",
      "cl.none": "Geen airco's in RoomControl.",
      "cl.fan": "ventilator {fan}",
      "cl.target": "doel {t}",
      "cl.cool": "Koelen",
      "cl.heat": "Verwarmen",
      "cl.dry": "Drogen",
      "cl.fan_only": "Ventilator",
      "cl.auto": "Auto",
      "cl.heat_cool": "Verwarmen/koelen",
      "e.show_termijn": "Termijnbedrag tonen",
      "e.show_split": "Stroom, gas en vaste kosten tonen",
      "e.period": "Periode",
      "e.max_rooms": "Aantal ruimten",
      "e.unit": "Tonen in",
      "e.show_rest": "'Niet toegewezen' tonen",
      "e.show_summary": "Samenvatting tonen",
      "e.only_active": "Alleen actieve en geplande regels",
      "e.max": "Aantal regels",
      "e.show_watts": "Vermogen tonen",
      "e.show_outdoor": "Buitenunits tonen",
      "pick.energy-flow": "RoomControl energie nu",
      "pick.energy-flow_d": "Waar je stroom nu vandaan komt en heen gaat: zon, huis, net, auto, fasen.",
      "pick.energy-today": "RoomControl energie vandaag",
      "pick.energy-today_d": "Kosten, kWh, aandeel zon en verbruik per uur van vandaag.",
      "pick.solar": "RoomControl zonnepanelen",
      "pick.solar_d": "Zon nu en vandaag, opgewekt en verwacht per uur.",
      "pick.price": "RoomControl stroomprijs",
      "pick.price_d": "Prijs per uur voor de komende 24 uur, goedkoopste en duurste uren.",
      "pick.ev": "RoomControl auto laden",
      "pick.ev_d": "Laadt de auto, accuniveau, vol om, gepland laden.",
      "en.not_set": "Stel eerst energie in (RoomControl → Algemene instellingen → Energie).",
      "en.sun": "Zon",
      "en.house": "Huis",
      "en.to_grid": "Naar net",
      "en.from_grid": "Van net",
      "en.car": "Auto",
      "en.car_now": "{name} laadt · {w}",
      "en.phases": "Fasen",
      "en.phases_fuse": "Fasen · hoofdzekering {a} A",
      "en.fuse_warn": "{phase} bijna vol: {a} A",
      "en.flow_aria": "Zon {sun}, huis {house}, net {grid}",
      "en.now_title": "Energie nu",
      "en.today": "Vandaag",
      "en.cost_so_far": "kosten tot nu",
      "en.used": "verbruikt",
      "en.from_sun": "van de zon",
      "en.returned": "teruggeleverd",
      "en.more_than_yday": "{kwh} kWh meer dan gisteren",
      "en.less_than_yday": "{kwh} kWh minder dan gisteren",
      "en.src_aria": "Zon {sun} kWh, net {grid} kWh, teruggeleverd {back} kWh",
      "en.lg_sun": "Van zon {kwh} kWh",
      "en.lg_grid": "Van net {kwh} kWh",
      "en.lg_back": "Teruggeleverd {kwh} kWh",
      "en.hours_aria": "Verbruik per uur vandaag",
      "en.expected": "verwacht",
      "en.made": "opgewekt",
      "en.no_solar": "Geen zonnepanelen ingesteld in RoomControl.",
      "en.solar": "Zonnepanelen",
      "en.now_pct": "nu ({pct}% van piek)",
      "en.now": "nu",
      "en.today_expected": "vandaag, verwacht {kwh}",
      "en.sun_aria": "Zon per uur vandaag: opgewekt en verwacht",
      "en.next24_sun": "Komende 24 uur: {kwh} kWh verwacht.",
      "en.no_prices": "Geen prijzen: stel je energiecontract of Nord Pool in bij RoomControl.",
      "en.price": "Stroomprijs",
      "en.now_price": "Nu",
      "en.price_aria": "Prijs per uur, komende 24 uur",
      "en.cheapest": "goedkoopst",
      "en.dearest": "duurst",
      "en.negative": "Negatieve prijs op komst: verbruiken levert geld op",
      "ev.not_set": "Geen auto laden ingesteld in RoomControl.",
      "ev.phase": "fase",
      "ev.kwh_of": "{kwh} van {total} kWh",
      "ev.full_at": "vol om {time}",
      "ev.since": "sinds {time}: {kwh} kWh",
      "ev.cost": "kosten {eur}",
      "ev.plugged": "stekker erin",
      "ev.unplugged": "stekker eruit",
      "ev.charging": "{name} laadt · {kw}",
      "ev.not_charging": "{name} laadt niet",
      "ev.battery": "Accu",
      "ev.planned": "Gepland: laden {from}–{to}",
      "e.show_phases": "Fasen tonen",
      "e.big": "Groot getal",
      "e.big_cost": "Kosten",
      "e.big_kwh": "kWh",
      "e.show_chart": "Grafiek tonen",
      "e.peak_kw": "Piekvermogen (kWp, optioneel)",
      "e.show_next": "Komende 24 uur tonen",
      "e.block_hours": "Uren per blok",
      "e.blocks": "Aantal goedkope blokken",
      "e.show_dear": "Duurste blok tonen",
      "e.show_plan": "Gepland laden tonen",
    },
  };
  const lang = (hass) => {
    const l = String(hass?.locale?.language || hass?.language || "en").split("-")[0];
    return T[l] ? l : "en";
  };
  const t = (hass, key, vars) => {
    let s = T[lang(hass)][key] ?? T.en[key] ?? key;
    if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v));
    return s;
  };
  // "_one" variant for n === 1, like the panel.
  const tn = (hass, key, n, vars = {}) => t(hass, n === 1 && T.en[`${key}_one`] ? `${key}_one` : key, { n, ...vars });
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // ---------------------------------------------------------------- data
  // get_config is shared by every card on the page and kept for a minute.
  let cfgPromise = null;
  let cfgAt = 0;
  const getRc = (hass, force = false) => {
    if (force || !cfgPromise || Date.now() - cfgAt > 60000) {
      cfgAt = Date.now();
      cfgPromise = hass.callWS({ type: `${DOMAIN}/get_config` }).catch((e) => {
        cfgPromise = null;
        throw e;
      });
    }
    return cfgPromise;
  };

  const states = (hass) => Object.values(hass.states);
  const areaName = (hass, areaId) => hass.areas?.[areaId]?.name || areaId;
  const rcRooms = (hass, rc) =>
    (rc?.rooms ?? []).filter((r) => r.area_id && !r.hidden && (!hass.areas || hass.areas[r.area_id]));
  const findRoom = (rc, areaId) => (rc?.rooms ?? []).find((r) => r.area_id === areaId);
  const groupName = (room, group) => {
    const i = (room.groups ?? []).indexOf(group);
    return (group.name || "").trim() || `Groep ${i + 1}`;
  };
  // The room light: light with roomcontrol_area and no roomcontrol_group.
  const roomLight = (hass, areaId) =>
    states(hass).find((s) => s.entity_id.startsWith("light.") && s.attributes.roomcontrol_area === areaId && s.attributes.roomcontrol_group === undefined);
  const bundleEntity = (hass, areaId, groupId) =>
    states(hass).find((s) => s.entity_id.startsWith("light.") && s.attributes.roomcontrol_area === areaId && s.attributes.roomcontrol_group === groupId)?.entity_id;
  const motionSensor = (hass, areaId) =>
    states(hass).find((s) => s.entity_id.startsWith("binary_sensor.") && s.attributes.roomcontrol_area === areaId && "motion_now" in s.attributes);
  // Same as the panel's kt(): on = any lamp on, level = average brightness.
  const bundleLevel = (hass, group) => {
    const on = (group.lights ?? []).map((id) => hass.states[id]).filter((s) => s?.state === "on");
    const b = on.map((s) => Number(s.attributes.brightness)).filter((v) => !isNaN(v));
    const pct = b.length ? Math.max(1, Math.round((b.reduce((a, v) => a + v, 0) / b.length / 255) * 100)) : on.length ? 100 : 0;
    return { on: on.length > 0, pct };
  };
  const switchBy = (hass, test) => states(hass).find((s) => s.entity_id.startsWith("switch.") && test(s.attributes ?? {}));
  const allDimSwitch = (hass) => switchBy(hass, (a) => "dimmed_rooms" in a);
  const vacationSwitch = (hass) => switchBy(hass, (a) => a.roomcontrol_vacation === true);
  const leaveSwitch = (hass) => switchBy(hass, (a) => a.roomcontrol_leave === true);
  const lateHomeSwitches = (hass) =>
    states(hass).filter((s) => s.entity_id.startsWith("switch.") && typeof s.attributes.person === "string" && "person_home" in s.attributes);
  const lockAllButtons = (hass) =>
    states(hass).filter((s) => s.entity_id.startsWith("button.") && (s.attributes.roomcontrol_lock_all === true || s.attributes.icon === "mdi:lock-check") && hass.entities?.[s.entity_id]?.platform === DOMAIN);
  const roomLights = (hass) =>
    states(hass).filter((s) => s.entity_id.startsWith("light.") && s.attributes.roomcontrol_area !== undefined && s.attributes.roomcontrol_group === undefined);
  const friendly = (hass, id) => hass.states[id]?.attributes.friendly_name || id;

  const ago = (hass, iso) => {
    const ms = Date.now() - new Date(iso).getTime();
    if (!(ms >= 0)) return "";
    const min = Math.floor(ms / 60000);
    if (min < 1) return t(hass, "ago_now");
    if (min < 60) return t(hass, "ago_min", { n: min });
    return t(hass, "ago_h", { n: Math.floor(min / 60) });
  };
  const hhmm = (hass, iso) => new Date(iso).toLocaleTimeString(lang(hass), { hour: "2-digit", minute: "2-digit" });

  const callService = (hass, domain, service, data) => hass.callService(domain, service, data).catch(() => {});
  const navigate = (path) => {
    history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  };
  const moreInfo = (el, entityId) =>
    el.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
  const openRoom = (areaId) => navigate(`/${DOMAIN}?room=${encodeURIComponent(areaId)}`);

  // ---------------------------------------------------------------- style
  const CSS = `
    :host { display: block; --rc-on: var(--state-light-active-color, var(--amber-color, #f5a623)); }
    ha-card { height: 100%; box-sizing: border-box; padding: 16px; display: flex; flex-direction: column; gap: 12px; overflow: hidden; }
    .head { display: flex; align-items: center; gap: 12px; min-width: 0; }
    .head-btn { all: unset; display: flex; align-items: center; gap: 12px; flex: 1; min-width: 0; min-height: 44px; cursor: pointer; border-radius: 8px; }
    .head-btn:focus-visible, button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
    .ico { flex: 0 0 auto; width: 40px; height: 40px; border-radius: 10px; display: flex; align-items: center; justify-content: center;
      background: var(--secondary-background-color, #f1f1f1); color: var(--secondary-text-color); --mdc-icon-size: 22px; }
    .ico.on { background: color-mix(in srgb, var(--rc-on) 22%, transparent); color: var(--rc-on); }
    .title { font-size: 16px; font-weight: 500; line-height: 1.3; color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .sub, .muted { font-size: 13px; color: var(--secondary-text-color); }
    .grow { flex: 1; min-width: 0; }
    .chips { display: flex; flex-wrap: wrap; gap: 6px; }
    .chips.nowrap { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; }
    .chip { display: inline-flex; align-items: center; gap: 6px; min-height: 32px; padding: 0 12px; border-radius: 16px; border: 0; box-sizing: border-box;
      background: var(--secondary-background-color, #f1f1f1); color: var(--primary-text-color); font: inherit; font-size: 13px; font-weight: 500; white-space: nowrap; flex: 0 0 auto; --mdc-icon-size: 16px; }
    button.chip { cursor: pointer; min-height: 36px; }
    .chip.on { background: color-mix(in srgb, var(--rc-on) 22%, transparent); }
    .chip.info { background: color-mix(in srgb, var(--info-color, #039be5) 18%, transparent); }
    .chip.good { background: color-mix(in srgb, var(--success-color, #43a047) 18%, transparent); }
    .chip.alarm { background: color-mix(in srgb, var(--error-color, #db4437) 20%, transparent); }
    .btns { display: flex; gap: 8px; flex-wrap: wrap; }
    .btn { flex: 1 1 0; min-height: 44px; min-width: 84px; padding: 0 8px; border-radius: 10px; cursor: pointer; font: inherit; font-size: 14px; font-weight: 500;
      border: 1px solid var(--divider-color, #e0e0e0); background: var(--card-background-color, #fff); color: var(--primary-text-color); }
    .btn[aria-pressed="true"] { background: color-mix(in srgb, var(--rc-on) 22%, transparent); border-color: transparent; }
    .btn.danger { color: var(--error-color, #db4437); }
    .btn.sure { background: var(--error-color, #db4437); color: #fff; border-color: transparent; }
    .msg { color: var(--secondary-text-color); font-size: 14px; }
    /* light bundle tile */
    .bt { position: relative; overflow: hidden; display: flex; flex-direction: column; justify-content: space-between; gap: 6px; width: 100%; min-width: 0;
      box-sizing: border-box; padding: 12px; border-radius: 12px; border: 1px solid var(--divider-color, #e0e0e0); background: var(--card-background-color, #fff);
      color: var(--primary-text-color); font: inherit; text-align: left; cursor: pointer; touch-action: pan-y; user-select: none; -webkit-user-select: none;
      -webkit-touch-callout: none; -webkit-tap-highlight-color: transparent; transition: transform .15s, box-shadow .15s; }
    .bt .fill { position: absolute; inset: 0 auto 0 0; width: 0; pointer-events: none; transition: width .25s ease;
      background: color-mix(in srgb, var(--rc-on) 28%, transparent); }
    .bt > :not(.fill) { position: relative; }
    .bt .top { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
    .bt .name { font-weight: 500; font-size: 15px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .bt .state { font-size: 13px; color: var(--secondary-text-color); }
    .bt .big { font-size: 22px; font-weight: 700; color: var(--primary-text-color); display: none; }
    .bt.drag { border: 2px solid var(--rc-on); padding: 11px; transform: scale(1.03); box-shadow: 0 8px 24px rgba(0,0,0,.18); z-index: 1; }
    .bt.drag .fill { transition: none; border-right: 4px solid var(--rc-on); background: color-mix(in srgb, var(--rc-on) 40%, transparent); }
    .bt.drag .big { display: block; }
    .bt.sm { flex-direction: row; align-items: center; min-height: 44px; padding: 0 12px; }
    .bt.sm.drag { padding: 0 11px; }
    .bt.sm .name { font-size: 14px; }
    .bt.sm .big { font-size: 15px; }
    .bt.sm.drag .state { display: none; }
    .grid2 { display: grid; grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); gap: 6px; }
    /* room card = the panel's room tile */
    .rt-bar { display: block; height: 4px; border-radius: 2px; background: var(--secondary-background-color, #eee); overflow: hidden; margin-top: -4px; }
    .rt-bar i { display: block; height: 100%; background: var(--rc-on); }
    .rt-dl { display: flex; flex-direction: column; gap: 2px; font-size: 14px; }
    .rt-d, .rt-more { display: flex; gap: 8px; align-items: center; }
    .rt-d span, .rt-more span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
    .rt-d b, .rt-more b { font-weight: 400; color: var(--secondary-text-color); white-space: nowrap; }
    .rt-more { all: unset; display: flex; gap: 8px; align-items: center; min-height: 44px; margin: -6px 0; cursor: pointer; color: var(--secondary-text-color); }
    .rt-more span { display: flex; align-items: center; gap: 2px; --mdc-icon-size: 18px; }
    .rt-rest { display: flex; flex-direction: column; gap: 2px; padding-left: 10px; border-left: 2px solid var(--divider-color, #e0e0e0); }
  `;

  // ---------------------------------------------------------------- base
  class RcCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._rc = null;
      this._html = "";
    }
    static get needsRc() { return true; }
    setConfig(config) {
      if (!config) throw new Error("Invalid configuration");
      this._config = { ...this.constructor.defaults(), ...config };
      this._html = "";
      this._dirty();
    }
    set hass(hass) {
      this._hass = hass;
      if (this.constructor.needsRc && (!this._rc || Date.now() - cfgAt > 60000)) this._loadRc();
      this._dirty();
    }
    get hass() { return this._hass; }
    async _loadRc() {
      if (this._rcLoading) return;
      this._rcLoading = true;
      try {
        this._rc = await getRc(this._hass);
        this._rcError = false;
      } catch (e) {
        this._rcError = true;
      }
      this._rcLoading = false;
      this._dirty();
    }
    _dirty() {
      if (this._raf) return;
      this._raf = requestAnimationFrame(() => {
        this._raf = 0;
        if (this._drag || this._hold || !this._hass || !this._config) return;
        this._paint();
      });
    }
    _paint() {
      const html = this.renderHTML();
      if (html === this._html) return;
      this._html = html;
      this.shadowRoot.innerHTML = `<style>${CSS}${this.constructor.css || ""}</style>${html}`;
      this.bind();
    }
    bind() {}
    // Shown while RoomControl's config is loading or missing.
    rcState() {
      if (this._rcError) return `<ha-card><div class="msg">${esc(t(this._hass, "no_rc"))}</div></ha-card>`;
      if (!this._rc) return `<ha-card><div class="msg">${esc(t(this._hass, "e.loading"))}</div></ha-card>`;
      return "";
    }
    getCardSize() { return 3; }
    static getConfigElement() {
      const el = document.createElement("roomcontrol-card-editor");
      el.cardType = this.cardType;
      return el;
    }
  }

  // Light bundle tile markup, shared by the bundle, room and bundles cards.
  const tileHTML = (hass, room, group, { small = false, name = "", showPct = true } = {}) => {
    const { on, pct } = bundleLevel(hass, group);
    const label = name || groupName(room, group);
    const state = on ? (showPct ? t(hass, "on_pct", { pct }) : t(hass, "on")) : t(hass, "off");
    const short = on ? (showPct ? `${pct}%` : t(hass, "on")) : t(hass, "all_off_state");
    return `<button class="bt ${small ? "sm" : ""} ${on ? "on" : ""}" data-area="${esc(room.area_id)}" data-group="${esc(group.id)}"
        data-pct="${on ? pct : 0}" aria-pressed="${on}" aria-label="${esc(`${label}, ${state}`)}">
      <span class="fill" style="width:${on ? pct : 0}%"></span>
      ${small
        ? `<span class="name">${esc(label)}</span><span class="state">${esc(short)}</span><span class="big"></span>`
        : `<span class="top"><span class="ico ${on ? "on" : ""}" style="width:36px;height:36px"><ha-icon icon="mdi:lightbulb-group${on ? "" : "-outline"}"></ha-icon></span><span class="big"></span></span>
           <span><span class="name" style="display:block">${esc(label)}</span><span class="state">${esc(state)}</span></span>`}
    </button>`;
  };

  // Tap = switch, hold 350 ms then slide = dim (from the current level; a
  // whole tile width is 100 %), keys: Enter/Space switch, arrows ±10 (Shift
  // ±1), Home off, End 100. Same as the room overview in the panel.
  const bindTiles = (card) => {
    const hass = () => card._hass;
    const findGroup = (el) => {
      const room = findRoom(card._rc, el.dataset.area);
      return { room, group: (room?.groups ?? []).find((g) => g.id === el.dataset.group) };
    };
    const setLevel = (el, pct) => {
      const { room, group } = findGroup(el);
      if (!room || !group) return;
      hass().callWS({ type: `${DOMAIN}/bundle_level`, area_id: room.area_id, group_id: group.id, pct })
        .catch(() => callService(hass(), "light", pct > 0 ? "turn_on" : "turn_off", pct > 0 ? { entity_id: group.lights, brightness_pct: pct } : { entity_id: group.lights }));
    };
    const toggle = (el) => {
      const { room, group } = findGroup(el);
      if (!room || !group) return;
      const on = bundleLevel(hass(), group).on;
      callService(hass(), "light", on ? "turn_off" : "turn_on", { entity_id: bundleEntity(hass(), room.area_id, group.id) ?? group.lights });
    };
    const show = (el, pct) => {
      el.querySelector(".fill").style.width = `${pct}%`;
      el.querySelector(".big").textContent = `${pct}%`;
    };
    card.shadowRoot.querySelectorAll(".bt").forEach((el) => {
      let timer = 0, start = null, dragged = false;
      const end = () => { clearTimeout(timer); timer = 0; };
      el.addEventListener("pointerdown", (e) => {
        if (e.button > 0) return;
        start = { x: e.clientX, y: e.clientY, pct: Number(el.dataset.pct) || 0, w: el.getBoundingClientRect().width || 1 };
        dragged = false;
        card._hold = true; // no repaint while a finger is on a tile
        end();
        timer = setTimeout(() => {
          timer = 0;
          card._drag = true;
          dragged = true;
          el.classList.add("drag");
          try { el.setPointerCapture(e.pointerId); } catch (_) { /* not supported */ }
          show(el, start.pct);
          if (navigator.vibrate) navigator.vibrate(10);
        }, 350);
      });
      el.addEventListener("pointermove", (e) => {
        if (!start) return;
        if (!card._drag) {
          // Moving before the hold time: a scroll or a slip, not a drag.
          if (Math.hypot(e.clientX - start.x, e.clientY - start.y) > 10) { end(); card._hold = false; }
          return;
        }
        e.preventDefault();
        const pct = Math.round(Math.min(100, Math.max(0, start.pct + ((e.clientX - start.x) / start.w) * 100)));
        el.dataset.pct = pct;
        show(el, pct);
      });
      const up = (cancel) => {
        end();
        card._hold = false;
        if (card._drag) {
          card._drag = false;
          el.classList.remove("drag");
          if (!cancel) setLevel(el, Number(el.dataset.pct) || 0);
          card._html = "";
        }
        card._dirty();
        start = null;
      };
      el.addEventListener("pointerup", () => up(false));
      el.addEventListener("pointercancel", () => up(true));
      el.addEventListener("contextmenu", (e) => e.preventDefault());
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        if (dragged) { dragged = false; return; }
        toggle(el);
      });
      el.addEventListener("keydown", (e) => {
        const cur = Number(el.dataset.pct) || 0;
        const step = e.shiftKey ? 1 : 10;
        let pct = null;
        if (e.key === "ArrowRight" || e.key === "ArrowUp") pct = Math.min(100, cur + step);
        else if (e.key === "ArrowLeft" || e.key === "ArrowDown") pct = Math.max(0, cur - step);
        else if (e.key === "Home") pct = 0;
        else if (e.key === "End") pct = 100;
        if (pct === null) return;
        e.preventDefault();
        el.dataset.pct = pct;
        el.querySelector(".fill").style.width = `${pct}%`;
        setLevel(el, pct);
      });
    });
  };

  // ---------------------------------------------------------------- 1 bundle
  class BundleCard extends RcCard {
    static get cardType() { return "bundle"; }
    static defaults() { return { area: "", group: "", name: "", show_pct: true }; }
    static get css() { return `ha-card { padding: 0; background: none; box-shadow: none; border: 0; } .bt { height: 100%; min-height: 92px; }`; }
    static async getStubConfig(hass) {
      try {
        const rc = await getRc(hass);
        const room = rcRooms(hass, rc).find((r) => (r.groups ?? []).length);
        return room ? { area: room.area_id, group: room.groups[0].id } : {};
      } catch (e) { return {}; }
    }
    renderHTML() {
      const wait = this.rcState();
      if (wait) return wait;
      const h = this._hass, c = this._config;
      if (!c.area || !c.group) return `<ha-card style="padding:16px"><div class="msg">${esc(t(h, "choose_bundle"))}</div></ha-card>`;
      const room = findRoom(this._rc, c.area);
      const group = (room?.groups ?? []).find((g) => g.id === c.group);
      if (!room || !group) return `<ha-card style="padding:16px"><div class="msg">${esc(t(h, "not_found", { what: `${c.area} / ${c.group}` }))}</div></ha-card>`;
      return `<ha-card>${tileHTML(h, room, group, { name: c.name, showPct: c.show_pct !== false })}</ha-card>`;
    }
    bind() { bindTiles(this); }
    getCardSize() { return 2; }
    getGridOptions() { return { columns: 6, rows: 2, min_columns: 3, min_rows: 2 }; }
  }

  // ---------------------------------------------------------------- 2 room
  class RoomCard extends RcCard {
    static get cardType() { return "room"; }
    static defaults() { return { area: "", show_chips: true, show_bundles: true, show_actions: true, show_energy: true }; }
    static async getStubConfig(hass) {
      try {
        const room = rcRooms(hass, await getRc(hass))[0];
        return room ? { area: room.area_id } : {};
      } catch (e) { return {}; }
    }
    renderHTML() {
      const wait = this.rcState();
      if (wait) return wait;
      const h = this._hass, c = this._config;
      if (!c.area) return `<ha-card><div class="msg">${esc(t(h, "choose_room"))}</div></ha-card>`;
      const room = findRoom(this._rc, c.area);
      if (!room) return `<ha-card><div class="msg">${esc(t(h, "not_found", { what: c.area }))}</div></ha-card>`;
      // Built like the panel's room tile (Ruimtetegel): "light 69%", motion,
      // doors / smoke, power now, top 3 devices + "N other devices" that folds
      // out, today's kWh, then the light bundles and Dim · Take over · All off.
      const light = roomLight(h, room.area_id);
      const a = light?.attributes ?? {};
      const groups = room.groups ?? [];
      const nOn = groups.filter((g) => bundleLevel(h, g).on).length;
      const lamps = (room.lights ?? []).map((l) => h.states[l?.entity_id ?? l]).filter(Boolean);
      const lit = lamps.filter((s) => s.state === "on");
      const lightOn = light?.state === "on" || lit.length > 0 || nOn > 0;
      const br = lit.map((s) => Number(s.attributes.brightness)).filter((v) => !isNaN(v));
      const pct = br.length ? Math.max(1, Math.round(br.reduce((x, v) => x + v, 0) / br.length / 255 * 100)) : null;
      const motion = motionSensor(h, room.area_id);
      const lv = t(h, "rt.light", { v: lightOn ? (pct != null ? `${pct}%` : t(h, "on")) : t(h, "rt.light_off") });
      let mtxt = "";
      if (motion?.state === "on") mtxt = t(h, "motion");
      else if (motion?.attributes.last_motion) mtxt = t(h, "motion_ago", { ago: ago(h, motion.attributes.last_motion) });
      const doors = (room.door_sensors ?? []).filter((id) => h.states[id]?.state === "on");
      const entArea = (id) => { const e = h.entities?.[id]; return e?.area_id || (e?.device_id ? h.devices?.[e.device_id]?.area_id : null) || null; };
      const smoke = (this._rc?.settings?.smoke_detectors ?? []).some((id) => h.states[id]?.state === "on" && entArea(id) === room.area_id);
      const alerts = [smoke ? t(h, "rt.smoke") : "", doors.length === 1 ? t(h, "rt.door_open", { name: friendly(h, doors[0]) }) : doors.length ? t(h, "rt.doors_open", { n: doors.length }) : ""].filter(Boolean);
      let x = null;
      if (c.show_energy) {
        fetchShared(h, ...SRC.o2).then((v) => { if (this._o2 !== v) { this._o2 = v; this._dirty(); } }).catch(() => {});
        if (this._o2?.configured) x = (this._o2.rooms ?? []).find((r) => r.area === room.area_id) ?? null;
      }
      const tops = x?.top ?? [];
      const many = tops.length > 3, rest = many ? tops.slice(3) : [], ro = !!this._restOpen && many;
      const dl = (q) => `<div class="rt-d"><span>${esc(q.name)}</span><b>${esc(watts(h, q.watts))}</b></div>`;
      const chips = [];
      if (c.show_chips) {
        const lux = (room.lux_sensors ?? (room.lux_sensor ? [room.lux_sensor] : [])).filter(Boolean)[0];
        const num = (id, unit) => {
          const v = Number(h.states[id]?.state);
          return isNaN(v) ? "" : `${Math.round(v * 10) / 10}${unit}`.replace(".", lang(h) === "nl" ? "," : ".");
        };
        if (lux && num(lux, " lx")) chips.push(`<span class="chip">${esc(num(lux, " lx"))}</span>`);
        if (room.fan_temp_sensor && num(room.fan_temp_sensor, " °C")) chips.push(`<span class="chip">${esc(num(room.fan_temp_sensor, " °C"))}</span>`);
        if (a.dimmed === true) chips.push(`<span class="chip on">${esc(t(h, "dimmed"))}</span>`);
        if (a.manual_until && new Date(a.manual_until) > new Date()) chips.push(`<span class="chip">${esc(t(h, "manual_until", { time: hhmm(h, a.manual_until) }))}</span>`);
      }
      const manual = a.manual_until && new Date(a.manual_until) > new Date();
      return `<ha-card>
        <div class="head">
          <button class="head-btn" data-open aria-label="${esc([areaName(h, room.area_id), lv, x && x.watts >= 1 ? watts(h, x.watts) : ""].filter(Boolean).join(" · "))}">
            <span class="ico ${lightOn ? "on" : ""}"><ha-icon icon="${esc(h.areas?.[room.area_id]?.icon || "mdi:home-outline")}"></ha-icon></span>
            <span class="grow"><span class="title" style="display:block">${esc(areaName(h, room.area_id))}</span><span class="sub">${esc(lv)}${mtxt ? ` · <span style="${motion?.state === "on" ? "color:var(--info-color, #039be5);font-weight:500" : ""}">${esc(mtxt)}</span>` : ""}${alerts.length ? ` · <span style="color:var(--warning-color, #ffa600);font-weight:500">${esc(alerts.join(" · "))}</span>` : ""}</span></span>
          </button>
          ${x && x.watts >= 1 ? `<span class="muted" style="white-space:nowrap">${esc(watts(h, x.watts))}</span>` : groups.length ? `<span class="chip ${nOn ? "on" : ""}">${esc(nOn ? t(h, "n_on", { n: nOn }) : t(h, "off"))}</span>` : ""}
        </div>
        ${lightOn ? `<span class="rt-bar" aria-hidden="true"><i style="width:${Math.max(2, pct ?? 100)}%"></i></span>` : ""}
        ${chips.length ? `<div class="chips">${chips.join("")}</div>` : ""}
        ${c.show_bundles && groups.length ? `<div class="grid2">${groups.map((g) => tileHTML(h, room, g, { small: true })).join("")}</div>` : ""}
        ${tops.length ? `<div class="rt-dl">${(many ? tops.slice(0, 3) : tops).map(dl).join("")}${many ? `<button class="rt-more" data-rest aria-expanded="${ro}"><span>${esc(rest.length === 1 ? t(h, "rt.others_one") : t(h, "rt.others", { n: rest.length }))}<ha-icon icon="${ro ? "mdi:chevron-up" : "mdi:chevron-down"}"></ha-icon></span><b>${esc(watts(h, rest.reduce((s2, q) => s2 + (q.watts ?? 0), 0)))}</b></button>${ro ? `<div class="rt-rest">${rest.map(dl).join("")}</div>` : ""}` : ""}</div>` : ""}
        ${x && x.kwh ? `<div class="muted">${esc(t(h, "rt.today", { kwh: nf(h, x.kwh, 1) }))}${x.cost != null ? ` · ${esc(eur(h, x.cost))}` : ""}</div>` : ""}
        ${c.show_actions && light ? `<div class="btns">
          <button class="btn" data-act="dim" aria-pressed="${a.dimmed === true}">${esc(t(h, "dim"))}</button>
          <button class="btn" data-act="manual" aria-pressed="${!!manual}">${esc(manual ? t(h, "back_auto") : t(h, "take_over"))}</button>
          <button class="btn danger" data-act="off">${esc(t(h, "all_off"))}</button>
        </div>` : ""}
      </ha-card>`;
    }
    bind() {
      bindTiles(this);
      const h = this._hass, area = this._config.area;
      this.shadowRoot.querySelector("[data-open]")?.addEventListener("click", () => openRoom(area));
      this.shadowRoot.querySelector("[data-rest]")?.addEventListener("click", () => { this._restOpen = !this._restOpen; this._dirty(); });
      this.shadowRoot.querySelectorAll("[data-act]").forEach((b) => b.addEventListener("click", () => {
        const light = roomLight(this._hass, area);
        const a = light?.attributes ?? {};
        if (b.dataset.act === "dim") this._hass.callWS({ type: `${DOMAIN}/set_dim`, dim: a.dimmed !== true, area_id: area }).catch(() => {});
        else if (b.dataset.act === "manual") {
          const manual = a.manual_until && new Date(a.manual_until) > new Date();
          this._hass.callWS({ type: `${DOMAIN}/set_manual`, area_id: area, ...(manual ? { minutes: 0 } : {}) }).catch(() => {});
        } else if (b.dataset.act === "off" && light) callService(this._hass, "light", "turn_off", { entity_id: light.entity_id });
      }));
      void h;
    }
    getCardSize() { return 5; }
    getGridOptions() { return { columns: 12, min_columns: 6 }; }
  }

  // ---------------------------------------------------------------- 3 bundles
  class BundlesCard extends RcCard {
    static get cardType() { return "bundles"; }
    static defaults() { return { areas: [], only_on: false, title: "" }; }
    static getStubConfig() { return {}; }
    renderHTML() {
      const wait = this.rcState();
      if (wait) return wait;
      const h = this._hass, c = this._config;
      const want = Array.isArray(c.areas) ? c.areas : c.areas ? [c.areas] : [];
      let rooms = rcRooms(h, this._rc).filter((r) => (r.groups ?? []).length);
      if (want.length) rooms = want.map((a) => rooms.find((r) => r.area_id === a)).filter(Boolean);
      let total = 0, on = 0;
      const blocks = rooms.map((room) => {
        let groups = room.groups ?? [];
        const lv = groups.map((g) => bundleLevel(h, g).on);
        total += groups.length;
        const nOn = lv.filter(Boolean).length;
        on += nOn;
        if (c.only_on) groups = groups.filter((g, i) => lv[i]);
        if (!groups.length) return "";
        return `<div style="display:flex;flex-direction:column;gap:6px">
          <div style="display:flex;justify-content:space-between;gap:8px;font-size:13px">
            <button class="head-btn" style="min-height:32px;flex:0 1 auto;font-weight:500" data-room="${esc(room.area_id)}">${esc(areaName(h, room.area_id))}</button>
            <span class="muted" style="align-self:center">${esc(nOn ? t(h, "n_on", { n: nOn }) : t(h, "all_off_state"))}</span>
          </div>
          <div class="grid2" style="grid-template-columns:repeat(auto-fill,minmax(130px,1fr))">${groups.map((g) => tileHTML(h, room, g, { small: true })).join("")}</div>
        </div>`;
      }).filter(Boolean);
      return `<ha-card>
        <div class="head"><span class="title grow">${esc(c.title || t(h, "bundles_title"))}</span><span class="muted">${esc(t(h, "bundles_sum", { on, n: total }))}</span></div>
        ${blocks.length ? blocks.join("") : `<div class="msg">${esc(t(h, "no_bundles"))}</div>`}
      </ha-card>`;
    }
    bind() {
      bindTiles(this);
      this.shadowRoot.querySelectorAll("[data-room]").forEach((b) => b.addEventListener("click", () => openRoom(b.dataset.room)));
    }
    getCardSize() { return 6; }
    getGridOptions() { return { columns: 12, min_columns: 6 }; }
  }

  // ---------------------------------------------------------------- 4 actions
  const ACTIONS = ["all_dim", "vacation", "leave", "late_home", "lock_all", "all_off"];
  class ActionsCard extends RcCard {
    static get cardType() { return "actions"; }
    static get needsRc() { return false; }
    static defaults() { return { buttons: ["all_dim", "vacation", "leave", "late_home", "all_off"], entities: [], title: "" }; }
    static getStubConfig() { return {}; }
    static get css() { return `.agrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 8px; }
      .ab { min-height: 64px; padding: 10px 12px; font-size: 15px; text-align: left; display: flex; flex-direction: column; justify-content: center; gap: 2px; }
      .ab .s { font-size: 12px; font-weight: 400; color: var(--secondary-text-color); }
      .ab.sure .s { color: inherit; }`; }
    _buttons() {
      const h = this._hass, out = [];
      const sw = (key, st, label) => st && out.push({ key, id: st.entity_id, label, on: st.state === "on", sub: st.state === "on" ? t(h, "on") : t(h, "off") });
      for (const b of this._config.buttons ?? []) {
        if (b === "all_dim") sw("all_dim", allDimSwitch(h), t(h, "b.all_dim"));
        else if (b === "vacation") sw("vacation", vacationSwitch(h), t(h, "b.vacation"));
        else if (b === "leave") sw("leave", leaveSwitch(h), t(h, "b.leave"));
        else if (b === "late_home") lateHomeSwitches(h).forEach((s) => sw("late_home", s, t(h, "b.late_home", { name: friendly(h, s.attributes.person) })));
        else if (b === "lock_all") {
          const btns = lockAllButtons(h);
          if (btns.length) out.push({ key: "lock_all", ids: btns.map((s) => s.entity_id), label: t(h, "b.lock_all"), on: false, sub: tn(h, "locks", btns.length) });
        } else if (b === "all_off") {
          const n = roomLights(h).filter((s) => s.state === "on").length;
          out.push({ key: "all_off", label: this._sure ? t(h, "all_off_sure") : t(h, "b.all_off"), on: false, danger: true, sub: n ? tn(h, "rooms_on", n) : t(h, "nothing_on") });
        }
      }
      for (const id of this._config.entities ?? []) {
        const st = h.states[id];
        if (!st) continue;
        const toggles = ["on", "off"].includes(st.state);
        out.push({ key: "entity", id, label: friendly(h, id), on: st.state === "on", sub: toggles ? (st.state === "on" ? t(h, "on") : t(h, "off")) : "" });
      }
      return out;
    }
    renderHTML() {
      const h = this._hass, c = this._config;
      const btns = this._buttons();
      return `<ha-card>
        <div class="title">${esc(c.title || t(h, "actions_title"))}</div>
        <div class="agrid">${btns.map((b, i) => `<button class="btn ab ${b.danger ? "danger" : ""} ${b.danger && this._sure ? "sure" : ""}" data-i="${i}" ${b.key === "all_off" || b.key === "lock_all" ? "" : `aria-pressed="${b.on}"`}>
          <span>${esc(b.label)}</span>${b.sub ? `<span class="s">${esc(b.sub)}</span>` : ""}</button>`).join("")}</div>
      </ha-card>`;
    }
    bind() {
      const btns = this._buttons();
      this.shadowRoot.querySelectorAll("[data-i]").forEach((el) => el.addEventListener("click", () => {
        const b = btns[Number(el.dataset.i)], h = this._hass;
        if (!b) return;
        if (b.key === "all_off") {
          // Two taps: the first asks, the second (within 4 s) switches everything off.
          if (!this._sure) {
            this._sure = true;
            clearTimeout(this._sureTimer);
            this._sureTimer = setTimeout(() => { this._sure = false; this._dirty(); }, 4000);
          } else {
            this._sure = false;
            clearTimeout(this._sureTimer);
            const ids = roomLights(h).filter((s) => s.state === "on").map((s) => s.entity_id);
            if (ids.length) callService(h, "light", "turn_off", { entity_id: ids });
          }
          this._dirty();
          return;
        }
        if (b.key === "lock_all") { callService(h, "button", "press", { entity_id: b.ids }); return; }
        const domain = b.id.split(".")[0];
        if (domain === "script" || domain === "scene") callService(h, domain, "turn_on", { entity_id: b.id });
        else if (domain === "button" || domain === "input_button") callService(h, domain, "press", { entity_id: b.id });
        else callService(h, "homeassistant", "toggle", { entity_id: b.id });
      }));
    }
    getCardSize() { return 3; }
    getGridOptions() { return { columns: 12, min_columns: 6 }; }
  }

  // ---------------------------------------------------------------- 20 chips
  const CHIPS = ["lights", "motion", "home", "all_dim", "away", "alarm"];
  class ChipsCard extends RcCard {
    static get cardType() { return "chips"; }
    static defaults() { return { chips: [...CHIPS], wrap: true }; }
    static getStubConfig() { return {}; }
    static get css() { return `ha-card { background: none; box-shadow: none; border: 0; padding: 0; }`; }
    _chips() {
      const h = this._hass, out = [];
      const settings = this._rc?.settings ?? {};
      for (const key of this._config.chips ?? []) {
        if (key === "lights") {
          const n = roomLights(h).filter((s) => s.state === "on").length;
          out.push({ key, cls: n ? "on" : "", label: n ? tn(h, "chip.lights", n) : t(h, "chip.lights_none"), icon: n ? "mdi:lightbulb-on" : "mdi:lightbulb-outline" });
        } else if (key === "motion") {
          const rooms = states(h).filter((s) => s.entity_id.startsWith("binary_sensor.") && "motion_now" in s.attributes && s.state === "on")
            .map((s) => areaName(h, s.attributes.roomcontrol_area));
          if (rooms.length) out.push({ key, cls: "info", icon: "mdi:motion-sensor", label: rooms.length <= 2 ? t(h, "chip.motion", { rooms: rooms.join(", ") }) : t(h, "chip.motion_n", { n: rooms.length }) });
        } else if (key === "home") {
          const persons = (settings.persons ?? []).length ? settings.persons : Object.keys(h.states).filter((id) => id.startsWith("person."));
          const n = persons.filter((id) => h.states[id]?.state === "home").length;
          if (persons.length) out.push({ key, cls: n ? "good" : "", icon: n ? "mdi:home-account" : "mdi:home-outline", label: n ? t(h, "chip.home", { n }) : t(h, "chip.home_none") });
        } else if (key === "all_dim") {
          const s = allDimSwitch(h);
          if (s) out.push({ key, id: s.entity_id, cls: s.state === "on" ? "on" : "", icon: "mdi:brightness-4", label: t(h, s.state === "on" ? "chip.all_dim_on" : "chip.all_dim_off"), pressed: s.state === "on" });
        } else if (key === "away") {
          const v = vacationSwitch(h), l = leaveSwitch(h);
          if (v?.state === "on") out.push({ key, id: v.entity_id, cls: "on", icon: "mdi:airplane", label: t(h, "chip.vacation") });
          else if (l?.state === "on") out.push({ key, id: l.entity_id, cls: "on", icon: "mdi:calendar-star", label: t(h, "chip.leave") });
        } else if (key === "alarm") {
          const id = settings.alarm_entity;
          const st = id && h.states[id];
          if (st) {
            const k = `alarm.${st.state}`;
            out.push({ key, id, cls: st.state === "triggered" || st.state.startsWith("armed") ? "alarm" : "", icon: st.state === "disarmed" ? "mdi:shield-off-outline" : "mdi:shield-lock",
              label: T.en[k] ? t(h, k) : `${t(h, "c.alarm")}: ${st.state}` });
          }
        }
      }
      return out;
    }
    renderHTML() {
      const wait = this.rcState();
      if (wait) return wait;
      const chips = this._chips();
      return `<ha-card><div class="chips ${this._config.wrap === false ? "nowrap" : ""}">${chips.map((c, i) =>
        `<button class="chip ${c.cls}" data-i="${i}" ${c.pressed !== undefined ? `aria-pressed="${c.pressed}"` : ""}><ha-icon icon="${c.icon}"></ha-icon>${esc(c.label)}</button>`).join("")}</div></ha-card>`;
    }
    bind() {
      const chips = this._chips();
      this.shadowRoot.querySelectorAll("[data-i]").forEach((el) => el.addEventListener("click", () => {
        const c = chips[Number(el.dataset.i)];
        if (!c) return;
        if (c.key === "all_dim") callService(this._hass, "switch", "toggle", { entity_id: c.id });
        else if (c.id) moreInfo(this, c.id);
        else navigate(`/${DOMAIN}`);
      }));
    }
    getCardSize() { return 1; }
    getGridOptions() { return { columns: 12, rows: 1, min_columns: 3 }; }
  }

  // ---------------------------------------------------------------- energy data
  // Shared by every energy card on the page: one request per kind, kept for
  // ttl ms, so five cards don't ask five times.
  const wsCache = {};
  const fetchShared = (hass, type, ttl, extra = {}) => {
    const key = type + JSON.stringify(extra);
    const c = wsCache[key];
    if (c && Date.now() - c.at < ttl) return c.p;
    const p = hass.callWS({ type, ...extra }).catch((e) => { delete wsCache[key]; throw e; });
    wsCache[key] = { at: Date.now(), p };
    return p;
  };
  const SRC = {
    o2: [`${DOMAIN}/energy_overview2`, 30000],
    plan: [`${DOMAIN}/plan`, 300000],
    status: [`${DOMAIN}/energy_status`, 15000],
    bill: [`${DOMAIN}/energy_bill`, 300000],
    rules: [`${DOMAIN}/energy_rules`, 30000],
    heat: [`${DOMAIN}/heating`, 30000],
    alarm: [`${DOMAIN}/alarm_status`, 30000],
  };
  const nf = (hass, v, d = 1) => Number(v ?? 0).toLocaleString(lang(hass), { minimumFractionDigits: d, maximumFractionDigits: d });
  const watts = (hass, w) => {
    if (w == null || isNaN(w)) return "—";
    const a = Math.abs(w), l = lang(hass);
    if (a >= 999.5) return `${(w / 1000).toLocaleString(l, { maximumFractionDigits: 1 })} kW`;
    if (a < 10 && w !== 0) return `${(Math.round(w * 10) / 10).toLocaleString(l, { maximumFractionDigits: 1 })} W`;
    return `${Math.round(w)} W`;
  };
  const eur = (hass, v) => v == null ? "—" : Number(v).toLocaleString(lang(hass), { style: "currency", currency: "EUR", minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const ct = (hass, v) => v == null ? "—" : `${eur(hass, v).replace(/\s/g, " ")}`;
  const hm = (hass, d) => new Date(d).toLocaleTimeString(lang(hass), { hour: "2-digit", minute: "2-digit" });
  // Planner rows (quarters, next 24 h) → one price and sun per hour.
  const planHours = (plan) => {
    const m = new Map();
    for (const r of plan?.rows ?? []) {
      const d = new Date(r.start); d.setMinutes(0, 0, 0);
      const k = d.getTime();
      const o = m.get(k) ?? { t: k, ps: 0, pn: 0, sun: 0, sn: 0 };
      if (r.buy != null) { o.ps += r.buy; o.pn++; }
      if (r.sun_kw != null) { o.sun += r.sun_kw; o.sn++; }
      m.set(k, o);
    }
    const start = new Date(); start.setMinutes(0, 0, 0);
    return [...m.values()].filter((x) => x.t >= start.getTime() && x.t < start.getTime() + 864e5).sort((a, b) => a.t - b.t)
      .map((x) => ({ t: x.t, p: x.pn ? x.ps / x.pn : null, sun: x.sn ? x.sun / x.sn : 0 }));
  };
  const ENERGY_CSS = `
    :host { --rc-sun: var(--energy-solar-color, #ff9800); --rc-grid: var(--energy-grid-consumption-color, #488fc2);
      --rc-back: var(--energy-grid-return-color, #8353d1); --rc-car: #26a69a; --rc-good: var(--success-color, #43a047); --rc-bad: var(--error-color, #db4437); }
    .kpis { display: flex; gap: 20px; flex-wrap: wrap; align-items: baseline; }
    .kpi b { display: block; font-size: 22px; line-height: 1.1; color: var(--primary-text-color); }
    .kpi.big b { font-size: 32px; }
    .kpi span { font-size: 13px; color: var(--secondary-text-color); }
    .bars { display: flex; align-items: flex-end; gap: 2px; height: 64px; }
    .bars button { all: unset; flex: 1 1 0; min-width: 0; height: 100%; display: flex; align-items: flex-end; cursor: pointer; }
    .bars button:focus-visible { outline: 2px solid var(--primary-color); }
    .bars i { display: block; width: 100%; border-radius: 2px 2px 0 0; background: var(--secondary-text-color); min-height: 2px; }
    .bars i.future { background: var(--divider-color, #e0e0e0); }
    .bars i.sun { background: var(--rc-sun); }
    .bars i.fc { background: transparent; border: 1.5px dashed var(--rc-sun); border-bottom: 0; box-sizing: border-box; }
    .bars i.cheap { background: var(--rc-good); }
    .bars i.dear { background: var(--rc-bad); }
    .bars button.now i { outline: 2px solid var(--primary-text-color); outline-offset: 1px; }
    .axis { display: flex; justify-content: space-between; font-size: 11px; color: var(--secondary-text-color); }
    .readout { font-size: 13px; min-height: 18px; color: var(--primary-text-color); }
    .stack { display: flex; height: 12px; gap: 2px; border-radius: 4px; overflow: hidden; }
    .stack span { display: block; height: 100%; }
    .lg { display: flex; gap: 12px; flex-wrap: wrap; font-size: 12px; color: var(--primary-text-color); }
    .lg i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 4px; vertical-align: -1px; }
    .sun-bg { background: var(--rc-sun); } .grid-bg { background: var(--rc-grid); } .back-bg { background: var(--rc-back); } .car-bg { background: var(--rc-car); }
    .flow { display: grid; grid-template-columns: minmax(0,1fr) 24px minmax(0,1fr) 24px minmax(0,1fr); align-items: center; gap: 4px; text-align: center; }
    .node { border-radius: 12px; padding: 10px 4px; background: var(--secondary-background-color, #f1f1f1); min-width: 0; }
    .node small { display: block; font-size: 12px; color: var(--secondary-text-color); }
    .node b { display: block; font-size: 17px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .node.sun { background: color-mix(in srgb, var(--rc-sun) 20%, transparent); }
    .node.grid { background: color-mix(in srgb, var(--rc-grid) 18%, transparent); }
    .node.back { background: color-mix(in srgb, var(--rc-back) 18%, transparent); }
    .arrow { color: var(--secondary-text-color); font-size: 18px; }
    .arrow.sun { color: var(--rc-sun); } .arrow.grid { color: var(--rc-grid); } .arrow.back { color: var(--rc-back); }
    .ph { display: grid; grid-template-columns: 26px minmax(0,1fr) 48px; gap: 8px; align-items: center; font-size: 13px; }
    .track { height: 8px; border-radius: 4px; background: var(--secondary-background-color, #eee); overflow: hidden; }
    .track span { display: block; height: 100%; border-radius: 4px; background: var(--secondary-text-color); }
    .track span.warn { background: var(--rc-bad); }
    .rows { display: flex; flex-direction: column; gap: 6px; }
    .row { display: flex; justify-content: space-between; gap: 8px; padding: 8px 10px; border-radius: 10px; font-size: 14px; background: var(--secondary-background-color, #f1f1f1); }
    .row.good { background: color-mix(in srgb, var(--rc-good) 16%, transparent); }
    .row.bad { background: color-mix(in srgb, var(--rc-bad) 14%, transparent); }
    .note { border-top: 1px solid var(--divider-color, #e0e0e0); padding-top: 10px; font-size: 13px; color: var(--secondary-text-color); }
    .seg { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 4px; padding: 4px; border-radius: 12px; background: var(--secondary-background-color, #eee); }
    .soc { position: relative; height: 12px; border-radius: 6px; background: var(--secondary-background-color, #eee); overflow: hidden; }
    .soc span { position: absolute; top: 0; bottom: 0; border-radius: 6px; }
    .head-btn .title { white-space: normal; }
  `;

  class EnergyCard extends RcCard {
    static get needsRc() { return false; }
    static get sources() { return ["o2"]; }
    connectedCallback() {
      this._tick = setInterval(() => this._fetch(), 15000);
    }
    disconnectedCallback() { clearInterval(this._tick); }
    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first) this._fetch();
      this._dirty();
    }
    get hass() { return this._hass; }
    _fetch() {
      if (!this._hass) return;
      this._d = this._d ?? {};
      for (const src of this.constructor.sources) {
        const [type, ttl] = SRC[src];
        const fast = src === "status" && this._d.status?.car?.charging ? 5000 : ttl;
        fetchShared(this._hass, type, fast).then((v) => {
          if (this._d[src] !== v) { this._d[src] = v; this._dirty(); }
        }).catch(() => { this._d[`${src}_err`] = true; this._dirty(); });
      }
    }
    waitHTML() {
      const h = this._hass, d = this._d ?? {};
      const need = this.constructor.sources[0];
      if (d[`${need}_err`]) return `<ha-card><div class="msg">${esc(t(h, "no_rc"))}</div></ha-card>`;
      if (!d[need]) return `<ha-card><div class="msg">${esc(t(h, "e.loading"))}</div></ha-card>`;
      if (need === "o2" && !d.o2.configured) return `<ha-card><div class="msg">${esc(t(h, "en.not_set"))}</div></ha-card>`;
      return "";
    }
    // Tap a bar: its readout below the chart.
    bindBars(textFor) {
      this.shadowRoot.querySelectorAll(".bars").forEach((bars) => {
        const out = bars.parentElement.querySelector(".readout");
        bars.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
          this._sel = Number(b.dataset.i);
          if (out) out.textContent = textFor(this._sel);
        }));
      });
    }
    getGridOptions() { return { columns: 6, min_columns: 6 }; }
  }
  const hourLabel = (hass, t0) => `${String(new Date(t0).getHours()).padStart(2, "0")}:00`;
  const barsHTML = (items, aria) => `<div class="bars" role="img" aria-label="${esc(aria)}">${items.map((x, i) =>
    `<button data-i="${i}" class="${x.now ? "now" : ""}" aria-label="${esc(x.label ?? "")}"><i class="${x.cls ?? ""}" style="height:${Math.max(3, Math.min(100, x.h)).toFixed(1)}%"></i></button>`).join("")}</div>`;

  // ---------------------------------------------------------------- 5 energy flow
  class EnergyFlowCard extends EnergyCard {
    static get cardType() { return "energy-flow"; }
    static get css() { return ENERGY_CSS; }
    static defaults() { return { show_phases: true, show_chips: true }; }
    static getStubConfig() { return {}; }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, o = this._d.o2, n = o.now ?? {}, c = this._config;
      const g = n.grid_w, back = g != null && g < 0;
      const hasSun = !!o.has_solar || n.solar_w != null;
      const nodes = [];
      if (hasSun) nodes.push(`<div class="node sun"><small>${esc(t(h, "en.sun"))}</small><b>${esc(watts(h, n.solar_w))}</b></div>`, `<span class="arrow sun" aria-hidden="true">→</span>`);
      nodes.push(`<div class="node"><small>${esc(t(h, "en.house"))}</small><b>${esc(watts(h, n.house_w))}</b></div>`);
      if (g != null) nodes.push(`<span class="arrow ${back ? "back" : "grid"}" aria-hidden="true">${back ? "→" : "←"}</span>`,
        `<div class="node ${back ? "back" : "grid"}"><small>${esc(t(h, back ? "en.to_grid" : "en.from_grid"))}</small><b>${esc(watts(h, Math.abs(g)))}</b></div>`);
      const cols = nodes.length === 5 ? "" : nodes.length === 3 ? "grid-template-columns:minmax(0,1fr) 24px minmax(0,1fr)" : "grid-template-columns:minmax(0,1fr)";
      const chips = [];
      if (c.show_chips) {
        if (n.car?.charging) chips.push(`<span class="chip good">${esc(t(h, "en.car_now", { name: n.car.name || t(h, "en.car"), w: watts(h, n.car_w) }))}</span>`);
        for (const p of (o.live ?? []).filter((x) => x.kind !== "car").slice(0, 2)) chips.push(`<span class="chip">${esc(`${p.name} ${watts(h, p.watts)}`)}</span>`);
      }
      const fuse = Number(o.fuse_a) || 0;
      const phases = c.show_phases && (o.phases ?? []).length ? `<div class="rows" style="gap:6px">
        <div class="muted" style="font-size:12px">${esc(fuse ? t(h, "en.phases_fuse", { a: fuse }) : t(h, "en.phases"))}</div>
        ${(o.phases ?? []).map((p) => {
          const pct = fuse ? Math.min(100, (p.amps / fuse) * 100) : Math.min(100, p.amps * 4);
          return `<div class="ph"><span>${esc(p.phase)}</span><span class="track"><span class="${fuse && pct >= 80 ? "warn" : ""}" style="width:${pct.toFixed(0)}%"></span></span><span style="text-align:right">${esc(nf(h, p.amps, 0))} A</span></div>`;
        }).join("")}
        ${o.warning ? `<div class="chip alarm">${esc(t(h, "en.fuse_warn", { phase: o.warning.phase, a: o.warning.total_a }))}</div>` : ""}
      </div>` : "";
      const aria = t(h, "en.flow_aria", { sun: hasSun ? watts(h, n.solar_w) : "—", house: watts(h, n.house_w), grid: g == null ? "—" : watts(h, g) });
      return `<ha-card>
        <div class="head"><button class="head-btn" data-open><span class="title grow">${esc(t(h, "en.now_title"))}</span></button><span class="muted">${esc(o.hour != null ? `${String(o.hour).padStart(2, "0")}:${String(o.minute ?? 0).padStart(2, "0")}` : "")}</span></div>
        <div class="flow" style="${cols}" role="img" aria-label="${esc(aria)}">${nodes.join("")}</div>
        ${chips.length ? `<div class="chips">${chips.join("")}</div>` : ""}
        ${phases}
      </ha-card>`;
    }
    bind() { this.shadowRoot.querySelector("[data-open]")?.addEventListener("click", () => navigate(`/${DOMAIN}?view=energy`)); }
  }

  // ---------------------------------------------------------------- 6 energy today
  class EnergyTodayCard extends EnergyCard {
    static get cardType() { return "energy-today"; }
    static get css() { return ENERGY_CSS; }
    static defaults() { return { big: "cost", show_chart: true }; }
    static getStubConfig() { return {}; }
    _hours() {
      const o = this._d.o2, hr = o.hour ?? new Date().getHours();
      const house = o.hours?.house ?? [];
      const max = Math.max(0.05, ...house.slice(0, hr + 1));
      return house.map((v, i) => ({ v, h: i <= hr ? (v / max) * 100 : 3, cls: i <= hr ? "" : "future", now: i === hr, label: `${String(i).padStart(2, "0")}:00 ${nf(this._hass, v, 2)} kWh` }));
    }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, o = this._d.o2, r = o.today ?? {}, c = this._config;
      const house = r.house ?? 0;
      const selfK = Math.max(0, (r.solar ?? 0) - (r.grid_out ?? 0));
      const sunPct = house > 0 ? Math.round(Math.min(1, selfK / house) * 100) : 0;
      const hasSun = !!o.has_solar;
      const src = [selfK, r.grid_in ?? 0, r.grid_out ?? 0];
      const tot = Math.max(0.01, src[0] + src[1] + src[2]);
      const vy = o.vs_yesterday;
      const diff = vy ? vy.kwh : null;
      const costK = `<div class="kpi ${c.big === "cost" ? "big" : ""}"><b>${esc(r.house_cost != null ? eur(h, r.house_cost) : "—")}</b><span>${esc(t(h, "en.cost_so_far"))}</span></div>`;
      const kwhK = `<div class="kpi ${c.big === "kwh" ? "big" : ""}"><b>${esc(nf(h, house, 1))} kWh</b><span>${esc(t(h, "en.used"))}</span></div>`;
      const hours = this._hours();
      return `<ha-card>
        <div class="head"><button class="head-btn" data-open><span class="title grow">${esc(t(h, "en.today"))}</span></button>
          ${diff != null && Math.abs(diff) >= 0.05 ? `<span class="muted">${esc(t(h, diff > 0 ? "en.more_than_yday" : "en.less_than_yday", { kwh: nf(h, Math.abs(diff), 1) }))}</span>` : ""}</div>
        <div class="kpis">${c.big === "kwh" ? kwhK + costK : costK + kwhK}
          ${hasSun ? `<div class="kpi"><b>${sunPct}%</b><span>${esc(t(h, "en.from_sun"))}</span></div>` : ""}
          ${(r.grid_out ?? 0) > 0 ? `<div class="kpi"><b>${esc(nf(h, r.grid_out, 1))} kWh</b><span>${esc(t(h, "en.returned"))}${r.earn_out != null ? ` (+${esc(eur(h, r.earn_out))})` : ""}</span></div>` : ""}
        </div>
        ${house > 0 || src[2] > 0 ? `<div class="stack" role="img" aria-label="${esc(t(h, "en.src_aria", { sun: nf(h, src[0]), grid: nf(h, src[1]), back: nf(h, src[2]) }))}">
          ${src.map((v, i) => v > 0 ? `<span class="${["sun", "grid", "back"][i]}-bg" style="width:${((v / tot) * 100).toFixed(1)}%"></span>` : "").join("")}</div>
        <div class="lg">${hasSun ? `<span><i class="sun-bg"></i>${esc(t(h, "en.lg_sun", { kwh: nf(h, src[0]) }))}</span>` : ""}<span><i class="grid-bg"></i>${esc(t(h, "en.lg_grid", { kwh: nf(h, src[1]) }))}</span>${src[2] > 0 ? `<span><i class="back-bg"></i>${esc(t(h, "en.lg_back", { kwh: nf(h, src[2]) }))}</span>` : ""}</div>` : ""}
        ${c.show_chart ? `<div style="display:flex;flex-direction:column;gap:4px">${barsHTML(hours, t(h, "en.hours_aria"))}
          <div class="axis"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div><div class="readout" aria-live="polite"></div></div>` : ""}
      </ha-card>`;
    }
    bind() {
      this.shadowRoot.querySelector("[data-open]")?.addEventListener("click", () => navigate(`/${DOMAIN}?view=energy`));
      const hours = this._hours();
      this.bindBars((i) => hours[i]?.label ?? "");
    }
  }

  // ---------------------------------------------------------------- 7 solar
  class SolarCard extends EnergyCard {
    static get cardType() { return "solar"; }
    static get css() { return ENERGY_CSS; }
    static get sources() { return ["o2", "plan"]; }
    static defaults() { return { peak_kw: null, show_next: true }; }
    static getStubConfig() { return {}; }
    _hours() {
      const h = this._hass, o = this._d.o2, hr = o.hour ?? new Date().getHours();
      const done = o.hours?.solar ?? [];
      const fc = new Map(planHours(this._d.plan).map((x) => [new Date(x.t).getHours(), x.sun]));
      const today = [];
      for (let i = 0; i < 24; i++) {
        const v = i < hr ? done[i] ?? 0 : i === hr ? Math.max(done[i] ?? 0, 0) : fc.get(i) ?? 0;
        today.push({ i, v, fc: i > hr });
      }
      // Only the sunny part of the day: first to last hour with sun (or 6–21).
      const lit = today.filter((x) => x.v > 0.005).map((x) => x.i);
      const from = lit.length ? Math.min(...lit) : 6, to = lit.length ? Math.max(...lit) : 21;
      const shown = today.slice(from, to + 1);
      const max = Math.max(0.05, ...shown.map((x) => x.v));
      return { from, to, items: shown.map((x) => ({ h: (x.v / max) * 100, cls: x.fc ? "fc" : "sun", now: x.i === hr,
        label: `${String(x.i).padStart(2, "0")}:00 ${x.fc ? t(h, "en.expected") : t(h, "en.made")} ${nf(h, x.v, 2)} kWh` })), rest: today.filter((x) => x.fc).reduce((a, x) => a + x.v, 0) };
    }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, o = this._d.o2, c = this._config;
      if (!o.has_solar && o.now?.solar_w == null) return `<ha-card><div class="msg">${esc(t(h, "en.no_solar"))}</div></ha-card>`;
      const now = o.now?.solar_w ?? 0, made = o.today?.solar ?? 0;
      const hrs = this._hours();
      const next24 = planHours(this._d.plan).reduce((a, x) => a + (x.sun ?? 0), 0);
      const peak = Number(c.peak_kw) || 0;
      return `<ha-card>
        <div class="head"><span class="title grow">${esc(t(h, "en.solar"))}</span>${peak ? `<span class="muted">${esc(nf(h, peak, 1))} kWp</span>` : ""}</div>
        <div class="kpis">
          <div class="kpi big"><b>${esc(watts(h, now))}</b><span>${esc(peak ? t(h, "en.now_pct", { pct: Math.round((now / 1000 / peak) * 100) }) : t(h, "en.now"))}</span></div>
          <div class="kpi"><b>${esc(nf(h, made, 1))} kWh</b><span>${esc(this._d.plan ? t(h, "en.today_expected", { kwh: nf(h, made + hrs.rest, 1) }) : t(h, "en.today"))}</span></div>
        </div>
        <div style="display:flex;flex-direction:column;gap:4px">${barsHTML(hrs.items, t(h, "en.sun_aria"))}
          <div class="axis"><span>${String(hrs.from).padStart(2, "0")}</span><span>${String(hrs.to).padStart(2, "0")}</span></div><div class="readout" aria-live="polite"></div></div>
        <div class="lg"><span><i class="sun-bg"></i>${esc(t(h, "en.made"))}</span>${this._d.plan ? `<span><i style="border:1.5px dashed var(--rc-sun);box-sizing:border-box"></i>${esc(t(h, "en.expected"))}</span>` : ""}</div>
        ${c.show_next && this._d.plan ? `<div class="note">${esc(t(h, "en.next24_sun", { kwh: nf(h, next24, 1) }))}</div>` : ""}
      </ha-card>`;
    }
    bind() {
      const hrs = this._hours();
      this.bindBars((i) => hrs.items[i]?.label ?? "");
    }
  }

  // ---------------------------------------------------------------- 8 price
  // Cheapest / dearest run of n hours in the next 24 h (blocks don't overlap).
  const priceBlocks = (hours, n, count, dear) => {
    const out = [], used = new Set();
    for (let k = 0; k < count; k++) {
      let best = null;
      for (let i = 0; i + n <= hours.length; i++) {
        const win = hours.slice(i, i + n);
        if (win.some((x, j) => x.p == null || used.has(i + j))) continue;
        const avg = win.reduce((a, x) => a + x.p, 0) / n;
        if (!best || (dear ? avg > best.avg : avg < best.avg)) best = { i, avg };
      }
      if (!best) break;
      for (let j = 0; j < n; j++) used.add(best.i + j);
      out.push({ start: hours[best.i].t, end: hours[best.i + n - 1].t + 3600e3, avg: best.avg, i: best.i });
    }
    return out;
  };
  class PriceCard extends EnergyCard {
    static get cardType() { return "price"; }
    static get css() { return ENERGY_CSS; }
    static get sources() { return ["plan"]; }
    static defaults() { return { block_hours: 3, blocks: 2, show_dear: true, show_chart: true }; }
    static getStubConfig() { return {}; }
    _model() {
      const h = this._hass, c = this._config;
      const hours = planHours(this._d.plan);
      const n = Math.max(1, Math.min(6, Number(c.block_hours) || 3));
      const cheap = priceBlocks(hours, n, Math.max(1, Math.min(3, Number(c.blocks) || 2)), false);
      const dear = c.show_dear ? priceBlocks(hours, n, 1, true) : [];
      const inCheap = new Set(cheap.flatMap((b) => Array.from({ length: n }, (_, j) => b.i + j)));
      const inDear = new Set(dear.flatMap((b) => Array.from({ length: n }, (_, j) => b.i + j)));
      const ps = hours.filter((x) => x.p != null).map((x) => x.p);
      const lo = Math.min(0, ...ps), hi = Math.max(0.01, ...ps);
      const items = hours.map((x, i) => ({ h: x.p == null ? 3 : ((x.p - lo) / (hi - lo || 1)) * 100, now: i === 0,
        cls: inCheap.has(i) ? "cheap" : inDear.has(i) ? "dear" : x.p == null ? "future" : "",
        label: `${hourLabel(h, x.t)} ${x.p == null ? "—" : `${ct(h, x.p)} / kWh`}` }));
      return { hours, cheap, dear, items, neg: ps.some((p) => p < 0) };
    }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, c = this._config, m = this._model();
      if (!m.hours.some((x) => x.p != null)) return `<ha-card><div class="msg">${esc(t(h, "en.no_prices"))}</div></ha-card>`;
      const now = m.hours[0]?.p;
      const row = (b, cls, key) => `<div class="row ${cls}"><span>${esc(`${hm(h, b.start)}–${hm(h, b.end)}`)}${key ? ` <b>${esc(t(h, key))}</b>` : ""}</span><span>${esc(ct(h, b.avg))}</span></div>`;
      const first = m.hours[0]?.t, last = m.hours[m.hours.length - 1]?.t;
      return `<ha-card>
        <div class="head"><button class="head-btn" data-open><span class="title grow">${esc(t(h, "en.price"))}</span></button><span style="font-size:13px">${esc(t(h, "en.now_price"))} <b>${esc(ct(h, now))}</b> /kWh</span></div>
        ${c.show_chart ? `<div style="display:flex;flex-direction:column;gap:4px">${barsHTML(m.items, t(h, "en.price_aria"))}
          <div class="axis"><span>${esc(first ? hm(h, first) : "")}</span><span>${esc(last ? hm(h, last + 3600e3) : "")}</span></div><div class="readout" aria-live="polite"></div></div>` : ""}
        <div class="rows">
          ${m.cheap.map((b, i) => row(b, "good", i === 0 ? "en.cheapest" : "")).join("")}
          ${m.dear.map((b) => row(b, "bad", "en.dearest")).join("")}
        </div>
        ${m.neg ? `<div class="chip good" style="align-self:flex-start">${esc(t(h, "en.negative"))}</div>` : ""}
      </ha-card>`;
    }
    bind() {
      this.shadowRoot.querySelector("[data-open]")?.addEventListener("click", () => navigate(`/${DOMAIN}?view=energy`));
      const m = this._model();
      this.bindBars((i) => m.items[i]?.label ?? "");
    }
    getGridOptions() { return { columns: 12, min_columns: 6 }; }
  }

  // ---------------------------------------------------------------- 13 EV
  class EvCard extends EnergyCard {
    static get cardType() { return "ev"; }
    static get css() { return ENERGY_CSS; }
    static get sources() { return ["status", "plan"]; }
    static defaults() { return { show_plan: true }; }
    static getStubConfig() { return {}; }
    waitHTML() {
      const h = this._hass, d = this._d ?? {};
      if (d.status_err) return `<ha-card><div class="msg">${esc(t(h, "no_rc"))}</div></ha-card>`;
      if (!d.status) return `<ha-card><div class="msg">${esc(t(h, "e.loading"))}</div></ha-card>`;
      if (!d.status.car) return `<ha-card><div class="msg">${esc(t(h, "ev.not_set"))}</div></ha-card>`;
      return "";
    }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, car = this._d.status.car, c = this._config;
      const name = car.name || t(h, "en.car");
      const soc = car.soc, est = car.soc_est ?? soc;
      const sub = [car.room ? areaName(h, car.room) : "", this._d.status.three ? `${t(h, "ev.phase")} ${car.phase}` : ""].filter(Boolean).join(" · ");
      const facts = [
        car.kwh != null ? t(h, "ev.kwh_of", { kwh: nf(h, car.kwh, 1), total: nf(h, car.battery_kwh, 1) }) : "",
        car.charging && car.full_at ? t(h, "ev.full_at", { time: hm(h, car.full_at) }) : "",
        car.charging && car.since ? t(h, "ev.since", { time: hm(h, car.since), kwh: nf(h, car.charged_kwh ?? 0, 1) }) : "",
        car.cost != null ? t(h, "ev.cost", { eur: eur(h, car.cost) }) : "",
        !car.charging && car.plugged != null ? t(h, car.plugged ? "ev.plugged" : "ev.unplugged") : "",
      ].filter(Boolean);
      const blk = (this._d.plan?.devices ?? []).filter((d) => d.kind === "car" && d.block && !d.done && new Date(d.block.end) > new Date())
        .sort((a, b) => new Date(a.block.start) - new Date(b.block.start))[0];
      return `<ha-card>
        <div class="head">
          <span class="ico ${car.charging ? "on" : ""}" style="${car.charging ? "background:color-mix(in srgb,var(--rc-car) 22%,transparent);color:var(--rc-car)" : ""}"><ha-icon icon="${car.charging ? "mdi:car-electric" : "mdi:car"}"></ha-icon></span>
          <span class="grow"><span class="title" style="display:block">${esc(car.charging ? t(h, "ev.charging", { name, kw: `${nf(h, car.kw, 1)} kW` }) : t(h, "ev.not_charging", { name }))}</span><span class="sub">${esc(sub)}</span></span>
          ${soc != null ? `<span style="font-size:20px;font-weight:700">${est - soc >= 0.5 ? "≈ " : ""}${Math.round(est)}%</span>` : ""}
        </div>
        ${soc != null ? `<div class="soc" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(est)}" aria-label="${esc(t(h, "ev.battery"))}">
          <span style="left:0;width:${Math.max(0, Math.min(100, soc))}%;background:var(--rc-car)"></span>
          ${est - soc >= 0.5 ? `<span style="left:${Math.min(100, soc)}%;width:${Math.max(0, Math.min(100, est) - Math.min(100, soc))}%;background:color-mix(in srgb,var(--rc-car) 45%,transparent);border-radius:0 6px 6px 0"></span>` : ""}
        </div>` : ""}
        ${facts.length ? `<div class="chips">${facts.map((f) => `<span class="chip">${esc(f)}</span>`).join("")}</div>` : ""}
        ${c.show_plan && blk ? `<div class="note">${esc(t(h, "ev.planned", { from: hm(h, blk.block.start), to: hm(h, blk.block.end) }))}</div>` : ""}
      </ha-card>`;
    }
  }

  // ---------------------------------------------------------------- 9 cost
  class CostCard extends EnergyCard {
    static get cardType() { return "cost"; }
    static get css() { return ENERGY_CSS; }
    static get sources() { return ["bill"]; }
    static defaults() { return { show_termijn: true, show_split: true }; }
    static getStubConfig() { return {}; }
    waitHTML() {
      const h = this._hass, d = this._d ?? {};
      if (d.bill_err) return `<ha-card><div class="msg">${esc(t(h, "no_rc"))}</div></ha-card>`;
      if (!d.bill) return `<ha-card><div class="msg">${esc(t(h, "e.loading"))}</div></ha-card>`;
      if (!d.bill.month) return `<ha-card><div class="msg">${esc(t(h, "en.not_set"))}</div></ha-card>`;
      return "";
    }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, b = this._d.bill, c = this._config;
      const [y, m] = b.month.split("-").map(Number);
      const month = new Date(y, m - 1, 1).toLocaleDateString(lang(h), { month: "long" });
      const term = c.show_termijn && b.termijn != null ? b.termijn : null;
      const scale = Math.max(1, b.forecast ?? 0, term ?? 0, b.total ?? 0) * 1.08;
      const warn = b.diff != null && term != null && Math.abs(b.diff) > term * 0.05;
      return `<ha-card>
        <div class="head"><button class="head-btn" data-open><span class="title grow">${esc(t(h, "co.title", { month }))}</span></button><span class="muted">${esc(t(h, "co.day", { d: b.upto, n: b.days }))}</span></div>
        <div class="kpis">
          <div class="kpi big"><b>${esc(eur(h, b.total))}</b><span>${esc(t(h, "en.cost_so_far"))}</span></div>
          ${b.forecast != null ? `<div class="kpi"><b>${esc(eur(h, b.forecast))}</b><span>${esc(t(h, "co.forecast"))}</span></div>` : ""}
        </div>
        <div style="display:flex;flex-direction:column;gap:4px">
          <div class="soc" role="img" aria-label="${esc(t(h, "co.bar_aria", { total: eur(h, b.total), forecast: eur(h, b.forecast) }))}" style="height:10px">
            ${b.forecast != null ? `<span style="left:0;width:${((b.forecast / scale) * 100).toFixed(1)}%;background:var(--divider-color,#ddd)"></span>` : ""}
            <span style="left:0;width:${((b.total / scale) * 100).toFixed(1)}%;background:var(--secondary-text-color)"></span>
            ${term != null ? `<span style="left:${((term / scale) * 100).toFixed(1)}%;width:2px;border-radius:0;background:var(--primary-text-color)"></span>` : ""}
          </div>
          ${term != null ? `<div class="axis"><span>${esc(eur(h, 0))}</span><span>${esc(t(h, "co.termijn", { eur: eur(h, term) }))}</span></div>` : ""}
        </div>
        ${warn ? `<div class="row ${b.diff > 0 ? "bad" : "good"}"><span>${esc(t(h, b.diff > 0 ? "co.over" : "co.under", { eur: eur(h, Math.abs(b.diff)) }))}</span></div>` : ""}
        ${c.show_split ? `<div style="display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;font-size:14px">
          <span>${esc(t(h, "co.elec"))}</span><span>${esc(eur(h, b.elec))}</span>
          ${b.gas != null ? `<span>${esc(t(h, "co.gas"))}</span><span>${esc(eur(h, b.gas))}</span>` : ""}
          ${b.fixed ? `<span>${esc(t(h, "co.fixed"))}</span><span>${esc(eur(h, b.fixed))}</span>` : ""}
        </div>` : ""}
      </ha-card>`;
    }
    bind() { this.shadowRoot.querySelector("[data-open]")?.addEventListener("click", () => navigate(`/${DOMAIN}?view=energy`)); }
  }

  // ---------------------------------------------------------------- 10 usage per room
  class UsageCard extends EnergyCard {
    static get cardType() { return "usage"; }
    static get css() { return ENERGY_CSS; }
    static get sources() { return []; }
    static defaults() { return { period: "week", max_rooms: 6, unit: "kwh", show_rest: true }; }
    static getStubConfig() { return {}; }
    _fetch() {
      if (!this._hass) return;
      this._d = this._d ?? {};
      const period = this._period ?? this._config?.period ?? "week";
      fetchShared(this._hass, `${DOMAIN}/energy_usage`, 300000, { period }).then((v) => {
        if (this._d.usage !== v) { this._d.usage = v; this._dirty(); }
      }).catch(() => { this._d.usage_err = true; this._dirty(); });
    }
    waitHTML() {
      const h = this._hass, d = this._d ?? {};
      if (d.usage_err) return `<ha-card><div class="msg">${esc(t(h, "no_rc"))}</div></ha-card>`;
      if (!d.usage) return `<ha-card><div class="msg">${esc(t(h, "e.loading"))}</div></ha-card>`;
      return "";
    }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, u = this._d.usage, c = this._config;
      const period = this._period ?? c.period ?? "week";
      const money = c.unit === "eur";
      const n = Math.max(1, Number(c.max_rooms) || 6);
      const rows = (u.rooms ?? []).map((r) => ({ key: r.area, n: areaName(h, r.area), kwh: r.kwh, cost: r.cost }));
      let shown = rows.slice(0, n);
      const rest = rows.slice(n);
      if (rest.length) shown.push({ n: t(h, "us.other"), kwh: rest.reduce((a, r) => a + r.kwh, 0), cost: rest.reduce((a, r) => a + (r.cost ?? 0), 0), other: true });
      if (u.car) shown.push({ n: t(h, "en.car"), kwh: u.car.kwh, cost: u.car.cost, other: true });
      if (c.show_rest && u.rest) shown.push({ n: t(h, "us.unassigned"), kwh: u.rest.kwh, cost: u.rest.cost, other: true });
      const val = (r) => money ? r.cost ?? 0 : r.kwh ?? 0;
      const max = Math.max(0.01, ...shown.map(val));
      const fmt = (r) => money ? eur(h, r.cost) : `${nf(h, r.kwh, 1)} kWh`;
      return `<ha-card>
        <div class="head" style="flex-wrap:wrap"><span class="title" style="flex:1 0 auto">${esc(t(h, "us.title"))}</span>
          <span class="seg" role="group" aria-label="${esc(t(h, "us.period"))}" style="padding:2px">${["day", "week", "month"].map((p) =>
            `<button class="chip" data-period="${p}" aria-pressed="${p === period}" style="min-height:32px;${p === period ? "background:var(--card-background-color,#fff);" : "background:none;"}">${esc(t(h, `us.p_${p}`))}</button>`).join("")}</span></div>
        ${shown.length ? `<div class="rows" style="gap:8px">${shown.map((r) => `<div style="display:grid;grid-template-columns:minmax(70px,120px) minmax(0,1fr) auto;gap:10px;align-items:center;font-size:14px">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(r.n)}</span>
          <span class="track" style="height:10px"><span style="width:${((val(r) / max) * 100).toFixed(1)}%;background:${r.other ? "var(--divider-color,#ccc)" : "var(--secondary-text-color)"};border-radius:0 4px 4px 0"></span></span>
          <span style="text-align:right;white-space:nowrap">${esc(fmt(r))}</span></div>`).join("")}</div>` : `<div class="msg">${esc(t(h, "us.none"))}</div>`}
        <div class="note">${esc(t(h, "us.total", { kwh: nf(h, u.house, 1), eur: eur(h, u.cost) }))}</div>
      </ha-card>`;
    }
    bind() {
      this.shadowRoot.querySelectorAll("[data-period]").forEach((b) => b.addEventListener("click", () => {
        this._period = b.dataset.period;
        this._fetch();
        this._html = "";
        this._dirty();
      }));
    }
  }

  // ---------------------------------------------------------------- 11 heatmap
  class HeatmapCard extends EnergyCard {
    static get cardType() { return "heatmap"; }
    static get css() { return ENERGY_CSS + `
      .hm { display: flex; flex-direction: column; gap: 3px; }
      .hm-row { display: flex; gap: 6px; align-items: center; }
      .hm-row > span { width: 22px; flex: 0 0 auto; font-size: 11px; color: var(--secondary-text-color); }
      .hm-cells { flex: 1; display: grid; grid-template-columns: repeat(24, minmax(0, 1fr)); gap: 2px; }
      .hm-cells button { all: unset; height: 14px; border-radius: 2px; background: var(--primary-color, #03a9f4); cursor: pointer; }
      .hm-cells button:focus-visible { outline: 2px solid var(--primary-text-color); }`; }
    static get sources() { return []; }
    static defaults() { return { show_summary: true }; }
    static getStubConfig() { return {}; }
    _fetch() {
      if (!this._hass) return;
      this._d = this._d ?? {};
      fetchShared(this._hass, `${DOMAIN}/energy_usage`, 300000, { period: "week" }).then((v) => {
        if (this._d.usage !== v) { this._d.usage = v; this._dirty(); }
      }).catch(() => { this._d.usage_err = true; this._dirty(); });
    }
    waitHTML() { return UsageCard.prototype.waitHTML.call(this); }
    _days() {
      const h = this._hass;
      // Monday first; names in the user's language.
      const base = new Date(2024, 0, 1); // a Monday
      return Array.from({ length: 7 }, (_, i) => new Date(base.getTime() + i * 864e5).toLocaleDateString(lang(h), { weekday: "short" }).replace(".", ""));
    }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, heat = this._d.usage.heat ?? {}, grid = heat.grid ?? [];
      const all = grid.filter(Boolean).flat();
      if (!all.length) return `<ha-card><div class="msg">${esc(t(h, "hm.none"))}</div></ha-card>`;
      const max = Math.max(0.01, ...all);
      const days = this._days();
      // Peak: the hour with the highest average over the week.
      const avg = Array.from({ length: 24 }, (_, k) => {
        const v = grid.filter(Boolean).map((r) => r[k]);
        return v.reduce((a, x) => a + x, 0) / Math.max(1, v.length);
      });
      const peak = avg.indexOf(Math.max(...avg));
      let topDay = -1, topV = -1;
      grid.forEach((r, i) => { if (r) { const s = r.reduce((a, x) => a + x, 0); if (s > topV) { topV = s; topDay = i; } } });
      return `<ha-card>
        <div><div class="title">${esc(t(h, "hm.title"))}</div><div class="sub">${esc(t(h, "hm.weeks"))}</div></div>
        <div class="hm" role="img" aria-label="${esc(t(h, "hm.aria"))}">
          ${grid.map((r, d) => `<div class="hm-row"><span>${esc(days[d])}</span><div class="hm-cells">${(r ?? Array(24).fill(null)).map((v, k) =>
            `<button data-d="${d}" data-k="${k}" aria-label="${esc(`${days[d]} ${String(k).padStart(2, "0")}:00 ${v == null ? "—" : `${nf(h, v, 2)} kWh`}`)}" style="opacity:${v == null ? 0.05 : (0.12 + 0.88 * (v / max)).toFixed(2)}"></button>`).join("")}</div></div>`).join("")}
        </div>
        <div class="axis" style="padding-left:28px"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div>
        <div style="display:flex;align-items:center;gap:4px;font-size:12px"><span class="muted">${esc(t(h, "hm.low"))}</span>${[0.12, 0.35, 0.6, 0.85, 1].map((o) =>
          `<i style="display:inline-block;width:14px;height:10px;border-radius:2px;background:var(--primary-color,#03a9f4);opacity:${o}"></i>`).join("")}<span class="muted">${esc(t(h, "hm.high"))}</span></div>
        <div class="readout" aria-live="polite">${this._config.show_summary ? esc(t(h, "hm.summary", { from: String(peak).padStart(2, "0"), to: String((peak + 1) % 24).padStart(2, "0"), day: days[topDay] ?? "" })) : ""}</div>
      </ha-card>`;
    }
    bind() {
      const out = this.shadowRoot.querySelector(".readout");
      this.shadowRoot.querySelectorAll(".hm-cells button").forEach((b) => b.addEventListener("click", () => { if (out) out.textContent = b.getAttribute("aria-label"); }));
    }
    getGridOptions() { return { columns: 12, min_columns: 6 }; }
  }

  // ---------------------------------------------------------------- 12 rules
  class RulesCard extends EnergyCard {
    static get cardType() { return "rules"; }
    static get css() { return ENERGY_CSS + `.rl { display: flex; gap: 10px; align-items: center; padding: 8px 0; border-top: 1px solid var(--divider-color, #e0e0e0); }`; }
    static get sources() { return ["rules"]; }
    static defaults() { return { only_active: false, max: 6 }; }
    static getStubConfig() { return {}; }
    waitHTML() {
      const h = this._hass, d = this._d ?? {};
      if (d.rules_err) return `<ha-card><div class="msg">${esc(t(h, "no_rc"))}</div></ha-card>`;
      if (!d.rules) return `<ha-card><div class="msg">${esc(t(h, "e.loading"))}</div></ha-card>`;
      return "";
    }
    _why(r) {
      const h = this._hass;
      if (!r.why) return "";
      const k = `rw.${r.why}`;
      if (!T.en[k]) return "";
      return t(h, k, { kw: nf(h, r.kw, 1), eur: ct(h, r.eur), start: r.start ? hm(h, r.start) : "", end: r.end ? hm(h, r.end) : "",
        from: r.from ? hm(h, r.from) : "", until: r.until ? hm(h, r.until) : "", max: nf(h, r.max_h, 1) });
    }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, st = this._d.rules, c = this._config;
      const kind = (r) => r.mode === "off" ? "off" : r.mode === "auto" ? (r.want === true ? "aact" : "auto") : r.want === true ? "act" : "adv";
      let rules = (st.rules ?? []).map((r) => ({ ...r, k: kind(r) }));
      const active = rules.filter((r) => r.k === "aact" || r.k === "act").length;
      if (c.only_active) rules = rules.filter((r) => r.k !== "off" && (r.k === "aact" || r.k === "act" || r.start));
      rules = rules.slice(0, Math.max(1, Number(c.max) || 6));
      const tone = { aact: "good", act: "good", auto: "info", adv: "", off: "" };
      return `<ha-card>
        <div class="head"><button class="head-btn" data-open><span class="title grow">${esc(t(h, "rl.title"))}</span></button><span class="muted">${esc(st.paused ? t(h, "rl.paused") : t(h, "rl.active", { n: active }))}</span></div>
        ${rules.length ? rules.map((r) => `<div class="rl"><div class="grow"><div style="font-weight:500;font-size:14px">${esc(r.name)}</div>
          <div class="muted" style="font-size:12px">${esc([this._why(r), (r.targets ?? []).map((x) => x.name).join(", ")].filter(Boolean).join(" · "))}</div></div>
          <span class="chip ${tone[r.k]}">${esc(t(h, `rl.st_${r.k}`))}</span></div>`).join("") : `<div class="msg">${esc(t(h, "rl.none"))}</div>`}
        ${(st.advice ?? []).length ? `<div class="note">${(st.advice ?? []).slice(0, 2).map((a) => esc(t(h, a.want ? "rl.adv_on" : "rl.adv_off", { dev: a.name, rule: a.rule_name ?? "" }))).join("<br>")}</div>` : ""}
      </ha-card>`;
    }
    bind() { this.shadowRoot.querySelector("[data-open]")?.addEventListener("click", () => navigate(`/${DOMAIN}?view=energy`)); }
  }

  // ---------------------------------------------------------------- 14 climate
  class ClimateCard extends EnergyCard {
    static get cardType() { return "climate"; }
    static get css() { return ENERGY_CSS + `.cl { display: flex; gap: 10px; align-items: center; padding-top: 8px; border-top: 1px solid var(--divider-color, #e0e0e0); }
      .cl .btn { flex: 0 0 auto; min-width: 64px; }`; }
    static get sources() { return ["heat"]; }
    static defaults() { return { areas: [], show_watts: true, show_outdoor: true }; }
    static getStubConfig() { return {}; }
    waitHTML() {
      const h = this._hass, d = this._d ?? {};
      if (d.heat_err) return `<ha-card><div class="msg">${esc(t(h, "no_rc"))}</div></ha-card>`;
      if (!d.heat) return `<ha-card><div class="msg">${esc(t(h, "e.loading"))}</div></ha-card>`;
      return "";
    }
    _area(id) {
      const h = this._hass, e = h.entities?.[id];
      return e?.area_id || (e?.device_id ? h.devices?.[e.device_id]?.area_id : null) || null;
    }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, d = this._d.heat, c = this._config;
      const want = Array.isArray(c.areas) ? c.areas : [];
      const split = {};
      for (const u of d.outdoor ?? []) for (const [k, w] of Object.entries(u.split ?? {})) split[k] = (split[k] ?? 0) + w;
      const list = (d.climates ?? []).map((id) => ({ id, st: h.states[id], area: this._area(id) }))
        .filter((x) => x.st && (!want.length || want.includes(x.area)));
      const outdoorW = (d.outdoor ?? []).reduce((a, u) => a + (u.watts ?? 0), 0);
      const mode = (s) => s === "off" ? t(h, "off") : T.en[`cl.${s}`] ? t(h, `cl.${s}`) : s;
      const num = (v) => v == null ? "—" : `${nf(h, v, 1)} °C`;
      return `<ha-card>
        <div class="head"><span class="title grow">${esc(t(h, "cl.title"))}</span>${c.show_outdoor && (d.outdoor ?? []).length ? `<span class="muted">${esc(t(h, "cl.outdoor", { w: watts(h, outdoorW) }))}</span>` : ""}</div>
        ${list.length ? list.map((x) => {
          const a = x.st.attributes ?? {}, on = x.st.state !== "off" && x.st.state !== "unavailable";
          const w = split[x.id];
          const sub = [mode(x.st.state), a.fan_mode ? t(h, "cl.fan", { fan: a.fan_mode }) : ""].filter(Boolean).join(" · ");
          return `<div class="cl"><div class="grow"><div style="font-weight:500;font-size:14px">${esc(x.area ? areaName(h, x.area) : a.friendly_name || x.id)}</div><div class="muted" style="font-size:12px">${esc(sub)}</div></div>
            <div style="text-align:right;font-size:14px;white-space:nowrap"><div style="font-weight:700">${esc(num(a.current_temperature))}</div><div class="muted" style="font-size:12px">${esc([a.temperature != null ? t(h, "cl.target", { t: nf(h, a.temperature, 1) }) : "", c.show_watts && on && w != null ? watts(h, w) : ""].filter(Boolean).join(" · "))}</div></div>
            <button class="btn" data-cl="${esc(x.id)}" aria-pressed="${on}" aria-label="${esc(`${a.friendly_name || x.id}: ${on ? t(h, "on") : t(h, "off")}`)}">${esc(on ? t(h, "on") : t(h, "off"))}</button></div>`;
        }).join("") : `<div class="msg">${esc(t(h, "cl.none"))}</div>`}
      </ha-card>`;
    }
    bind() {
      this.shadowRoot.querySelectorAll("[data-cl]").forEach((b) => b.addEventListener("click", () => {
        const st = this._hass.states[b.dataset.cl];
        callService(this._hass, "climate", st?.state === "off" ? "turn_on" : "turn_off", { entity_id: b.dataset.cl });
      }));
    }
  }

  // ---------------------------------------------------------------- 15 presence
  class PresenceCard extends EnergyCard {
    static get cardType() { return "presence"; }
    static get css() { return ENERGY_CSS + `.pp { display: flex; gap: 12px; align-items: center; }
      .av { width: 40px; height: 40px; border-radius: 50%; flex: 0 0 auto; display: flex; align-items: center; justify-content: center; font-weight: 700;
        background: var(--secondary-background-color, #eee); color: var(--secondary-text-color); background-size: cover; background-position: center; }
      .av.home { background-color: color-mix(in srgb, var(--rc-good) 20%, transparent); color: var(--rc-good); }`; }
    static get sources() { return ["alarm"]; }
    static defaults() { return { persons: [], show_distance: true, show_late: true }; }
    static getStubConfig() { return {}; }
    // Works without the alarm too: then persons from hass.states.
    waitHTML() { return ""; }
    _people() {
      const h = this._hass, c = this._config, al = this._d?.alarm;
      const fromAlarm = new Map((al?.persons ?? []).map((p) => [p.id, p]));
      let ids = Array.isArray(c.persons) && c.persons.length ? c.persons : (al?.persons ?? []).map((p) => p.id);
      if (!ids.length) ids = Object.keys(h.states).filter((id) => id.startsWith("person.")).sort();
      return ids.map((id) => ({ id, st: h.states[id], a: fromAlarm.get(id) })).filter((x) => x.st);
    }
    renderHTML() {
      const h = this._hass, c = this._config;
      const people = this._people();
      const late = new Map(lateHomeSwitches(h).map((s) => [s.attributes.person, s]));
      const home = people.filter((p) => p.st.state === "home").length;
      return `<ha-card>
        <div class="head"><span class="title grow">${esc(t(h, "pr.title"))}</span><span class="muted">${esc(t(h, "pr.count", { n: home, total: people.length }))}</span></div>
        ${people.length ? people.map((p) => {
          const isHome = p.st.state === "home";
          const name = p.st.attributes.friendly_name || p.id;
          const zone = !isHome && p.st.state !== "not_home" ? p.st.state : "";
          const km = c.show_distance && !isHome && p.a?.km != null ? t(h, "pr.km", { km: nf(h, p.a.km, p.a.km < 10 ? 1 : 0) }) : "";
          const since = p.st.last_changed ? t(h, isHome ? "pr.home_since" : "pr.away_since", { time: hm(h, p.st.last_changed) }) : "";
          const pic = p.st.attributes.entity_picture;
          const ls = late.get(p.id);
          return `<div class="pp">
            <span class="av ${isHome ? "home" : ""}" style="${pic ? `background-image:url('${esc(pic)}')` : ""}" aria-hidden="true">${pic ? "" : esc(name.slice(0, 1).toUpperCase())}</span>
            <button class="head-btn grow" data-more="${esc(p.id)}" style="min-height:40px;display:block"><span style="display:block;font-weight:500;font-size:14px">${esc(name)}</span><span class="muted" style="font-size:12px">${esc([zone, km, since].filter(Boolean).join(" · "))}</span></button>
            ${c.show_late && ls && !isHome ? `<button class="chip ${ls.state === "on" ? "on" : ""}" data-late="${esc(ls.entity_id)}" aria-pressed="${ls.state === "on"}">${esc(t(h, "pr.late"))}</button>` : ""}
            <span class="chip ${isHome ? "good" : ""}">${esc(t(h, isHome ? "pr.home" : "pr.away"))}</span>
          </div>`;
        }).join("") : `<div class="msg">${esc(t(h, "pr.none"))}</div>`}
      </ha-card>`;
    }
    bind() {
      this.shadowRoot.querySelectorAll("[data-more]").forEach((b) => b.addEventListener("click", () => moreInfo(this, b.dataset.more)));
      this.shadowRoot.querySelectorAll("[data-late]").forEach((b) => b.addEventListener("click", () => callService(this._hass, "switch", "toggle", { entity_id: b.dataset.late })));
    }
  }

  // ---------------------------------------------------------------- 16 alarm
  const ALARM_SVC = { disarmed: "alarm_disarm", armed_home: "alarm_arm_home", armed_night: "alarm_arm_night", armed_away: "alarm_arm_away", armed_vacation: "alarm_arm_vacation" };
  const ALARM_FEAT = { armed_home: 1, armed_away: 2, armed_night: 4, armed_vacation: 32 };
  class AlarmCard extends EnergyCard {
    static get cardType() { return "alarm"; }
    static get css() { return ENERGY_CSS + `.abtn { display: grid; grid-template-columns: repeat(auto-fit, minmax(64px, 1fr)); gap: 6px; }
      :host([tile]) ha-card { gap: 6px; }`; }
    static get sources() { return ["alarm"]; }
    static defaults() { return { states: ["disarmed", "armed_home", "armed_night", "armed_away"], tile: false }; }
    static getStubConfig() { return {}; }
    waitHTML() {
      const h = this._hass, d = this._d ?? {};
      if (d.alarm_err) return `<ha-card><div class="msg">${esc(t(h, "no_rc"))}</div></ha-card>`;
      if (!d.alarm) return `<ha-card><div class="msg">${esc(t(h, "e.loading"))}</div></ha-card>`;
      if (!d.alarm.entity) return `<ha-card><div class="msg">${esc(t(h, "al.none"))}</div></ha-card>`;
      return "";
    }
    _label(state) { return T.en[`alarm.${state}`] ? t(this._hass, `alarm.${state}`) : state; }
    renderHTML() {
      const wait = this.waitHTML();
      if (wait) return wait;
      const h = this._hass, al = this._d.alarm, c = this._config;
      const st = h.states[al.entity];
      const state = st?.state ?? al.state ?? "unknown";
      const armed = state.startsWith("armed") || state === "triggered";
      const next = (al.upcoming ?? [])[0];
      const nextTxt = next ? t(h, "al.next", { time: hm(h, next.at), state: this._label(next.state ?? "") }) : "";
      const tone = state === "triggered" ? "background:var(--rc-bad);color:#fff" : armed ? "background:color-mix(in srgb,var(--rc-bad) 16%,transparent);color:var(--rc-bad)" : "";
      if (c.tile) {
        return `<ha-card style="${tone}"><button class="head-btn" data-more style="display:block;min-height:56px"><span class="title" style="display:block;color:inherit">${esc(t(h, "c.alarm"))}</span>
          <span class="sub" style="color:inherit">${esc([this._label(state), nextTxt].filter(Boolean).join(" · "))}</span></button></ha-card>`;
      }
      const feats = Number(st?.attributes?.supported_features ?? 63);
      const states = (c.states ?? []).filter((s) => s === "disarmed" || !ALARM_FEAT[s] || feats & ALARM_FEAT[s]);
      return `<ha-card>
        <div class="head">
          <span class="ico" style="${tone}"><ha-icon icon="${armed ? "mdi:shield-lock" : "mdi:shield-off-outline"}"></ha-icon></span>
          <button class="head-btn grow" data-more style="display:block"><span class="title" style="display:block">${esc(this._label(state))}</span>
            <span class="sub">${esc([al.since ? t(h, "al.since", { time: hm(h, al.since) }) : "", nextTxt].filter(Boolean).join(" · "))}</span></button>
        </div>
        <div class="abtn" role="group" aria-label="${esc(t(h, "al.choose"))}">${states.map((s) =>
          `<button class="btn ${s === "armed_away" ? "danger" : ""}" data-set="${s}" aria-pressed="${s === state}" style="min-width:0">${esc(t(h, `al.b_${s}`))}</button>`).join("")}</div>
        ${this._sure ? `<div class="row bad"><span>${esc(t(h, "al.sure", { state: this._label(this._sure) }))}</span></div>` : ""}
        <div class="note">${esc(al.all_away ? t(h, "al.all_away") : t(h, "al.home_n", { n: (al.persons ?? []).filter((p) => p.home).length }))}${al.slot?.name ? ` · ${esc(t(h, "al.slot", { name: al.slot.name }))}` : ""}</div>
      </ha-card>`;
    }
    bind() {
      const h = this._hass, al = this._d?.alarm;
      if (this._config.tile) this.setAttribute("tile", ""); else this.removeAttribute("tile");
      this.shadowRoot.querySelectorAll("[data-more]").forEach((b) => b.addEventListener("click", () => al?.entity && moreInfo(this, al.entity)));
      this.shadowRoot.querySelectorAll("[data-set]").forEach((b) => b.addEventListener("click", () => {
        const s = b.dataset.set, st = h.states[al.entity];
        // A panel that wants a code: Home Assistant's own dialog asks for it.
        if (st?.attributes?.code_format && (s === "disarmed" || st.attributes.code_arm_required !== false)) { moreInfo(this, al.entity); return; }
        if (s === "armed_away" && this._sure !== s) { this._sure = s; clearTimeout(this._sureT); this._sureT = setTimeout(() => { this._sure = null; this._dirty(); }, 4000); this._dirty(); return; }
        this._sure = null;
        callService(h, "alarm_control_panel", ALARM_SVC[s], { entity_id: al.entity });
        this._dirty();
      }));
    }
    getGridOptions() { return this._config?.tile ? { columns: 6, rows: 2, min_columns: 3 } : { columns: 6, min_columns: 6 }; }
  }

  // ---------------------------------------------------------------- 17 floor plan
  class FloorplanCard extends RcCard {
    static get cardType() { return "floorplan"; }
    static defaults() { return { floor: "", color: "light", tap: "toggle" }; }
    static getStubConfig() { return {}; }
    static get css() { return `svg { width: 100%; height: auto; display: block; touch-action: pan-y; }
      .rm { cursor: pointer; } .rm:focus-visible rect, .rm:focus-visible polygon { stroke: var(--primary-color); stroke-width: 3; }
      .rm text { font: 500 12px Roboto, sans-serif; fill: var(--primary-text-color); pointer-events: none; }`; }
    _rooms() {
      const h = this._hass, lay = this._rc?.settings?.layout?.rooms ?? {}, floor = this._config.floor;
      return Object.entries(lay).filter(([area, r]) => r && typeof r.x === "number" && (!h.areas || h.areas[area]))
        .filter(([area]) => !floor || (h.areas?.[area]?.floor_id ?? "") === floor).map(([area, r]) => ({ area, ...r }));
    }
    renderHTML() {
      const wait = this.rcState();
      if (wait) return wait;
      const h = this._hass, c = this._config;
      const rooms = this._rooms();
      if (!rooms.length) return `<ha-card><div class="msg">${esc(t(h, "fp.none"))}</div></ha-card>`;
      const pts = rooms.flatMap((r) => Array.isArray(r.points) && r.points.length >= 3 ? r.points.map((p) => [p.x ?? p[0], p.y ?? p[1]]) : [[r.x, r.y], [r.x + r.w, r.y + r.h]]);
      const x0 = Math.min(...pts.map((p) => p[0])), y0 = Math.min(...pts.map((p) => p[1]));
      const x1 = Math.max(...pts.map((p) => p[0])), y1 = Math.max(...pts.map((p) => p[1]));
      const pad = 8;
      const fs = Math.max(10, Math.min(x1 - x0, 1.6 * (y1 - y0)) / 22);
      let lit = 0;
      const shapes = rooms.map((r) => {
        const light = roomLight(h, r.area);
        const room = findRoom(this._rc, r.area);
        const on = light?.state === "on" || (room?.groups ?? []).some((g) => bundleLevel(h, g).on);
        if (on) lit++;
        const motion = motionSensor(h, r.area)?.state === "on";
        const open = (room?.door_sensors ?? []).some((id) => h.states[id]?.state === "on");
        const fill = on && c.color !== "none" ? "color-mix(in srgb, var(--rc-on) 30%, var(--card-background-color, #fff))" : "var(--card-background-color, #fff)";
        const stroke = open ? "var(--error-color, #db4437)" : on ? "var(--rc-on)" : "var(--divider-color, #ccc)";
        const dash = open ? 'stroke-dasharray="6 4"' : "";
        const poly = Array.isArray(r.points) && r.points.length >= 3;
        const shape = poly
          ? `<polygon points="${r.points.map((p) => `${p.x ?? p[0]},${p.y ?? p[1]}`).join(" ")}" fill="${fill}" stroke="${stroke}" stroke-width="2" ${dash}/>`
          : `<rect x="${r.x}" y="${r.y}" width="${r.w}" height="${r.h}" rx="6" fill="${fill}" stroke="${stroke}" stroke-width="2" ${dash}/>`;
        const name = areaName(h, r.area);
        const state = [on ? t(h, "on") : t(h, "off"), motion ? t(h, "motion") : "", open ? t(h, "fp.open") : ""].filter(Boolean).join(", ");
        return `<g class="rm" tabindex="0" role="button" data-area="${esc(r.area)}" aria-label="${esc(`${name}: ${state}`)}">${shape}
          <text x="${r.x + 8}" y="${r.y + fs + 6}" style="font-size:${fs}px">${esc(name)}</text>
          ${motion ? `<circle cx="${r.x + r.w - fs}" cy="${r.y + fs}" r="${fs / 2.4}" fill="var(--info-color, #039be5)"/>` : ""}</g>`;
      }).join("");
      const floorName = c.floor ? h.floors?.[c.floor]?.name ?? c.floor : t(h, "fp.title");
      return `<ha-card>
        <div class="head"><span class="title grow">${esc(floorName)}</span><span class="muted">${esc(tn(h, "fp.lit", lit))}</span></div>
        <svg viewBox="${x0 - pad} ${y0 - pad} ${x1 - x0 + 2 * pad} ${y1 - y0 + 2 * pad}" role="group" aria-label="${esc(t(h, "fp.title"))}">${shapes}</svg>
        <div class="chips" style="font-size:12px"><span class="muted">${esc(t(h, "fp.legend"))}</span></div>
      </ha-card>`;
    }
    bind() {
      this.shadowRoot.querySelectorAll(".rm").forEach((g) => {
        let timer = 0, long = false;
        const act = () => {
          const area = g.dataset.area;
          if (this._config.tap === "open") { openRoom(area); return; }
          const light = roomLight(this._hass, area);
          if (light) callService(this._hass, "light", light.state === "on" ? "turn_off" : "turn_on", { entity_id: light.entity_id });
        };
        g.addEventListener("pointerdown", () => { long = false; timer = setTimeout(() => { long = true; openRoom(g.dataset.area); }, 600); });
        const stop = () => clearTimeout(timer);
        g.addEventListener("pointerup", stop); g.addEventListener("pointerleave", stop); g.addEventListener("pointercancel", stop);
        g.addEventListener("click", () => { if (!long) act(); });
        g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); act(); } });
      });
    }
    getGridOptions() { return { columns: 12, min_columns: 6 }; }
  }

  // ---------------------------------------------------------------- 18 log
  class LogCard extends RcCard {
    static get cardType() { return "log"; }
    static defaults() { return { area: "", count: 6 }; }
    static getStubConfig() { return {}; }
    set hass(hass) {
      super.hass = hass;
      if (this._rc && (!this._logAt || Date.now() - this._logAt > 60000)) this._loadLog();
    }
    get hass() { return this._hass; }
    async _loadLog() {
      this._logAt = Date.now();
      const h = this._hass, c = this._config;
      const areas = c.area ? [c.area] : rcRooms(h, this._rc).map((r) => r.area_id);
      const res = await Promise.all(areas.map((a) => fetchShared(h, `${DOMAIN}/get_debug`, 60000, { area_id: a, limit: 40 })
        .then((r) => (r?.entries ?? []).map((e) => ({ ...e, area: a }))).catch(() => [])));
      // Light switching only, newest first, the same step repeated counted once (×n).
      const all = res.flat().filter((e) => e.kind === "on" || e.kind === "off").sort((a, b) => (a.at < b.at ? 1 : -1));
      const out = [];
      for (const e of all) {
        const last = out[out.length - 1];
        if (last && last.area === e.area && last.kind === e.kind && last.reason === e.reason && (last.bundles ?? []).join() === (e.bundles ?? []).join()) last.n++;
        else out.push({ ...e, n: 1 });
      }
      this._log = out;
      this._dirty();
    }
    _reason(r) {
      const k = `r.${String(r).replace(/[^a-z0-9_]+/gi, "_").toLowerCase()}`;
      return T.en[k] ? t(this._hass, k) : String(r ?? "");
    }
    renderHTML() {
      const wait = this.rcState();
      if (wait) return wait;
      const h = this._hass, c = this._config;
      if (!this._log) { if (!this._logAt) this._loadLog(); return `<ha-card><div class="msg">${esc(t(h, "e.loading"))}</div></ha-card>`; }
      const n = Math.max(1, Number(c.count) || 6) + (this._more ?? 0);
      const rows = this._log.slice(0, n);
      return `<ha-card>
        <div class="head"><span class="title grow">${esc(c.area ? `${t(h, "lg.title")} · ${areaName(h, c.area)}` : t(h, "lg.title"))}</span></div>
        ${rows.length ? rows.map((e) => `<div style="display:grid;grid-template-columns:44px 10px minmax(0,1fr);gap:8px;align-items:start;font-size:14px">
          <span class="muted" style="font-size:13px">${esc(hm(h, e.at))}</span>
          <span style="width:8px;height:8px;border-radius:50%;margin-top:6px;background:${e.kind === "on" ? "var(--rc-on)" : "var(--secondary-text-color)"}"></span>
          <div><div>${esc(`${c.area ? "" : `${areaName(h, e.area)} · `}${(e.bundles ?? []).join(", ") || t(h, "lg.lights")} ${t(h, e.kind === "on" ? "on" : "off").toLowerCase()}${e.n > 1 ? ` ×${e.n}` : ""}`)}</div>
          <div class="muted" style="font-size:12px">${esc(this._reason(e.reason))}</div></div></div>`).join("") : `<div class="msg">${esc(t(h, "lg.none"))}</div>`}
        ${this._log.length > n ? `<button class="btn" data-more style="flex:0 0 auto;align-self:flex-start;border:0;background:none;color:var(--primary-color);padding:0">${esc(t(h, "lg.more"))}</button>` : ""}
      </ha-card>`;
    }
    bind() {
      this.shadowRoot.querySelector("[data-more]")?.addEventListener("click", () => { this._more = (this._more ?? 0) + 10; this._dirty(); });
    }
    getCardSize() { return 6; }
    getGridOptions() { return { columns: 6, min_columns: 6 }; }
  }

  // ---------------------------------------------------------------- 19 attention
  const ATT_KINDS = ["smoke", "alarm", "window", "unavailable", "battery", "phase"];
  class AttentionCard extends RcCard {
    static get cardType() { return "attention"; }
    static defaults() { return { kinds: [...ATT_KINDS], hide_empty: true, battery_below: 20, max_items: 5 }; }
    static getStubConfig() { return {}; }
    set hass(hass) {
      super.hass = hass;
      if ((this._config?.kinds ?? ATT_KINDS).includes("phase")) {
        fetchShared(hass, `${DOMAIN}/energy_overview2`, 60000).then((v) => { if (this._o2 !== v) { this._o2 = v; this._dirty(); } }).catch(() => {});
      }
    }
    get hass() { return this._hass; }
    _dismissed() {
      try { return JSON.parse(localStorage.getItem("roomcontrol-cards-dismissed") || "{}"); } catch (e) { return {}; }
    }
    _items() {
      const h = this._hass, c = this._config, kinds = new Set(c.kinds ?? ATT_KINDS), out = [];
      const rooms = rcRooms(h, this._rc);
      const dev = (id) => h.entities?.[id]?.device_id;
      if (kinds.has("smoke")) {
        const sm = roomLights(h).map((s) => s.attributes.smoke).find((x) => x?.active);
        if (sm) out.push({ id: "smoke", sev: "alarm", k: "at.k_alarm", n: t(h, "at.smoke"), d: (sm.areas ?? []).map((a) => areaName(h, a)).join(", "), act: "more", ent: sm.smoke_now?.[0] });
      }
      if (kinds.has("alarm")) {
        const a = this._rc?.settings?.alarm_entity;
        if (a && h.states[a]?.state === "triggered") out.push({ id: "alarm", sev: "alarm", k: "at.k_alarm", n: t(h, "alarm.triggered"), d: "", act: "more", ent: a });
      }
      for (const room of rooms) {
        const name = areaName(h, room.area_id);
        if (kinds.has("window")) {
          const open = (room.door_sensors ?? []).filter((id) => h.states[id]?.state === "on");
          const ac = Object.values(h.states).filter((s) => s.entity_id.startsWith("climate.") && !["off", "unavailable"].includes(s.state)
            && (h.entities?.[s.entity_id]?.area_id || h.devices?.[dev(s.entity_id)]?.area_id) === room.area_id);
          if (open.length && ac.length) out.push({ id: `window:${room.area_id}`, sev: "warn", k: "at.k_warn", n: t(h, "at.window", { room: name }), d: friendly(h, open[0]), act: "ac_off", ent: ac.map((s) => s.entity_id) });
        }
        if (kinds.has("unavailable")) {
          for (const g of room.groups ?? []) {
            const bad = (g.lights ?? []).filter((id) => ["unavailable", "unknown"].includes(h.states[id]?.state));
            if (bad.length) out.push({ id: `unav:${room.area_id}:${g.id}`, sev: "fault", k: "at.k_fault", n: t(h, "at.unavailable", { room: name, bundle: groupName(room, g) }), d: t(h, "at.unav_n", { n: bad.length, total: (g.lights ?? []).length }), act: "room", area: room.area_id });
          }
        }
        if (kinds.has("battery")) {
          const sensors = [...(room.motion_sensors ?? (room.motion_sensor ? [room.motion_sensor] : [])), ...(room.lux_sensors ?? (room.lux_sensor ? [room.lux_sensor] : [])), ...(room.door_sensors ?? [])].filter(Boolean);
          const devs = new Set(sensors.map(dev).filter(Boolean));
          for (const s of Object.values(h.states)) {
            if (s.attributes.device_class !== "battery" || !s.entity_id.startsWith("sensor.") || !devs.has(dev(s.entity_id))) continue;
            const v = Number(s.state);
            if (!isNaN(v) && v < (Number(c.battery_below) || 20)) out.push({ id: `bat:${s.entity_id}`, sev: "warn", k: "at.k_warn", n: t(h, "at.battery", { name: friendly(h, s.entity_id), pct: Math.round(v) }), d: name, act: "more", ent: s.entity_id });
          }
        }
      }
      if (kinds.has("phase") && this._o2?.warning) {
        const w = this._o2.warning;
        out.push({ id: `phase:${w.phase}`, sev: "warn", k: "at.k_warn", n: t(h, "en.fuse_warn", { phase: w.phase, a: w.total_a }), d: "", act: "energy" });
      }
      const dis = this._dismissed(), now = Date.now();
      return out.filter((x) => !(dis[x.id] > now)).slice(0, Math.max(1, Number(c.max_items) || 5));
    }
    renderHTML() {
      const wait = this.rcState();
      if (wait) return wait;
      const h = this._hass, items = this._items();
      this.style.display = !items.length && this._config.hide_empty !== false && !this._preview() ? "none" : "";
      const tone = { alarm: "var(--error-color, #db4437)", fault: "var(--error-color, #db4437)", warn: "var(--warning-color, #ffa600)" };
      const btn = { more: "at.b_show", ac_off: "at.b_ac_off", room: "at.b_open", energy: "at.b_open" };
      return `<ha-card>
        <div class="head"><span class="title grow">${esc(t(h, "at.title"))}</span><span class="muted">${items.length || ""}</span></div>
        ${items.length ? items.map((x, i) => `<div style="display:flex;gap:10px;align-items:flex-start;padding:10px;border-radius:10px;background:color-mix(in srgb, ${tone[x.sev]} 14%, transparent)">
          <span class="chip" style="background:var(--card-background-color,#fff);color:${tone[x.sev]};font-weight:700;font-size:12px">${esc(t(h, x.k))}</span>
          <div class="grow" style="font-size:14px"><div style="font-weight:500">${esc(x.n)}</div>${x.d ? `<div class="muted" style="font-size:12px">${esc(x.d)}</div>` : ""}</div>
          <span style="display:flex;flex-direction:column;gap:4px;flex:0 0 auto">
            <button class="btn" data-i="${i}" style="min-height:36px;flex:0 0 auto;min-width:0;font-size:13px">${esc(t(h, btn[x.act]))}</button>
            ${x.sev !== "alarm" ? `<button class="btn" data-dis="${i}" style="min-height:32px;flex:0 0 auto;min-width:0;font-size:12px;border:0;background:none;color:var(--secondary-text-color)">${esc(t(h, "at.b_dismiss"))}</button>` : ""}
          </span></div>`).join("") : `<div class="msg">${esc(t(h, "at.none"))}</div>`}
      </ha-card>`;
    }
    // In the card picker and while editing, show the card even when empty.
    _preview() { return !!this.closest?.("hui-card-preview") || this.parentElement?.tagName === "HUI-CARD-PREVIEW" || this.preview === true; }
    bind() {
      const items = this._items(), h = this._hass;
      this.shadowRoot.querySelectorAll("[data-i]").forEach((b) => b.addEventListener("click", () => {
        const x = items[Number(b.dataset.i)];
        if (!x) return;
        if (x.act === "more" && x.ent) moreInfo(this, x.ent);
        else if (x.act === "ac_off") callService(h, "climate", "turn_off", { entity_id: x.ent });
        else if (x.act === "room") openRoom(x.area);
        else if (x.act === "energy") navigate(`/${DOMAIN}?view=energy`);
      }));
      this.shadowRoot.querySelectorAll("[data-dis]").forEach((b) => b.addEventListener("click", () => {
        const x = items[Number(b.dataset.dis)];
        if (!x) return;
        // Until tomorrow 06:00.
        const until = new Date(); until.setDate(until.getDate() + (until.getHours() >= 6 ? 1 : 0)); until.setHours(6, 0, 0, 0);
        const dis = this._dismissed();
        for (const [k, v] of Object.entries(dis)) if (v < Date.now()) delete dis[k];
        dis[x.id] = until.getTime();
        try { localStorage.setItem("roomcontrol-cards-dismissed", JSON.stringify(dis)); } catch (e) { /* private mode */ }
        this._html = "";
        this._dirty();
      }));
    }
  }

  // ---------------------------------------------------------------- editor
  // One editor for every card: Home Assistant's own ha-form with selectors.
  class RcEditor extends HTMLElement {
    setConfig(config) { this._config = { ...config }; this._render(); }
    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first) getRc(hass).then((rc) => { this._rc = rc; this._render(); }).catch(() => { this._rc = { rooms: [] }; this._render(); });
      if (this._form) this._form.hass = hass;
    }
    _schema() {
      const h = this._hass, c = this._config, rc = this._rc;
      const rooms = rcRooms(h, rc);
      const roomOpts = (withGroups) => rooms.filter((r) => !withGroups || (r.groups ?? []).length)
        .map((r) => ({ value: r.area_id, label: areaName(h, r.area_id) }));
      const sel = (options, multiple = false) => ({ select: { options, multiple, mode: "dropdown" } });
      switch (this.cardType) {
        case "bundle": {
          const room = findRoom(rc, c.area);
          const groups = (room?.groups ?? []).map((g) => ({ value: g.id, label: groupName(room, g) }));
          return [
            { name: "area", selector: sel(roomOpts(true)) },
            { name: "group", selector: sel(groups) },
            { name: "name", selector: { text: {} } },
            { name: "show_pct", selector: { boolean: {} } },
          ];
        }
        case "room":
          return [
            { name: "area", selector: sel(roomOpts(false)) },
            { name: "show_chips", selector: { boolean: {} } },
            { name: "show_bundles", selector: { boolean: {} } },
            { name: "show_actions", selector: { boolean: {} } },
            { name: "show_energy", selector: { boolean: {} } },
          ];
        case "bundles":
          return [
            { name: "title", selector: { text: {} } },
            { name: "areas", selector: sel(roomOpts(true), true) },
            { name: "only_on", selector: { boolean: {} } },
          ];
        case "actions":
          return [
            { name: "title", selector: { text: {} } },
            { name: "buttons", selector: sel(ACTIONS.map((a) => ({ value: a, label: t(h, `b.${a}`, { name: "…" }).trim() })), true) },
            { name: "entities", selector: { entity: { multiple: true } } },
          ];
        case "energy-flow":
          return [{ name: "show_phases", selector: { boolean: {} } }, { name: "show_chips", selector: { boolean: {} } }];
        case "energy-today":
          return [
            { name: "big", selector: sel([{ value: "cost", label: t(h, "e.big_cost") }, { value: "kwh", label: t(h, "e.big_kwh") }]) },
            { name: "show_chart", selector: { boolean: {} } },
          ];
        case "solar":
          return [
            { name: "peak_kw", selector: { number: { min: 0, max: 100, step: 0.1, mode: "box", unit_of_measurement: "kWp" } } },
            { name: "show_next", selector: { boolean: {} } },
          ];
        case "price":
          return [
            { name: "block_hours", selector: { number: { min: 1, max: 6, step: 1, mode: "slider" } } },
            { name: "blocks", selector: { number: { min: 1, max: 3, step: 1, mode: "slider" } } },
            { name: "show_dear", selector: { boolean: {} } },
            { name: "show_chart", selector: { boolean: {} } },
          ];
        case "ev":
          return [{ name: "show_plan", selector: { boolean: {} } }];
        case "cost":
          return [{ name: "show_termijn", selector: { boolean: {} } }, { name: "show_split", selector: { boolean: {} } }];
        case "usage":
          return [
            { name: "period", selector: sel(["day", "week", "month"].map((p) => ({ value: p, label: t(h, `us.p_${p}`) }))) },
            { name: "max_rooms", selector: { number: { min: 1, max: 20, step: 1, mode: "box" } } },
            { name: "unit", selector: sel([{ value: "kwh", label: "kWh" }, { value: "eur", label: "€" }]) },
            { name: "show_rest", selector: { boolean: {} } },
          ];
        case "heatmap":
          return [{ name: "show_summary", selector: { boolean: {} } }];
        case "rules":
          return [{ name: "only_active", selector: { boolean: {} } }, { name: "max", selector: { number: { min: 1, max: 20, step: 1, mode: "box" } } }];
        case "climate":
          return [
            { name: "areas", selector: sel(roomOpts(false), true) },
            { name: "show_watts", selector: { boolean: {} } },
            { name: "show_outdoor", selector: { boolean: {} } },
          ];
        case "presence":
          return [
            { name: "persons", selector: { entity: { domain: "person", multiple: true } } },
            { name: "show_distance", selector: { boolean: {} } },
            { name: "show_late", selector: { boolean: {} } },
          ];
        case "alarm":
          return [
            { name: "states", selector: sel(Object.keys(ALARM_SVC).map((k) => ({ value: k, label: t(h, `alarm.${k}`) })), true) },
            { name: "tile", selector: { boolean: {} } },
          ];
        case "floorplan":
          return [
            { name: "floor", selector: sel([{ value: "", label: "—" }, ...Object.values(h.floors ?? {}).map((f) => ({ value: f.floor_id, label: f.name }))]) },
            { name: "color", selector: sel([{ value: "light", label: t(h, "on") }, { value: "none", label: t(h, "off") }]) },
            { name: "tap", selector: sel([{ value: "toggle", label: t(h, "e.tap_toggle") }, { value: "open", label: t(h, "e.tap_open") }]) },
          ];
        case "log":
          return [
            { name: "area", selector: sel([{ value: "", label: "—" }, ...roomOpts(false)]) },
            { name: "count", selector: { number: { min: 1, max: 30, mode: "box" } } },
          ];
        case "attention":
          return [
            { name: "kinds", selector: sel(ATT_KINDS.map((k) => ({ value: k, label: t(h, `e.k_${k}`) })), true) },
            { name: "hide_empty", selector: { boolean: {} } },
            { name: "battery_below", selector: { number: { min: 5, max: 50, mode: "box", unit_of_measurement: "%" } } },
            { name: "max_items", selector: { number: { min: 1, max: 20, mode: "box" } } },
          ];
        case "chips":
          return [
            { name: "chips", selector: sel(CHIPS.map((k) => ({ value: k, label: t(h, `c.${k}`) })), true) },
            { name: "wrap", selector: { boolean: {} } },
          ];
        default:
          return [];
      }
    }
    _render() {
      if (!this._hass || !this._config) return;
      if (!this._rc) { this.textContent = t(this._hass, "e.loading"); return; }
      const card = customElements.get(`roomcontrol-${this.cardType}-card`);
      const data = { ...(card ? card.defaults() : {}), ...this._config };
      if (!this._form) {
        this.textContent = "";
        this._form = document.createElement("ha-form");
        this._form.computeLabel = (s) => t(this._hass, `e.${s.name === "area" ? "room" : s.name === "group" ? "bundle" : s.name}`);
        this._form.addEventListener("value-changed", (e) => {
          const value = { ...e.detail.value };
          // Another room: its light bundles differ, so the old one goes.
          if (this.cardType === "bundle" && value.area !== this._config.area) value.group = "";
          for (const k of Object.keys(value)) if (value[k] === "" || value[k] === undefined) delete value[k];
          this._config = { type: this._config.type, ...value };
          this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: this._config }, bubbles: true, composed: true }));
          this._render();
        });
        this.appendChild(this._form);
      }
      this._form.hass = this._hass;
      this._form.schema = this._schema();
      this._form.data = data;
    }
  }

  customElements.define("roomcontrol-card-editor", RcEditor);
  const CARDS = [
    ["bundle", BundleCard],
    ["room", RoomCard],
    ["bundles", BundlesCard],
    ["actions", ActionsCard],
    ["chips", ChipsCard],
    ["energy-flow", EnergyFlowCard],
    ["energy-today", EnergyTodayCard],
    ["solar", SolarCard],
    ["price", PriceCard],
    ["ev", EvCard],
    ["cost", CostCard],
    ["usage", UsageCard],
    ["heatmap", HeatmapCard],
    ["rules", RulesCard],
    ["climate", ClimateCard],
    ["presence", PresenceCard],
    ["alarm", AlarmCard],
    ["floorplan", FloorplanCard],
    ["log", LogCard],
    ["attention", AttentionCard],
  ];
  window.customCards = window.customCards || [];
  const pickLang = { language: navigator.language };
  for (const [key, cls] of CARDS) {
    customElements.define(`roomcontrol-${key}-card`, cls);
    window.customCards.push({
      type: `roomcontrol-${key}-card`,
      name: t(pickLang, `pick.${key}`),
      description: t(pickLang, `pick.${key}_d`),
      preview: true,
      documentationURL: "https://github.com/wizzard722/RoomControl#dashboard-cards",
    });
  }
})();
