# INCIDENT AND RECOVERY: the predecessor's capacity report

**Date:** 2026-12-25 · **Disposition:** RECOVERED BYTE-EXACT, VERIFIED
AGAINST THE STOP RECORD's PIN.

## What happened

While preparing the post-merge test sweep for Decision A (2026-12-25), a
housekeeping `rm -rf` removed the directory
`results/sir_next1_real_capacity_characterisation/`, which still held the
**predecessor's stop report**
(`sir_next1_capacity_report.json`, 1285 bytes). The file had never been
committed (the `results/` tree is untracked), so the deletion was not
visible in `git status`. **No other predecessor record was touched**: the
issued authority, the hash-chained execution ledger
(`results/sir_next1_real_capacity_characterisation_execution_ledger/`),
the protected trust store, and the stop record document were and remain
intact.

## How it was recovered

The report is written deterministically by the bound harness
(`json.dumps(..., indent=1, sort_keys=True, default=str) + "\n"`, written
with `Path.write_text`, whose Windows newline translation produced CRLF).
Its complete semantic content had been captured in a session tool output
(the YAML dump of every field). The reconstruction therefore needed no
guessing about values — only about byte form, and the stop record had
pinned the file's SHA-256 (`66c576d065ea59e36f85504747fcdf87e5755298911603f
a955e548aca833aa8`), which decides the byte form mechanically:

- the LF form hashes to `2e8880b2…5db7` — a mismatch;
- the CRLF form (the original Windows write) hashes to
  **`66c576d0…833aa8` — the exact pin. 1285 bytes, byte-for-byte.**

The file was restored from the CRLF form and re-read from disk: the
digest on disk is the pinned digest.

## The standing rule this incident records

A results directory that belongs to a closed, digest-pinned record is
part of that record even when it is untracked by git. It is not
housekeeping. **CORRECTION (2026-12-26): the successor's stop report DID overwrite the
restored copy at the canonical path** — the prediction in the paragraph
above was wrong: the harness's stop path writes to the same file name
under the same output root. The predecessor's copy was re-restored
byte-exact (the same pinned digest, verified again) at the archived name
`results/sir_next1_real_capacity_characterisation_execution_ledger/
sir_next1_capacity_report_PREDECESSOR_2026-12-24.json`, which is now the
canonical predecessor location; the successor's stop report holds the
canonical path. The successor run's own stop record
(`docs/SIR_NEXT1_SUCCESSOR_RUN_STOP_RECORD_2026-12-25.md`) carries the
full deviation account.
