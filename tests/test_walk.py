"""Walk-ahead light: learn routes between rooms (with direction) and light the next room early."""
import asyncio, sys, tempfile, types
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
import roomcontrol.walk as W

ok = True
def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name)
    ok = ok and bool(cond)

# pure model: at night slk → overloop → badkamer, badkamer → overloop → slk
m = W.WalkModel()
t = 0.0
for _ in range(8):
    m.motion_start("slk", t, "night"); m.motion_start("overloop", t + 5, "night"); m.motion_start("badkamer", t + 12, "night")
    t += 600
    m.motion_start("badkamer", t, "night"); m.motion_start("overloop", t + 5, "night"); m.motion_start("slk", t + 12, "night")
    t += 3600
c_bad = m.chance("overloop", "badkamer", "night", prev="slk")
c_slk = m.chance("overloop", "slk", "night", prev="badkamer")
c_any = m.chance("overloop", "badkamer", "night")
print("from slk:", c_bad, "from badkamer:", c_slk, "no direction:", c_any)
check("direction: from bedroom → bathroom ~100%", c_bad and c_bad[0] > 0.9 and c_bad[2])
check("direction: from bathroom → bedroom ~100%", c_slk and c_slk[0] > 0.9 and c_slk[2])
check("without direction: 50%", c_any and abs(c_any[0] - 0.5) < 0.01 and not c_any[2])
check("re-trigger within the visit is no entry", m.motion_start("slk", t + 30, "night") == (None, True) and m.motion_start("slk", t + 60, "night")[1] is False)
check("too few entries: no chance", W.WalkModel().chance("x", "y", "night") is None)
r = m.routes("overloop")
check("routes for the panel", r["entries"] > 0 and {d["to"] for d in r["dirs"]} == {"badkamer", "slk"})
# neighbours filter: kitchen is not a neighbour of the landing
m2 = W.WalkModel()
m2.motion_start("keuken", 0, "day", []); m2.motion_start("overloop", 10, "day", ["slk"])
check("non-neighbour walk not counted", m2.trans == {})
m.forget("badkamer")
check("forget a room", "badkamer" not in m.n and all("badkamer" not in c for b in m.trans.values() for c in b.values()))

class FakeLight:
    def __init__(self): self.calls = []; self.hits = 0
    def walk_ahead(self, src, pct, why, prev=None): self.calls.append((src, pct, why, prev)); return True
    def walk_motion(self): self.hits += 1

async def main():
    hass = HomeAssistant(tempfile.mkdtemp()); await hass.async_start()
    S = hass.states.async_set
    for s in ("binary_sensor.m_slk", "binary_sensor.m_ov", "binary_sensor.m_bad", "binary_sensor.deur"):
        S(s, "off")
    rooms = [{"area_id": "slk", "motion_sensors": ["binary_sensor.m_slk"]},
             {"area_id": "overloop", "motion_sensors": ["binary_sensor.m_ov"]},
             {"area_id": "badkamer", "motion_sensors": ["binary_sensor.m_bad"], "walk_ahead": {"on": True, "min": 60}}]
    lights = {"badkamer": FakeLight(), "slk": FakeLight(), "overloop": FakeLight()}
    hass.data["roomcontrol"] = {"rooms": rooms, "entities": lights,
                                "settings": {"layout": {"links": [{"a": "slk", "b": "badkamer", "sensor": "binary_sensor.deur"}]}}}
    w = W.Walk(hass); w._store.async_delay_save = lambda *a, **k: None
    w.model = m2 = W.WalkModel()
    for i in range(8):
        m2.motion_start("slk", i * 1000, "night"); m2.motion_start("overloop", i * 1000 + 5, "night"); m2.motion_start("badkamer", i * 1000 + 10, "night")
    w.start()
    W.band_of = lambda local: "night"
    S("binary_sensor.m_slk", "on"); await hass.async_block_till_done()
    S("binary_sensor.m_ov", "on"); await hass.async_block_till_done()
    print(lights["badkamer"].calls)
    check("landing entry from bedroom lights the bathroom ahead", lights["badkamer"].calls and lights["badkamer"].calls[0][0] == "overloop" and lights["badkamer"].calls[0][2] == "direction")
    check("bedroom (walk ahead off) not lit", lights["slk"].calls == [])
    S("binary_sensor.m_bad", "on"); await hass.async_block_till_done()
    check("motion in the bathroom tells the light (hit)", lights["badkamer"].hits == 1)
    # door between bedroom and bathroom opens right after motion in the bedroom
    lights["badkamer"].calls.clear()
    w._last_motion = {}
    S("binary_sensor.m_slk", "off"); await hass.async_block_till_done()
    w._last_motion["slk"] = __import__("time").time()
    S("binary_sensor.deur", "on"); await hass.async_block_till_done()
    check("door opened: other side lit", lights["badkamer"].calls and lights["badkamer"].calls[-1][2] == "door")
    w.result("badkamer", True); w.result("badkamer", False)
    check("hit/miss stats", w.model.stats["badkamer"] == {"n": 2, "hit": 1})
    w.stop()
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
    sys.exit(0 if ok else 1)

asyncio.run(main())
