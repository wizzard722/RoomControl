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
