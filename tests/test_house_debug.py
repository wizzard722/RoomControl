"""House debug log: entries per option, the watcher (persons, switches),
the alarm log routed in, and the Debug tab's data per page."""
import asyncio, sys, tempfile, types
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant, Context
from homeassistant.helpers import entity_registry as er
from roomcontrol.const import DOMAIN
from roomcontrol.house_debug import HouseWatch, hlog, house_debug, house_log, sent

ok = True
def check(label, got, want):
    global ok; ok &= got == want
    print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); await er.async_load(hass); await hass.async_start()
    hass.data[DOMAIN] = {"rooms": [], "settings": {"persons": ["person.a", "person.b"]}}
    await house_log(hass).async_load(hass)
    reg = er.async_get(hass)
    vac = reg.async_get_or_create("switch", DOMAIN, f"{DOMAIN}_vacation", suggested_object_id="rc_vakantie").entity_id
    hass.states.async_set("person.a", "home", {"friendly_name": "Anna"}); hass.states.async_set("person.b", "not_home")
    hass.states.async_set(vac, "off", {"friendly_name": "Vakantie"})
    w = HouseWatch(hass); w.start()
    hass.states.async_set("person.a", "not_home", {"friendly_name": "Anna"}); await hass.async_block_till_done()
    hass.states.async_set(vac, "on", {"friendly_name": "Vakantie"}, context=Context(user_id="u1")); await hass.async_block_till_done()
    hlog(hass, "alarm", "on", "alarm_set", state="armed_away", why="alarm_away")
    sent(hass, "doorbell", "Er wordt aangebeld", ["ha"])
    reasons = [(e["items"][0], e["reason"]) for e in house_log(hass).entries]
    check("person away logged", ("opt:presence", "person_away") in reasons, True)
    check("nobody home logged", ("opt:presence", "nobody_home_now") in reasons, True)
    check("vacation on by a user", next(e for e in house_log(hass).entries if e["reason"] == "vacation_on").get("by"), "user")
    check("notify logged", ("opt:notify", "sent_doorbell") in reasons, True)
    r = house_debug(hass, "alarm", 0, None)
    check("alarm page: only alarm", {e["items"][0] for e in r["entries"]}, {"opt:alarm"})
    check("alarm page items", [i["key"] for i in r["items"]], ["opt:alarm"])
    r = house_debug(hass, "settings", 0, None)
    check("settings page: no alarm entries", "opt:alarm" in {e["items"][0] for e in r["entries"]}, False)
    check("settings counts today", r["counts"][0], len(r["entries"]))
    r = house_debug(hass, "settings", 0, "opt:presence")
    check("one option", {e["reason"] for e in r["entries"]}, {"person_away", "nobody_home_now"})
    check("now: presence chip", [c["k"] for c in r["now"]["chips"]], ["hdbg.n_nobody"])
    r = house_debug(hass, "settings", 0, "opt:vacation")
    check("now: vacation on", [c["k"] for c in r["now"]["chips"]], ["hdbg.n_vacation_on"])
    hlog(hass, "ev", "on", "ev_charging", kw=3.6)
    hlog(hass, "plan", "on", "plan_cheap")
    r = house_debug(hass, "ev", 0, None)
    check("ev page: only charging", {e["items"][0] for e in r["entries"]}, {"opt:ev"})
    check("ev page items", [i["key"] for i in r["items"]], ["opt:ev"])
    check("energy page still has ev", "opt:ev" in [i["key"] for i in house_debug(hass, "energy", 0, None)["items"]], True)
    w.stop(); await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
