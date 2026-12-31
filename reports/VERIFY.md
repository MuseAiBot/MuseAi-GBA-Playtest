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

## Unfinished

- Live mGBA play of the patched output was not run in this pass. The
  existing mGBA binary already on the VM needs Git-FED go-ahead before
  Muse runs it, because a security check flagged the tool listing that
  surfaced it.
- Neighbor house route steps are a starter boot and intro sequence.
  The walk into the neighbor house still needs calibration against the
  exact patched output, with a screenshot inside the house and a
  restart check against the title screenshot.
- GitHub repository creation and Workflow 1 completion are reported
  separately with the repository link, or the exact blocker if creation
  is refused.
