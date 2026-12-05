"""Dashboard cards (frontend/roomcontrol-cards.js): the file is there, every
card is defined and listed for the card picker, every text exists in English
and Dutch, and the integration loads the file (add_extra_js_url) with a
version hash so a new file gets a new URL."""
import asyncio, os, re, sys, tempfile, types
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components"))
sys.modules["homeassistant.components.panel_custom"] = types.ModuleType("homeassistant.components.panel_custom")
import roomcontrol
from roomcontrol import _bundle_version, FRONTEND_DIR

ok = True
def check(label, got, want):
    global ok; ok &= got == want
    print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

src = open(os.path.join(FRONTEND_DIR, "roomcontrol-cards.js"), encoding="utf-8").read()
cards = re.findall(r'\["([a-z-]+)", [A-Za-z]+Card\]', src)
check("cards defined", cards, ["bundle", "room", "bundles", "actions", "chips", "energy-flow", "energy-today", "solar", "price", "ev", "cost", "usage", "heatmap", "rules", "climate", "presence", "alarm", "floorplan", "log", "attention"])
check("card picker list", "window.customCards.push" in src, True)

def keys(lang):
    block = re.search(lang + r': \{\n(.*?)\n    \},', src, re.S).group(1)
    return set(re.findall(r'^\s+"([a-z0-9_.-]+)":', block, re.M))
en, nl = keys("en"), keys("nl")
check("texts only in English", sorted(en - nl), [])
check("texts only in Dutch", sorted(nl - en), [])
for key in cards:
    check(f"picker texts {key}", {f"pick.{key}", f"pick.{key}_d"} <= en, True)

check("version hash of the cards file", len(_bundle_version("roomcontrol-cards.js")), 10)
check("cards hash differs from panel hash", _bundle_version("roomcontrol-cards.js") != _bundle_version(), True)

init = open(roomcontrol.__file__, encoding="utf-8").read()
check("integration loads the cards", 'add_extra_js_url(hass, f"/{DOMAIN}/frontend/roomcontrol-cards.js?v={cards}")' in init, True)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
