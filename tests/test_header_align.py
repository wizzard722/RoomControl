"""Home header: the three groups (Later thuis, Huis, Pages) must line up.
HA's ha-icon-button can be 48 px, so the Pages buttons are pinned to 36 px
and every caption has a fixed height (checked on the panel's CSS)."""
import os, re

ok = True
def check(label, got, want):
    global ok; ok &= got == want
    print(("PASS " if got == want else "FAIL ") + f"{label}: {got}" + ("" if got == want else f" (want {want})"))

src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "custom_components",
                        "roomcontrol", "frontend", "roomcontrol-panel.js"), encoding="utf-8").read()
m = re.search(r"\.hgrp \.settings-btn \{([^}]*)\}", src)
body = m.group(1) if m else ""
for decl in ("width: 36px", "height: 36px", "--ha-icon-button-size: 36px", "--mdc-icon-button-size: 36px"):
    check(f"page button has {decl}", decl in body, True)
check("caption has a fixed height", bool(re.search(r"\.hgrp-cap \{ height: 16px;", src)), True)
check("row is at least 36 px", ".hgrp-row { min-height: 36px; }" in src, True)
print("ALL PASS" if ok else "SOME FAILED")
