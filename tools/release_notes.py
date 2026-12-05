"""Collect the release note fragments in changes/ into RELEASE_NOTES.md.

    python tools/release_notes.py                       # show the unreleased notes
    python tools/release_notes.py 4.0.9 "Short name"    # write them as version 4.0.9

The version section is: what is still under "## Unreleased" in
RELEASE_NOTES.md (older way of working), then every changes/*.md fragment
(except README.md) in file-name order. Writing removes "## Unreleased" and
the fragments, and puts "## <version> – <name>" on top.
"""
from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
NOTES = ROOT / "RELEASE_NOTES.md"
CHANGES = ROOT / "changes"
UNRELEASED = re.compile(r"^## Unreleased[ \t]*\n(.*?)(?=^## |\Z)", re.S | re.M)


def fragments() -> list[Path]:
    return sorted(p for p in CHANGES.glob("*.md") if p.name.lower() != "readme.md")


def unreleased(text: str) -> tuple[str, list[Path]]:
    """Return (body of the unreleased notes, fragment files used)."""
    parts = []
    m = UNRELEASED.search(text)
    if m and m.group(1).strip():
        parts.append(m.group(1).strip())
    files = fragments()
    for f in files:
        body = f.read_text(encoding="utf-8").strip()
        if not body.startswith("### "):
            sys.exit(f"{f.relative_to(ROOT)}: a fragment starts with a '### ' heading")
        parts.append(body)
    return "\n\n".join(parts), files


def main(args: list[str]) -> int:
    text = NOTES.read_text(encoding="utf-8")
    body, files = unreleased(text)
    if not args:
        print(body or "(nothing unreleased)")
        return 0
    if len(args) != 2:
        print(__doc__)
        return 2
    version, name = args[0].lstrip("v"), args[1]
    if not body:
        sys.exit("Nothing to release: no Unreleased section and no fragments.")
    if re.search(rf"^## {re.escape(version)}\b", text, re.M):
        sys.exit(f"RELEASE_NOTES.md already has a section for {version}.")
    text = UNRELEASED.sub("", text, count=1)
    head, sep, rest = text.partition("\n## ")
    section = f"## {version} – {name}\n\n{body}\n\n"
    text = head.rstrip("\n") + "\n\n" + section + (("## " + rest) if sep else "")
    NOTES.write_text(text.rstrip("\n") + "\n", encoding="utf-8")
    for f in files:
        f.unlink()
    print(f"RELEASE_NOTES.md: added {version} – {name} ({len(files)} fragment(s) removed)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
