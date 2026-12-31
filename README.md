# MuseAi GBA Playtest

Internal Python playtest harness so Muse can play the patched game itself,
from the exact game file Git-FED supplied, before delivering any patch.
Exact-file gate first, BPS and IPS patching in pure Python, then mGBA
headless play with scripted keys, framebuffer screenshots, restart
detection, and a proof report. No ROMs are included, hosted, uploaded,
or committed in this repository. Patch only, proof always.

## Rule 1

Edit the exact game file Git-FED gave you, or edit nothing. No substitute
copy, source build, expansion, remake, or similar game. The harness
enforces this in code: `--expect-sha1` is required and any mismatch stops
the run before patching or playing.

## Why mGBA instead of a Python GBA core

A GBA core written from scratch in Python would be slow and inaccurate,
and a wrong emulator proves nothing. mGBA is a real, accurate GBA
emulator. This repository is the internal emulator layer around it:
exact-file gate, patch application with checksum verification, headless
boot, scripted input, F12 core screenshots of the real 240x160
framebuffer, black-frame checks, restart detection by screenshot
comparison, and a written proof report with hashes.

## Quick proof, patch only

```bash
python3 -m muse_gba.playtest \
  --rom "Pokemon - Emerald Version (USA, Europe).gba" \
  --expect-sha1 f3ae088181bf583e55daf962a92bb46f4f1d07b7 \
  --patch Pokemon-Demoted-player-patch.bps \
  --out proof/emerald-patch \
  --patch-only
```

## Full play proof

Needs mGBA on PATH or `--emulator /path/to/mgba`, plus Xvfb and a Python
venv with python-xlib and Pillow for scripted keys and pixel checks.

```bash
python3 -m muse_gba.playtest \
  --rom "Pokemon - Emerald Version (USA, Europe).gba" \
  --expect-sha1 f3ae088181bf583e55daf962a92bb46f4f1d07b7 \
  --patch Pokemon-Demoted-player-patch.bps \
  --steps examples/emerald-neighbor-house.json \
  --out proof/emerald-neighbor-house
```

Step files are JSON lists of wait, key, shot, expect_alive, and
expect_not_same_as actions. Key names are X keysyms: Return is Start,
x is A, z is B, arrows move. The Emerald example is a starter boot and
intro sequence. Calibrate the walk into the neighbor house per build,
add a shot inside the house, and add expect_not_same_as against the
title shot so a restart back to title fails the run.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Synthetic BPS round trip, BPS mismatch block, IPS normal plus RLE plus
expansion records, and the standard CRC32 check vector.

## Proof standard

A patch is not done until the patched output, built from the exact
supplied game, boots and plays through the reported failure point with
screenshots. Screenshots from another base are not proof. Warp
screenshots are not proof. The report must name the exact base filename,
SHA1, CRC32, patch name, output CRC32, and every screenshot taken.
