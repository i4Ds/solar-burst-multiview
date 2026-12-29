#!/usr/bin/env python3
"""Refuse to publish a gallery whose observation pages lost their deep-dive links, or that
show per-test detail lists as page text.

Every observation page named in deepdive_site.DIVES must link each of its deep dives
(dd/<slug>.html). Run by the gallery's pre-push hook (29 Dec 2026, after the day-page
rebuild a40621c dropped them all); exit 1 lists what is missing.

No page may show the per-channel test details ("Poor because: I01 ... (expected ... (fail
outside ...))") as text. General rule, André 29 Dec 2026: "get rid of all this junk, dont put
this on the page". The values stay in data/qs/<obsid>/qa/ and as hover text of the test table.

    python scripts/gallery_check.py ~/Projects/mwa-quiet-sun
    python scripts/gallery_check.py --install-hook ~/Projects/mwa-quiet-sun
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import ast  # noqa: E402

# DIVES read from deepdive_site.py without importing it (plain python3, no mistune needed)
_src = ast.parse((Path(__file__).resolve().parent / "deepdive_site.py").read_text())
DIVES = next(ast.literal_eval(n.value) for n in _src.body
             if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "DIVES" for t in n.targets))

HOOK = """#!/bin/sh
# installed by solar-burst-multiview scripts/gallery_check.py --install-hook
exec python3 "{script}" "$(git rev-parse --show-toplevel)"
"""


def missing(gallery: Path) -> list[str]:
    out = []
    for slug, _doc, _title, obsids, _f in DIVES:
        if not (gallery / "dd" / f"{slug}.html").is_file():
            out.append(f"dd/{slug}.html missing")
        for o in obsids:
            p = gallery / "o" / f"{o}.html"
            if p.is_file() and f"dd/{slug}.html" not in p.read_text(errors="ignore"):
                out.append(f"o/{o}.html has no link to dd/{slug}.html")
    return out


_TAG = re.compile(r"<[^>]*>")  # hover text lives inside tags (title="..."); that is allowed
_JUNK = re.compile(r"Poor because|\(expected [^)]*\(fail (outside|above|below)")


def junk(gallery: Path) -> list[str]:
    out = []
    for p in sorted(gallery.rglob("*.html")):
        if ".git" in p.parts:
            continue
        m = _JUNK.search(_TAG.sub(" ", p.read_text(errors="ignore")))
        if m:
            out.append(f"{p.relative_to(gallery)} shows test details as text: ...{m.group(0)}...")
    return out


def main(argv: list[str]) -> int:
    if argv and argv[0] == "--install-hook":
        g = Path(argv[1]).expanduser()
        h = g / ".git" / "hooks" / "pre-push"
        h.write_text(HOOK.format(script=Path(__file__).resolve()))
        h.chmod(0o755)
        print("installed", h)
        return 0
    g = Path(argv[0]).expanduser()
    bad = missing(g)
    if bad:
        print("gallery_check: deep-dive links missing; run scripts/deepdive_site.py on the gallery first:")
        print("\n".join("  " + b for b in bad))
        return 1
    bad = junk(g)
    if bad:
        print("gallery_check: per-test detail lists on the page (keep them in qa/ and hover text only):")
        print("\n".join("  " + b for b in bad))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
