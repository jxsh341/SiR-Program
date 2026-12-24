# SiR NEXT-1 — R9.1 INDEPENDENT REVIEW RESPONSE

**Status:** RECORDED — the enforcement corrections are reviewed PASS; the
authorization binding is NOT re-signed; the separate execution-authorization
decision is open and belongs to the programme owner alone.

**Date:** 2026-12-24 · **Branch:** `next/next1-r3`

---

## 1. What was reviewed

| Item | Value |
|---|---|
| The reviewed commit | `1076af0d62a454875e41d6b60bb987e278a2ed37` (R9.1 — the ACL verifier's empty-parse fail-open, closed) |
| The review verdict | **PASS**, with F1–F5 recorded |
| The prior commit | `a3905226c90de5635239cb666084c273633ac8de` (R9 — the two trust-boundary defects plus the protection-record defect) |
| The F1 correction | `cd65490` (R9.2 — platform-explicit tests; test file only, **no enforcement-module change**) |

## 2. The enforcement-module hash reconciliation

**Both hashes reported during the cycle are real revisions of the same
module, and both are verified here against the exact commits:**

| Revision | The enforcement module's SHA-256 | What it is |
|---|---|---|
| `e3886487b9c5…fb17` (the R8 pin) | `14231153adc68f3641f9a0bed2a53c186105665b3ba327ea6d1eb91f40ee96a4` | **The revision the approved binding pins.** This is the digest the live-authority verifier compares against. |
| `a3905226c90d…c8de` (R9) | `067e6d91ea95c22819fcc6d8656092bf221d24596352744d88376c0c06e52a17` | The module with the three trust-boundary corrections — the working tree at the time the live-authority test first went red. |
| `1076af0d62a4…2ed37` (R9.1, reviewed) | `9c40ea9ab03b141154487952546f7ecca2b6746e511e659706f0d499bb4df966` | The reviewed revision; also the current working tree. |

**The reconciliation's consequence, stated plainly:** the reviewed
revision's digest (`9c40ea9…`) and the prior revision's digest
(`067e6d91…`) both differ from the approved binding's pin (`14231153…`),
**so the live authority remains INVALID until a fresh authorization
binding is created at sign-off.** That is the digest discipline holding,
not a defect.

## 3. F1 — found, corrected

**The finding:** the five regression tests for the ACL parser exercised
only the Windows branch. On a POSIX host they would pass vacuously (the
mode branch refuses the unchmodded temporary directory for the wrong
reason) and the positive test would fail.

**The disposition (commit `cd65490`, test file only — no enforcement-module
change, so no authorization surface moves):**

- The five Windows-branch tests carry `skipif(os.name != "nt")`, with the
  reason naming the branch they exercise.
- **Two POSIX counterparts** were added, so the same fail-closed property
  is tested on the other branch: the mode branch must establish `0o700`
  (an unprotected `0o755` store is refused; the protected store passes).
  The empty-parse class does not arise on POSIX — `stat` either yields the
  mode or raises — which is why the counterparts test mode establishment
  rather than a parse.

**On this workstation (Windows): 22 tests, 20 passed, 2 skipped (the POSIX
counterparts), 0 failed.**

## 4. F2–F5 — preserved as documented observations, unactioned

**F2–F5 are preserved as observations and are NOT actioned in this
response. Their full text is preserved in the independent review report
itself; this record deliberately does not paraphrase findings whose text
it has not been given, so this record cannot drift from the review. When
the review report's text is filed here, this section will carry it
verbatim. No scope expansion has been made for any of them.**

## 5. The authorization state — unchanged by this record

- The approved binding still pins the R8 revision
  (`e3886487…fb17`, module digest `14231153…96a4`).
- **The binding is NOT re-signed**, by the owner's instruction.
- `test_the_live_authority_is_accepted_under_r6_as_approved` **remains
  red, by design** — the digest discipline holding.
- At sign-off, the fresh authorization binding is created against the
  signed-off revision, and the formerly red test is rerun as part of the
  sign-off evidence.
- **The separate execution-authorization decision follows that, and is the
  programme owner's alone.**

## 6. Governance

No workload was executed, no NEXT-1 unit was consumed, no output root was
created, neither substrate was modified, and WP-GCD01 was not touched.
No experimental authorization is granted or implied by this record.
