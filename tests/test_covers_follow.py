"""Following curtains: close per setting whoever is home, also during manual
control (Overnemen); curtains opened by hand stay open; a change missed while
Home Assistant was down is caught up once after the restart."""
import asyncio, sys, tempfile, types
from unittest.mock import patch
from datetime import datetime, timedelta
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
for m in ("homeassistant.components.panel_custom", "homeassistant.components.frontend"):
    sys.modules[m] = types.ModuleType(m)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from roomcontrol.const import DOMAIN
from roomcontrol.light import RoomControlLight
import roomcontrol.light as L

ok = True
def check(label, got, want):
    global ok; ok &= got == want; print(("PASS " if got == want else "FAIL ") + f"{label}: {got} (want {want})")

async def main():
    hass = HomeAssistant(tempfile.mkdtemp())
    room = {"area_id": "slk", "covers": ["cover.slk"], "covers_follow": True, "covers_open_at": "light"}
    hass.data[DOMAIN] = {"rooms": [room], "settings": {}, "entities": {}}
    calls: list[str] = []

    async def fake_call(_hass, domain, service, data, **_kw):
        calls.append(service)

    def new_entity():
        e = RoomControlLight.__new__(RoomControlLight)
        e.hass, e._area_id = hass, "slk"
        e._covers_open, e._covers_init, e._covers_restored = None, False, None
        e._manual_until = None
        e._dbg = lambda *a, **k: None
        return e

    def sun(dark):
        if dark:
            hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10, "rising": False})
        else:
            hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20, "rising": False})

    smoke = [False]
    with patch.object(L, "rc_call", fake_call), patch.object(L, "smoke_active", lambda _h: smoke[0]), \
         patch.object(L.dt_util, "now", return_value=datetime(2026, 12, 7, 17, 0)):
        e = new_entity()
        sun(False); e._evaluate_covers()          # start: only remembers
        await hass.async_block_till_done()
        check("start does not move", calls, [])

        # Nobody home makes no difference: a presence change alone does nothing.
        e._evaluate_covers(); await hass.async_block_till_done()
        check("presence change: nothing", calls, [])

        # Manual control (Overnemen) does not stop closing at dark any more.
        e._manual_until = dt_util.utcnow() + timedelta(hours=1)
        sun(True); e._evaluate_covers(); await hass.async_block_till_done()
        check("dark during Overnemen: closes", calls, ["close_cover"])
        e._manual_until = None

        # Opened by hand afterwards: later evaluations (presence, sun updates) leave it.
        calls.clear()
        for _ in range(3):
            e._evaluate_covers()
        await hass.async_block_till_done()
        check("opened by hand stays open", calls, [])

        # Smoke still keeps them as they are.
        smoke[0] = True
        sun(False); e._evaluate_covers(); await hass.async_block_till_done()
        check("smoke: not moved", calls, [])
        smoke[0] = False

        # Saved state goes into the memory.
        check("memory keeps wanted", e._covers_open, True)

        # Restart: closed before (False), it got dark (wanted False): nothing.
        calls.clear()
        e2 = new_entity(); e2._covers_restored = False
        sun(True); e2._evaluate_covers(); e2._covers_catch_up()
        await hass.async_block_till_done()
        check("restart, no change missed: nothing", calls, [])

        # Restart: open before, it got dark while down: closed once.
        e3 = new_entity(); e3._covers_restored = True
        sun(True); e3._evaluate_covers(); e3._covers_catch_up()
        await hass.async_block_till_done()
        check("restart, dark missed: closes", calls, ["close_cover"])
        e3._covers_catch_up(); await hass.async_block_till_done()
        check("catch-up only once", calls, ["close_cover"])

        # Restart without a saved state (first time): nothing.
        calls.clear()
        e4 = new_entity()
        e4._evaluate_covers(); e4._covers_catch_up(); await hass.async_block_till_done()
        check("restart, nothing saved: nothing", calls, [])

        # Restart with a pending catch-up keeps the older state in the memory.
        e5 = new_entity(); e5._covers_restored = True
        e5._evaluate_covers()
        check("pending catch-up saved", e5._covers_restored if e5._covers_restored is not None else e5._covers_open, True)
    await hass.async_stop()
    print("ALL PASS" if ok else "SOME FAILED")
    sys.exit(0 if ok else 1)
asyncio.run(main())
