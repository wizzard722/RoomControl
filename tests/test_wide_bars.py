"""Full-width pages: bars and banners that sit straight in the page grid
(EV battery bar + legend, alarm timer) must span all columns, or on a wide
screen they get one column (a quarter of the width) while the card above
them is full width. Checks the shared vrWide sheet in the panel bundle."""
import os, re

ok = True
def check(label, got, want):
    global ok; ok &= got == want
    print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components",
                        "roomcontrol", "frontend", "roomcontrol-panel.js"), encoding="utf-8").read()
sheet = src[src.index("vrWide=o`"):]
sheet = sheet[:sheet.index("`;")]
m = re.search(r"([^{}]*)\{\s*grid-column:\s*1\s*/\s*-1;", sheet)
spans = {s.strip() for s in (m.group(1) if m else "").split(",")}
for sel in (".al-hero", ".ev-bar", ".ev-bar-legend", ".al-timer", ".al-tiles"):
    check(f"{sel} spans all columns", sel in spans, True)
# The fill is a percentage of the track (99% = almost full), not of a fixed width.
check("EV bar fill is a % of the track", "<div class=\"ev-bar\" role=\"progressbar\"" in src
      and "<span style=\"width:${Math.max(0,Math.min(100,n.soc))}%\">" in src, True)
print("ALL PASS" if ok else "SOME FAILED")
