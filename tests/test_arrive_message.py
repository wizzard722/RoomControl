"""Everyone who comes home gets a message of their own (alarm_auto._arrived)."""
import asyncio, os, sys, tempfile, types
from datetime import datetime
from unittest.mock import patch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er, device_registry as dr
from homeassistant.util import dt as dt_util
from roomcontrol.const import DOMAIN
import roomcontrol.alarm_auto as A
ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))
P = "alarm_control_panel.alarmo"
NAMES = ("Paul", "Sarah", "Tim")
NIGHT = [{"name": "Nacht", "days": list(range(7)), "start": {"type": "time", "time": "22:00"}, "end": {"type": "time", "time": "06:30"}, "state": "armed_home"}]
async def run(hour, dark, start="armed_away", first="not_home", cfg=None, panel=P):
    """The three come home one after another; the messages left in Home Assistant."""
    hass = HomeAssistant(tempfile.mkdtemp()); await ar.async_load(hass); await dr.async_load(hass); await er.async_load(hass); await hass.async_start()
    for state, service in A.SERVICE_FOR.items():
        async def h(c, st=state): hass.states.async_set(P, st)
        hass.services.async_register("alarm_control_panel", service, h)
    hass.states.async_set("sun.sun", "below_horizon" if dark else "above_horizon", {"elevation": -10 if dark else 20})
    for n in NAMES: hass.states.async_set("person." + n.lower(), first, {"friendly_name": n})
    hass.data[DOMAIN] = {"rooms": [], "entities": {}, "settings": {"alarm_entity": panel, "alarm": {"slots": NIGHT, **(cfg or {})}}}
    now = datetime(2026, 12, 21, hour, 0, tzinfo=dt_util.get_default_time_zone()); box = {}
    def create(_h, message, title=None, notification_id=None): box[notification_id] = message
    with patch.object(A.dt_util, "now", side_effect=lambda: now), patch.object(A, "async_call_later", lambda *a: (lambda: None)), \
            patch.object(A.persistent_notification, "async_create", create):
        hass.states.async_set(P, start)
        al = A.AlarmAutomation(hass); al.start(); await hass.async_block_till_done()
        hass.states.async_set(P, start); await hass.async_block_till_done(); box.clear()
        for n in NAMES:
            hass.states.async_set("person." + n.lower(), "home", {"friendly_name": n}); await hass.async_block_till_done()
        al.stop()
    await hass.async_stop()
    return [m.split(" komt")[0] for m in box.values() if " komt" in m]
async def main():
    everyone = list(NAMES)
    check("day: the first one disarms, the others too get a message", await run(14, False), everyone)
    check("dark, no slot: all three stay visible", await run(19, True), everyone)
    check("night slot: all three stay visible", await run(23, True), everyone)
    check("alarm already off", await run(14, False, start="disarmed"), everyone)
    check("restart (unavailable to home), alarm off: no message", await run(14, False, start="disarmed", first="unavailable"), [])
    check("restart (unknown to home), alarm off: no message", await run(14, False, start="disarmed", first="unknown"), [])
    check("option off: no message", await run(14, False, cfg={"home_on": False}), [])
    check("no alarm panel: no message", await run(14, False, panel=None), [])
    print("ALL PASS" if ok else "SOME FAILED")
asyncio.run(main())
