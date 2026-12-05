"""Departure check: one message with what is still on or open when the last person leaves."""
import asyncio, sys, tempfile, types
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
import roomcontrol.departure as D

ok = True
def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name)
    ok = ok and bool(cond)

async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); await hass.async_start()
    hass.config.language = "nl"
    S = hass.states.async_set
    S("person.paul", "home", {"friendly_name": "Paul", "user_id": "u1"}); S("person.anne", "not_home", {"friendly_name": "Anne"})
    S("binary_sensor.raam", "on", {"friendly_name": "Raam slaapkamer"})
    S("binary_sensor.voordeur", "off", {"friendly_name": "Voordeur"})
    S("climate.werk", "cool", {"friendly_name": "Airco werkkamer"}); S("climate.slk", "off", {"friendly_name": "Airco slaapkamer"})
    S("switch.koffie", "on", {"friendly_name": "Koffie"}); S("switch.tv", "on", {"friendly_name": "TV"}); S("switch.koelkast", "on")
    S("lock.achter", "unlocked", {"friendly_name": "Achterdeur"}); S("media_player.k", "playing", {"friendly_name": "Keuken speaker"})
    rooms = [
        {"area_id": "slk", "door_sensors": ["binary_sensor.raam"], "heating": {"devices": ["climate.slk"]}},
        {"area_id": "werk", "heating": {"devices": ["climate.werk"]},
         "switches": [{"entity_id": "switch.koffie", "off_on": ["all_off"]}, {"entity_id": "switch.tv"},
                      {"entity_id": "switch.koelkast", "may_off": False}],
         "locks": [{"entity_id": "lock.achter"}], "media_players": ["media_player.k"]},
    ]
    hass.data["roomcontrol"] = {"settings": {"persons": ["person.paul", "person.anne"],
                                             "layout": {"links": [{"a": "slk", "b": "werk", "sensor": "binary_sensor.voordeur"}]},
                                             "departure": {"on": True, "remind_min": 0}}, "rooms": rooms}
    items = D.departure_items(hass)
    kinds = sorted((i["kind"], i["entity_id"]) for i in items)
    print(kinds)
    check("open window listed", ("openings", "binary_sensor.raam") in kinds)
    check("closed door not listed", ("openings", "binary_sensor.voordeur") not in kinds)
    check("cooling AC listed, AC off not", ("climate", "climate.werk") in kinds and ("climate", "climate.slk") not in kinds)
    check("switch without nobody-home moment listed", ("switches", "switch.koffie") in kinds)
    check("switch that goes off itself (default moments) not listed", ("switches", "switch.tv") not in kinds)
    check("may-never-off switch not listed", ("switches", "switch.koelkast") not in kinds)
    check("unlocked lock + playing media listed", ("locks", "lock.achter") in kinds and ("media", "media_player.k") in kinds)
    title, msg = D.build_message(hass, items, {})
    print(title, "|", msg)
    check("Dutch title with count", title.startswith("Je bent weg – 5"))
    check("climate mode in words", "Airco werkkamer koelt" in msg)
    # items switched off in settings
    hass.data["roomcontrol"]["settings"]["departure"]["items"] = {"media": False, "locks": False}
    check("items can be left out", {i["kind"] for i in D.departure_items(hass)} == {"openings", "climate", "switches"})
    del hass.data["roomcontrol"]["settings"]["departure"]["items"]

    sent = []
    async def notify(call): sent.append((call.service, dict(call.data)))
    hass.services.async_register("notify", "mobile_app_paul", notify)
    D.person_notify_service = lambda h, p: "notify.mobile_app_paul" if p == "person.paul" else None
    offs = []
    async def off(call): offs.append((call.domain, call.service, call.data["entity_id"])); S(call.data["entity_id"], "off")
    hass.services.async_register("climate", "turn_off", off); hass.services.async_register("switch", "turn_off", off)
    hass.services.async_register("media_player", "media_stop", off)
    dep = D.Departure(hass); dep.start()
    D.DELAY = 0
    S("person.paul", "not_home", {"friendly_name": "Paul", "user_id": "u1"}); await hass.async_block_till_done()
    await asyncio.sleep(0.05); await hass.async_block_till_done()
    check("message sent to the last person", len(sent) == 1 and sent[0][0] == "mobile_app_paul")
    acts = [a["action"] for a in sent[0][1]["data"]["actions"]] if sent else []
    check("buttons All off + Ignore", acts == [D.ACTION_OFF, D.ACTION_IGNORE])
    hass.bus.async_fire("mobile_app_notification_action", {"action": D.ACTION_OFF}); await hass.async_block_till_done()
    await asyncio.sleep(0.05); await hass.async_block_till_done()
    print(offs)
    check("All off: AC, switch, media", sorted(o[2] for o in offs) == ["climate.werk", "media_player.k", "switch.koffie"])
    # someone else still home: nothing
    sent.clear()
    S("person.paul", "home"); S("person.anne", "home"); await hass.async_block_till_done()
    S("person.paul", "not_home"); await hass.async_block_till_done(); await asyncio.sleep(0.05); await hass.async_block_till_done()
    check("no message while Anne is home", sent == [])
    # off in settings
    hass.data["roomcontrol"]["settings"]["departure"]["on"] = False
    S("person.anne", "not_home"); await hass.async_block_till_done(); await asyncio.sleep(0.05); await hass.async_block_till_done()
    check("switched off: no message", sent == [])
    dep.stop()
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
    sys.exit(0 if ok else 1)

asyncio.run(main())
