"""Comfort profiles: learned brightness per person, and who counts in a room. Plus the light's walk-ahead."""
import asyncio, sys, tempfile, types
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant, Context
from roomcontrol.learn import LearnStore, BRIGHT_MIN_SAMPLES
import roomcontrol.profile as P
from roomcontrol.light import RoomControlLight
import roomcontrol.walk as W

ok = True
def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name)
    ok = ok and bool(cond)

async def main():
    from homeassistant.helpers import area_registry as ar, floor_registry as fr
    hass = HomeAssistant(tempfile.mkdtemp())
    await fr.async_load(hass); await ar.async_load(hass); await hass.async_start()
    S = hass.states.async_set
    S("person.paul", "home", {"user_id": "u1", "friendly_name": "Paul"}); S("person.anne", "home", {"user_id": "u2", "friendly_name": "Anne"})
    S("sensor.paul_area", "unknown")
    rooms = [{"area_id": "werk", "persons": ["person.paul"]}, {"area_id": "woon"}]
    settings = {"persons": ["person.paul", "person.anne"], "profiles": {"on": True}}
    hass.data["roomcontrol"] = {"rooms": rooms, "settings": settings}
    check("own room: Paul's study with Paul home", P.who_in_room(hass, "werk") == ("person.paul", "own_room"))
    check("shared room, both home: nobody in particular", P.who_in_room(hass, "woon") == (None, None))
    S("person.anne", "not_home", {"user_id": "u2"})
    check("alone home", P.who_in_room(hass, "woon") == ("person.paul", "alone"))
    S("person.anne", "home", {"user_id": "u2"})
    P.note_operator(hass, "woon", Context(user_id="u2"))
    check("operated through Home Assistant", P.who_in_room(hass, "woon") == ("person.anne", "operated"))
    P.note_operator(hass, "werk", Context(user_id="u2"))
    check("operator beats own room", P.who_in_room(hass, "werk")[0] == "person.anne")
    ar.async_get(hass).async_create("Woonkamer")
    area_id = ar.async_get(hass).async_get_area_by_name("Woonkamer").id
    settings["profiles"]["room_sensors"] = {"person.paul": "sensor.paul_area"}
    S("sensor.paul_area", "Woonkamer")
    check("room sensor (area name) wins", P.who_in_room(hass, area_id) == ("person.paul", "sensor"))
    settings["profiles"]["on"] = False
    check("profiles off: nobody", P.who_in_room(hass, "werk") == (None, None))
    settings["profiles"]["on"] = True

    learn = LearnStore(hass); learn._save = lambda: None
    for _ in range(BRIGHT_MIN_SAMPLES):
        learn.record_brightness("woon", "light.a", 20, 30, "person.anne")
        learn.record_brightness("woon", "light.a", 20, 90, "person.paul")
    check("Anne's level", learn.learned_pct("woon", "light.a", 20, "person.anne") == 30)
    check("Paul's level", learn.learned_pct("woon", "light.a", 20, "person.paul") == 90)
    check("household: in between", 30 < learn.learned_pct("woon", "light.a", 20) < 90)
    check("unknown person: household's", learn.learned_pct("woon", "light.a", 20, "person.x") == learn.learned_pct("woon", "light.a", 20))
    check("counts per person", learn.person_counts("woon")["person.anne"]["ready"] == 1)
    learn.forget_person("woon", "person.anne")
    check("forget a person", "person.anne" not in learn.person_counts("woon"))

    # light: walk ahead
    e = RoomControlLight.__new__(RoomControlLight); e.hass = hass; e._area_id = "badkamer"
    e._walk = None; e._walk_timer = None; e._on_by_motion = False
    logs, calls = [], []
    e._dbg = lambda kind, reason, lamps=None, **d: logs.append((kind, reason, d))
    async def call(svc, lamps=None, **k): calls.append((svc, lamps))
    e._async_call = call
    S("light.b", "off")
    e._motion_block_reason = lambda: None
    e._motion_lamps = lambda: ["light.b"]; e._motion_ok = lambda x: True; e._alarm_blocked = lambda: set()
    e._any_motion = lambda: False; e._idle_lamps = lambda: ["light.b"]
    res = []
    class FakeWalk:
        def result(self, area, hit): res.append(hit)
    hass.data["roomcontrol"]["walk"] = FakeWalk()
    W.HOLD = 0.05
    def auto_off(reason, lamps=None): calls.append(("off:" + reason, lamps))
    e._auto_off = auto_off
    check("walk ahead switches the motion lamps on", e.walk_ahead("overloop", 80, "route") is True)
    await hass.async_block_till_done(); await asyncio.sleep(0.1); await hass.async_block_till_done()
    print(calls, res)
    check("on, then off again without motion (miss)", calls[0] == ("turn_on", ["light.b"]) and calls[-1][0] == "off:walk_ahead_miss" and res == [False])
    calls.clear(); res.clear()
    e.walk_ahead("overloop", 80, "route"); e.walk_motion()
    await asyncio.sleep(0.1); await hass.async_block_till_done()
    check("motion in time: hit, stays on", res == [True] and not any(c[0].startswith("off") for c in calls))
    e._motion_block_reason = lambda: "too_bright"
    check("too bright: nothing", e.walk_ahead("overloop", 80, "route") is False and logs[-1][1] == "walk_ahead")
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
    sys.exit(0 if ok else 1)

asyncio.run(main())
