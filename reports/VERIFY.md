# Verify report, 2026-12-30 night EST

## Passed

- Unit tests: 4 passed. CRC32 vector cbf43926, synthetic BPS round trip,
  BPS mismatch blocked, IPS normal plus RLE plus expansion.
- Rule 1 exact game: Pokemon_-_Emerald_Version__USA__Europe__0_zz5y.gba,
  SHA1 f3ae088181bf583e55daf962a92bb46f4f1d07b7, CRC32 1f1c08fb,
  size 16,777,216. Gate passed.
- Patch-only proof: Pokemon-Demoted-player-patch.bps applied in pure
  Python to that exact game, output CRC32 b33a4816, output size
  33,554,432. Result labeled patch-only-pass, not a play proof.
- Wrong-base block: pokemon-emerald-demoted-proof.bps against that exact
  game was blocked, exit 1, source size mismatch 16,777,216 against
  required 33,554,432.

- Live mGBA play, 2026-12-30 night EST, after Git-FED said both: patched
  output from his exact Emerald booted in mGBA, title screenshot
  Pokemon DEMOTED 14,856 bytes nonblack, intro screenshot PROF. BIRCH
  3,799 bytes nonblack, emulator alive, intro shot not equal to title
  shot. Result pass for boot and intro route.
- Repository live: https://github.com/MuseAiBot/MuseAi-GBA-Playtest
  Pages https://museaibot.github.io/MuseAi-GBA-Playtest/ created,
  topics set, vulnerability alerts read-back 204, develop branch,
  release v0.1.0, issues 1 and 2 created last, wiki and discussions on.

## Unfinished

- Neighbor house route steps are a starter boot and intro sequence.
  The walk into the neighbor house still needs calibration against the
  exact patched output, with a screenshot inside the house and a
  restart check against the title screenshot. Boot and intro passing
  does not prove the neighbor house restart is fixed.
- Code scanning state and sponsor button rendering were not read back
  in this pass, so they are not claimed done.
