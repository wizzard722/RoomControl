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
      "e.areas": "Rooms (empty: all)",
      "e.only_on": "Only light bundles that are on",
      "e.title": "Title (optional)",
      "e.buttons": "Buttons",
      "e.entities": "Own buttons (switch, script, scene …)",
      "e.chips": "Chips",
      "e.wrap": "Wrap onto more rows (off: one row you swipe)",
      "e.loading": "Loading RoomControl…",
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
      "e.areas": "Ruimten (leeg: alle)",
      "e.only_on": "Alleen lichtbundels die aan zijn",
      "e.title": "Titel (optioneel)",
      "e.buttons": "Knoppen",
      "e.entities": "Eigen knoppen (schakelaar, script, scène …)",
      "e.chips": "Chips",
      "e.wrap": "Doorlopen op meer regels (uit: één regel om te vegen)",
      "e.loading": "RoomControl laden…",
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
    states(hass).filter((s) => s.entity_id.startsWith("button.") && s.attributes.icon === "mdi:lock-check" && hass.entities?.[s.entity_id]?.platform === DOMAIN);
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
    static defaults() { return { area: "", show_chips: true, show_bundles: true, show_actions: true }; }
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
      const light = roomLight(h, room.area_id);
      const a = light?.attributes ?? {};
      const groups = room.groups ?? [];
      const nOn = groups.filter((g) => bundleLevel(h, g).on).length;
      const lightOn = light?.state === "on" || nOn > 0;
      const motion = motionSensor(h, room.area_id);
      let status = "";
      if (motion?.state === "on") status = t(h, "motion");
      else if (motion?.attributes.last_motion) status = t(h, "motion_ago", { ago: ago(h, motion.attributes.last_motion) });
      else if (motion) status = t(h, "no_motion");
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
          <button class="head-btn" data-open aria-label="${esc(areaName(h, room.area_id))}">
            <span class="ico ${lightOn ? "on" : ""}"><ha-icon icon="${esc(h.areas?.[room.area_id]?.icon || "mdi:home-outline")}"></ha-icon></span>
            <span class="grow"><span class="title" style="display:block">${esc(areaName(h, room.area_id))}</span><span class="sub" style="${motion?.state === "on" ? "color:var(--info-color, #039be5);font-weight:500" : ""}">${esc(status)}</span></span>
          </button>
          ${groups.length ? `<span class="chip ${nOn ? "on" : ""}">${esc(nOn ? t(h, "n_on", { n: nOn }) : t(h, "off"))}</span>` : ""}
        </div>
        ${chips.length ? `<div class="chips">${chips.join("")}</div>` : ""}
        ${c.show_bundles && groups.length ? `<div class="grid2">${groups.map((g) => tileHTML(h, room, g, { small: true })).join("")}</div>` : ""}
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
  };
  const nf = (hass, v, d = 1) => Number(v ?? 0).toLocaleString(lang(hass), { minimumFractionDigits: d, maximumFractionDigits: d });
  const watts = (hass, w) => w == null ? "—" : Math.abs(w) >= 1000 ? `${nf(hass, w / 1000, 1)} kW` : `${Math.round(w)} W`;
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
