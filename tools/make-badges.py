#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site/badges"
SIZE = 64
VIEW = "-10 -10 532 532"

BADGES = {
    "oncord-dev-7": "#4a4fc4",
    "oncord-contributor-7": "#1f9e74",
}


def plug(face):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="{VIEW}" width="{SIZE}" height="{SIZE}">
<g>
  <rect x="190" y="96" width="34" height="96" rx="17" fill="#fff"/>
  <rect x="288" y="96" width="34" height="96" rx="17" fill="#fff"/>
  <path fill="#fff" d="M168 172 H344 A48 48 0 0 1 392 220 V300 A116 116 0 0 1 276 416 H236 A116 116 0 0 1 120 300 V220 A48 48 0 0 1 168 172 Z"/>
  <ellipse cx="208" cy="280" rx="30" ry="36" fill="{face}"/>
  <ellipse cx="304" cy="280" rx="30" ry="36" fill="{face}"/>
  <path d="M222 342 Q256 370 290 342" fill="none" stroke="{face}" stroke-width="24" stroke-linecap="round"/>
</g></svg>
"""


def main():
    for name, face in BADGES.items():
        svg = OUT / f"{name}.svg"
        svg.write_text(plug(face))
        subprocess.run(["rsvg-convert", str(svg), "-o", str(OUT / f"{name}.png")], check=True)
        print(name, "ok")


if __name__ == "__main__":
    main()
