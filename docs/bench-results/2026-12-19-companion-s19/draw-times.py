#!/usr/bin/env python3
"""Reset times for the S19 interruption trials. Written and committed before any trial ran.
Seed 20261219. Order of draws: Heltec append x20, Heltec rotation x20, Wio append x20,
Wio rotation x20. Append trials: randint(150, 2500) ms; rotation trials: randint(200, 2500) ms.
The time is milliseconds from the first stream command (rotation trials: from the first stream
command after the journal was brought to about 40 events before a rotation)."""
import random
r = random.Random(20261219)
for plat in ("heltec", "wio"):
    for mode, lo, hi in (("app", 150, 2500), ("rot", 200, 2500)):
        print(plat, mode, " ".join(str(r.randint(lo, hi)) for _ in range(20)))
