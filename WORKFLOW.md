# Workflow

## Piece 1: Building process

1. Identify the exact supplied game file, filename, size, CRC32, SHA1, SHA256.
2. Stop if the exact supplied file is missing. Edit nothing.
3. Edit only from that exact file, or source proven byte-identical to it.
4. Make the patch with the supplied file as source.
5. Apply the patch back to the supplied file with this harness, verify output hash.
6. Play the patched output from the start, including first houses and doors.
7. Screenshot proof from the patched output at the reported failure point.
8. Deliver patch only, exact base filename and CRC named.

## Piece 2: Read and follow workflow to build

- Rule 1 gate in code: `--expect-sha1` required, mismatch refuses the run.
- BPS mismatch blocks. Never force-apply a patch to the wrong base.
- ROM bytes stay local. Patched output is temp only, deleted after the run.
- Steps are JSON so every play route is repeatable and reviewable.
- Restart detection: a shot after entering a house must not equal title.

## Piece 3: Review, check, verify report

Every run writes report.json and REPORT.md with exact game facts, patch
facts, output CRC32, screenshots with byte sizes and nonblack checks,
and pass or the exact failure. Unfinished items stay listed as
unfinished. A run that only patches is labeled patch-only-pass, never
called a play proof.
