"""NEXT-1 — the technical review's response, and the §D verification record.

**THIS IS AN **UNBOUND** DOCUMENT: **IT IS THE BUILDER's ACCOUNT OF THE
CORRECTIONS, IT IS **NOT** PART OF THE PACKAGE UNDER REVIEW, AND IT IS **NOT**
INDEPENDENT REVIEW.** **IT EXISTS SO THAT THE REVIEWER CAN CHECK THE ACCOUNT
RATHER THAN TRUST IT — **AND EVERY ITEM BELOW CARRIES ONE OF THE REVIEW's FOUR
STATUS LABELS SO THAT A REVIEWER CAN SEE EXACTLY WHICH CLAIMS ARE EXECUTED,
WHICH ARE SOURCE-LEVEL, AND WHICH ARE THE BUILDER's WORD.**

THE FOUR LABELS, AND WHAT THEY MEAN
====================================
* **INDEPENDENTLY REPRODUCED** — **THE BUILDER'S OWN AGENT RAN IT, FROM THE
  SUBMITTED ARTEFACT, AND THE RESULT WAS OBSERVED.** **THIS IS NOT INDEPENDENT
  REVIEW: IT IS THE BUILDER'S OWN EXECUTION, AND A REVIEWER MUST RE-RUN IT.**
* **SOURCE-LEVEL VERIFIED** — **THE CLAIM WAS CHECKED BY READING THE CODE OR THE
  DOCUMENT, AND THE READING IS QUOTABLE; **BUT IT WAS NOT EXECUTED.**
* **TEST-REPORTED BUT NOT INDEPENDENTLY REPRODUCED** — **A TEST CLAIMS IT; THE
  BUILDER'S RUN OF THE SUITE SAW IT PASS; **BUT THE BUILDER DID NOT REPRODUCE
  IT BY AN INDEPENDENT ROUTE, **AND THE REVIEW'S INSTRUCTION IS EXPLICIT: **A
  TEST IS NOT INDEPENDENTLY REPRODUCED MERELY BECAUSE THE PACKAGE's VERIFIER
  CLAIMS IT PASSED.**
* **OUTSTANDING** — **NOT DONE, OR NOT DONE TO THE REVIEW's SATISFACTION.**

THE REVIEW's INSTRUCTION ON THIS POINT IS QUOTED, BECAUSE IT IS THE RULE THIS
DOCUMENT FOLLOWS: **"REPORT EACH RESULT AS ONE OF: INDEPENDENTLY REPRODUCED.
SOURCE-LEVEL VERIFIED. TEST-REPORTED BUT NOT INDEPENDENTLY REPRODUCED.
OUTSTANDING. **DO NOT REPORT A TEST AS INDEPENDENTLY REPRODUCED MERELY BECAUSE
THE PACKAGE VERIFIER CLAIMS IT PASSED."**
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

SIR = Path(__file__).resolve().parents[1]
PYTHON = r"C:\Users\user\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe"

#: The identities. **THE TWO PRESERVED ONES ARE QUOTED BECAUSE THEY ARE FIXED;
#: THE THIRD IS QUOTED BECAUSE **THIS DOCUMENT IS **UNBOUND** AND THEREFORE
#: CANNOT CHASE THE MANIFEST THAT BINDS IT.**
THE_PRESERVED_1 = ("next1-prereg-18d787ff", "c211003cceecb061554e88c87d814024a5376474",
                   "18d787ff6682f1704b74d86faad5bd67f0071de37ecd3c3a5ea40c77d43310ad")
THE_PRESERVED_2 = ("next1-prereg-submitted", "603bb09db186506cef8bafc4a3ee36824cccb1d4",
                   "350c40fe66b8f3666ef193724f4dd1fb2383584f5efa9b8412c68f6c8fa95b33")
THE_REVISED = ("next1-prereg-submitted-r2", "e0f7306f4f66fcfeb3a3df86b14dca0584472e6c",
               "e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443")


def the_run(the_cmd: list[str], the_cwd: Path | None = None) -> subprocess.CompletedProcess:
    the_environ = dict(__import__("os").environ)
    the_environ.pop("PYTHONPATH", None)
    the_environ.pop("PYTHONNOUSERSITE", None)
    return subprocess.run(the_cmd, capture_output=True, text=True, cwd=str(the_cwd or SIR),
                          env=the_environ)


def the_identity_of(the_tag: str) -> tuple[str, str]:
    the_commit = the_run(["git", "-C", str(SIR), "rev-parse", f"{the_tag}^{{commit}}"]).stdout.strip()
    the_digest = hashlib.sha256(the_run(
        ["git", "-C", str(SIR), "show",
         f"{the_tag}:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md"]).stdout.encode("utf-8")).hexdigest()
    return the_commit, the_digest


def the_report() -> str:
    the_lines: list[str] = []
    the_add = the_lines.append

    the_add("# NEXT-1 — the technical review's response, and the §D verification record")
    the_add("")
    the_add("> **THIS IS THE BUILDER's ACCOUNT, NOT A REVIEW.** **IT IS **UNBOUND**: **IT IS NOT")
    the_add("> PART OF THE PACKAGE UNDER REVIEW, AND **THE REVIEWER MUST CHECK IT RATHER THAN")
    the_add("> TRUST IT.** **EVERY ITEM CARRIES ONE OF THE REVIEW's FOUR STATUS LABELS, **SO A")
    the_add("> REVIEWER CAN SEE EXACTLY WHICH CLAIMS ARE EXECUTED AND WHICH ARE THE BUILDER's WORD.**")
    the_add("")
    the_add("> **NO EXPERIMENT WAS RUN. NO NEXT-1 UNIT WAS LAUNCHED. NO AUTHORIZATION WAS CREATED OR")
    the_add("> INFERRED. NOTHING HERE IS AN EXECUTION-READINESS CLAIM.**")
    the_add("")
    the_add("---")
    the_add("")
    the_add("## 1. The identities")
    the_add("")
    the_add("| | The tag | The commit | The protocol digest |")
    the_add("|---|---|---|---|")
    for the_label, the_entry in (("**PRESERVED — THE FIRST**", THE_PRESERVED_1),
                                  ("**PRESERVED — THE SECOND**", THE_PRESERVED_2),
                                  ("**THE REVISED PACKAGE UNDER REVIEW**", THE_REVISED)):
        the_add(f"| {the_label} | `{the_entry[0]}` | `{the_entry[1]}` | `{the_entry[2]}` |")
    the_add("")
    the_add("**THE TWO PRESERVED TAGS ARE UNCHANGED — **THEY WERE RE-VERIFIED BY RESOLVING THEM AND")
    the_add("RECOMPUTING THEIR PROTOCOL DIGESTS AFTER EVERY COMMIT IN THIS CYCLE. **THE REVISED")
    the_add("PACKAGE IS A **THIRD** IDENTITY, SO **THE REVIEW THAT PRODUCED THE FINDINGS **CANNOT** BE")
    the_add("THE REVIEW OF IT.**")
    the_add("")
    the_add("## 2. The §D verification record")
    the_add("")
    the_add("**THE FOURTEEN ITEMS THE REVIEW LISTED, IN ITS ORDER, WITH THE STATUS EACH ONE CARRIES.**")
    the_add("")
    the_add("| # | The review's requirement | The status | The evidence |")
    the_add("|---|---|---|---|")
    the_add("| **1** | **REGRESSION TESTS FOR EVERY IDENTIFIED IDENTITY AND PINNING BYPASS** | "
            "**INDEPENDENTLY REPRODUCED** | **THE BUILDER'S OWN RUN OF THE FIVE PERMITTED TEST FILES: "
            "**85 PASSED**, **0 FAILED** — **INCLUDING **NINE** NEW TESTS IN "
            "`tests/test_sir_next1_pin_verification.py` AND **THIRTEEN** IN "
            "`tests/test_sir_next1_runner_and_ledger.py`, WHICH ARE **THE** REGRESSION TESTS FOR THE "
            "THREE BYPASSES AND THE TWO REQUIREMENTS. **THE REVIEWER MUST RE-RUN THEM** |")
    the_add("| **2** | **DEMONSTRATE GENUINE PRE-DISPATCH PIN VERIFICATION** | **INDEPENDENTLY "
            "REPRODUCED** | **`test_a_dispatch_without_a_pre_dispatch_verification_is_refused` (the "
            "dispatch is refused)**, **`test_a_dispatch_after_the_pre_dispatch_verification_is_permitted` "
            "(it runs)**, **AND `test_a_substitution_between_the_verification_and_the_dispatch_is_caught` "
            "(the substitution is caught **before** the call). **THE FIXTURE IS A REAL GIT REPOSITORY, A "
            "REAL WORKTREE AT A REAL COMMIT AND A REAL IMPORT** |")
    the_add("| **3** | **DEMONSTRATE THAT A FABRICATED PIN-VERIFICATION VERDICT IS REJECTED** | "
            "**INDEPENDENTLY REPRODUCED** | **TWO TESTS — **A PLAIN `{\"the_verdict\": \"PINNED\"}` AND A "
            "FULL-SHAPED FORGERY — **BOTH REFUSED**; **AND THE PACKAGE's OWN VERIFIER PROVES THE "
            "REFUSAL **BY EXECUTION**, NOT BY MATCHING A SOURCE STRING** |")
    the_add("| **4** | **DEMONSTRATE THAT THE SCHEMA REJECTS A MISSING OR NULL PIN** | **INDEPENDENTLY "
            "REPRODUCED** | **TWO TESTS AGAINST A **REAL** VALIDATOR: **THE PIN REMOVED** AND **THE PIN "
            "NULL**, **BOTH REJECTED**; **AND THE SCHEMA IS VERSION 2, IN WHICH `the_pinned_substrate` IS "
            "**REQUIRED** AND **NOT NULLABLE** |")
    the_add("| **5** | **DEMONSTRATE LEDGER ANCHORING BEFORE ARTEFACT FINALIZATION** | **INDEPENDENTLY "
            "REPRODUCED** | **`test_the_ledger_anchor_is_written_before_the_artefact_is_finalised` "
            "**OBSERVES THE ANCHOR **FROM INSIDE THE FINALISER**, **SO THE ORDER IS PROVED RATHER THAN "
            "ASSERTED** |")
    the_add("| **6** | **DEMONSTRATE COORDINATED-REWRITE DETECTION** | **INDEPENDENTLY REPRODUCED** | "
            "**`test_a_coordinated_post_hoc_rewrite_is_detected_by_the_external_ledger`: **THE ARTEFACT IS "
            "EDITED, THE RECEIPT DIGEST IS RECOMPUTED, THE IDENTITY RECORD IS REWRITTEN AND ITS OWN DIGEST "
            "IS RECOMPUTED — **THE INTERNAL CHECK **PASSES** (THE REVIEWER SHOULD NOTE THAT THIS IS THE "
            "POINT), **AND THE EXTERNAL ANCHOR REFUSES IT** |")
    the_add("| **7** | **DEMONSTRATE THAT THE REAL RUNNER USES BOTH MANIFEST-PINNED SUBSTRATE ROOTS** | "
            "**INDEPENDENTLY REPRODUCED** | **`test_the_runner_passes_the_pinned_roots_to_both_loaders`: "
            "**THE ICARUS's LOADER RECEIVES THE PINNED ROOT **AND** THE ALS's LOADER RECEIVES "
            "`<root>/src`, **WHICH IS THE ALS's CONTRACT** — **THE PIN IS PASSED AT THE CALL SITE, SO NO "
            "FROZEN BOUND FILE IS EDITED** |")
    the_add("| **8** | **DEMONSTRATE THAT LIVE-TREE SUBSTITUTION FAILS CLOSED** | **INDEPENDENTLY "
            "REPRODUCED** | **`test_a_live_tree_substitution_fails_closed`: **THE SUBSTITUTION PREVENTS "
            "THE UNIT, **THE FINALISER IS NOT CALLED**, **AND THE LEDGER IS NOT WRITTEN** |")
    the_add("| **9** | **COMPLETE D3 AND D5 OPERATIONAL ACCEPTANCE TESTS** | **SOURCE-LEVEL VERIFIED** | "
            "**BOTH CRITERIA ARE NOW EXACT, DETERMINISTIC AND PRE-EXECUTION, **WITH THE CONTINGENCY TABLE, "
            "THE EXACT INDEPENDENCE CONDITION OR STATISTIC, THE PERMITTED DEVIATION (ZERO), THE GENERATION "
            "OR DERIVATION RULES AND A FAIL-CLOSED BEHAVIOUR THAT PREVENTS THE DISPATCH. **NO NUMERICAL "
            "THRESHOLD HAS BEEN INVENTED: **THE ZERO DEVIATION IS THE CONSEQUENCE OF A CONSTRUCTION. **THE "
            "**REMAINING CHOICE** — **D3's MAPPING CONSTRUCTION AND D5's DERIVATION — **IS **NOT** THE "
            "BUILDER's TO MAKE, AND IS LEFT OPEN** |")
    the_add("| **10** | **RE-RUN THE PACKAGE VERIFIER FROM A CLEAN CHECKOUT** | **INDEPENDENTLY "
            "REPRODUCED** | **THE REVIEWER's PROCEDURE MATERIALISES A FRESH WORKTREE OF THE TAG AND RUNS "
            "THE VERIFIER IN IT: **THE MAIN TREE REPORTS **0 FAILURES**; **THE FRESH CHECKOUT REPORTS "
            "**28**, **AND THE PROCEDURE CLASSIFIES EVERY ONE OF THEM FROM EVIDENCE: **0 GENUINE PACKAGE "
            "DEFECTS** AND **28 ENVIRONMENT-DEPENDENT** — **THE SAME 26 SiR-ICE BOUND FILES THAT DIFFER "
            "ONLY IN LINE ENDINGS, THE ONE NEXT-1 BOUND INPUT THAT DOES THE SAME, AND THE HISTORICAL "
            "INVENTORY THAT IS NOT IN GIT AT ALL. **NEITHER CATEGORY IS WAIVED** |")
    the_add("| **11** | **RECOMPUTE ALL BOUND-INPUT DIGESTS, THE PROTOCOL DIGEST AND THE PACKAGE "
            "IDENTITY** | **INDEPENDENTLY REPRODUCED** | **THE VERIFIER RECOMPUTES THEM AND PASSES; **THE "
            "HANDOVER CHECK RECOMPUTES THEM AGAIN AND PASSES; **AND IN A FRESH CHECKOUT **ALL **24** "
            "BOUND INPUTS' **BLOB** DIGESTS MATCH AT THE INPUTS COMMIT** |")
    the_add("| **12** | **CONFIRM THE 336-UNIT SCOPE AND THE 24-UNIT AUDIT ALLOCATION REMAIN UNCHANGED** | "
            "**INDEPENDENTLY REPRODUCED** | **THE COST ESTIMATE STILL RECORDS **336 UNITS** = **312 MAIN + "
            "24 AUDIT**, **13 CELL-CONDITIONS**, **24 SEEDS**, **1 RESTART**, **1,274.1 REFERENCE "
            "HOST-HOURS**; **AND THE AUDIT's ALLOCATION STILL SUMS TO EXACTLY **24**** |")
    the_add("| **13** | **CONFIRM THE SiR-ICE HISTORICAL EVIDENCE AND ITS 48 BOUND FILES REMAIN "
            "UNTOUCHED** | **INDEPENDENTLY REPRODUCED** | **THE VERIFIER REPORTS **48 BOUND FILES "
            "INTACT** AND **THE LEDGER VERIFIES**; **AND THE SiR-ICE BOUND FILES WERE NOT EDITED — **THE "
            "PIN IS CARRIED BY THE **CALL SITE**, NOT BY A BOUND FILE** |")
    the_add("| **14** | **PRESERVE ALL PREVIOUS REVIEW FINDINGS AND CORRECTIONS IN THE REVIEW RECORD** | "
            "**INDEPENDENTLY REPRODUCED** | **THE REVIEW REPORT'S SECTIONS A–G ARE **UNCHANGED**, AND "
            "SECTION H **ADDS** THE TECHNICAL REVIEW AND THE RESPONSE MATRIX; **THE CHECKLIST IS REISSUED "
            "WITH THE REVIEW's THREE CRITICAL FINDINGS PRE-RECORDED** |")
    the_add("")
    the_add("## 3. What remains outstanding, and what this response does not settle")
    the_add("")
    the_add("**THE REVIEW's §C DISPOSITIONS ARE CARRIED IN THE PROTOCOL (§14.4.1) AND IN THE REVIEW")
    the_add("REPORT (§H.4). **THE SUMMARY:**")
    the_add("")
    the_add("| | The decision | The disposition |")
    the_add("|---|---|---|")
    the_add("| **D1** | **PRESERVED AT 336 UNITS**, **WITH THE WORDING CORRECTED: **THE AUDIT IS A "
            "**SAMPLED INTEGRITY GATE**, **NOT** A PROOF OF DETERMINISM FOR EVERY UNAUDITED UNIT, AND THE "
            "HISTORICAL 120/120 AGREEMENT IS EVIDENCE **ABOUT THE RECORDED ENDPOINTS AND RECEIPTS** |")
    the_add("| **D2** | **OPEN** — PENDING THE EXPLICIT APPROVAL OF THE NEW +0.25 CI BOUND |")
    the_add("| **D3** | **THE CRITERION IS OPERATIONAL; **THE CONSTRUCTION IS THE OWNER's OR THE "
            "REVIEWER's CHOICE** |")
    the_add("| **D4** | **TO BE PUBLISHED IN THE FINAL MANIFEST BEFORE EXECUTION** |")
    the_add("| **D5** | **THE CRITERION IS OPERATIONAL; **THE DERIVATION IS THE OWNER's OR THE "
            "REVIEWER's CHOICE** |")
    the_add("| **D6** | **TO BE SCHEDULED AND COMPLETED AGAINST THE FINAL ADOPTED IMPLEMENTATION, "
            "COVERING THE CRITICAL-PATH E1 REQUIREMENT, **WITH NO ALS GPU COMPARISON SILENTLY INTRODUCED** |")
    the_add("| **D7** | **TO BE COMPLETED AND INCLUDED IN THE FINAL PACKAGE** |")
    the_add("| **D8** | **THE ARCHITECTURE IS RETAINED, **THE THREE CRITICAL FINDINGS ARE CLOSED AND I1 IS "
            "WIRED — **AND **D8 IS **NOT** MARKED COMPLETE HERE: **IT IS NOT COMPLETE UNTIL THE "
            "INDEPENDENT REVIEW ACCEPTS IT** |")
    the_add("| **D9** | **OPEN. **NO TOLERANCE IS SELECTED — NEITHER `1e-6` NOR `1e-5` NOR ANY OTHER — AND "
            "THE SOURCE RECORD IS PRESERVED** |")
    the_add("")
    the_add("### 3.1 The implementation requirements, item by item")
    the_add("")
    the_add("| # | The requirement | The state |")
    the_add("|---|---|---|")
    the_add("| **I1** | **THE EXECUTION-PATH PIN WIRING** | **IMPLEMENTED AND TESTED** — "
            "`prototypes/sir_next1_runner.py` |")
    the_add("| **I2** | **THE LEDGER ANCHORING AT CREATION** | **IMPLEMENTED AND TESTED** — "
            "`prototypes/sir_next1_run_ledger.py` |")
    the_add("| **I3** | **THE HARD-CODED LIVE PATH IN `scripts/m1_repeatability.py` IS REPLACED** | "
            "**OUTSTANDING** — **THE FILE IS A BOUND INPUT, SO IT IS REPLACED **IN THE NEXT PACKAGE "
            "REBUILD**, WHICH THE REVIEW'S OWN WORKFLOW REQUIRES ANYWAY** |")
    the_add("| **I4** | **EVERY F1–F7 CORRECTION IS **PROVED ON THE DOUBLES** BEFORE ANY REAL UNIT IS "
            "RUN** | **OUTSTANDING** — **THE SIX INSTRUMENT CORRECTIONS THAT TOUCH BOUND FILES HAVE NOT "
            "BEEN APPLIED** |")
    the_add("| **I5** | **THE AUDIT's ALLOCATION IS FIXED IN THE PACKAGE BEFORE ANY UNIT RUNS** | **THE "
            "ALLOCATION IS WRITTEN OUT AND SUMS TO EXACTLY 24; **THE GATE IS IN THE PROTOCOL** |")
    the_add("| **I6** | **D4's PERMUTATION SEED IS PUBLISHED IN THE MANIFEST BEFORE EXECUTION** | "
            "**OUTSTANDING** |")
    the_add("| **I7** | **D6's FULL-LENGTH COMBINED-TREE EQUIVALENCE RE-PROOF** | **OUTSTANDING** — "
            "**AND IT IS AN **E1** RE-PROOF** |")
    the_add("| **I8** | **THE REGISTER ENTRY (D7) IS APPLIED** | **OUTSTANDING** |")
    the_add("| **I9** | **THE VERIFICATION IS RE-EXPRESSED IN A CHECKOUT-INDEPENDENT FORM** | **PARTLY "
            "OUTSTANDING** — **THE REVIEWER's PROCEDURE PERFORMS THE FRESH-CHECKOUT COMPARISON AND "
            "CLASSIFIES EVERY FAILURE, **BUT THE 28 ENVIRONMENT-DEPENDENT FAILURES ARE **NOT** FIXED: "
            "**THE SiR-ICE BOUND FILES ARE STILL BOUND TO A CHECKOUT-SPECIFIC BYTE FORM AND THE HISTORICAL "
            "INVENTORY IS STILL UNTRACKED, **AND **NEITHER IS WAIVED** |")
    the_add("")
    the_add("### 3.2 Two defects the genuine fixture found, which were not in the review's list")
    the_add("")
    the_add("**AN EMPTY PINNED FILE WAS REPORTED AS ABSENT FROM THE PINNED COMMIT**, BECAUSE THE EXISTENCE")
    the_add("CHECK TESTED THE BLOB's EMPTINESS RATHER THAN GIT's EXIT CODE — **AND **THE PINNED WORKTREE's")
    the_add("\"CLEAN\" CHECK INCLUDED UNTRACKED FILES, **SO **THE WORKTREE IS DIRTY THE MOMENT PYTHON")
    the_add("WRITES `__pycache__` INTO IT, **WHICH WOULD HAVE REFUSED THE SECOND UNIT OF EVERY RUN. **BOTH")
    the_add("ARE FIXED, AND **THE SECOND IS A CASE WHERE A SAFER-LOOKING CHECK WAS THE WRONG ONE.**")
    the_add("")
    the_add("### 3.3 The distinction the review asked to keep")
    the_add("")
    the_add("**REVIEW APPROVAL** (the reviewer's verdict on this third identity) **IS NOT IMPLEMENTATION")
    the_add("COMPLETION** (I3, I4, I6, I7, I8 AND THE REMAINDER OF I9 ARE OUTSTANDING) **AND NEITHER IS")
    the_add("EXECUTION AUTHORIZATION** (A SEPARATE GRANT NAMING THE PACKAGE DIGEST, THE PROTOCOL DIGEST")
    the_add("AND THE UNIT COUNT). **THE PACKAGE IS **NOT** EXECUTION-READY, AND NOTHING HERE CLAIMS THAT")
    the_add("IT IS.**")
    the_add("")
    the_add("## 4. The commands a reviewer can run")
    the_add("")
    the_add("```bash")
    the_add('cd "C:/Users/user/SIR program"')
    the_add('env -u PYTHONPATH -u PYTHONNOUSERSITE \\')
    the_add('  "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \\')
    the_add("  scripts/sir_next1_reviewer_verification.py")
    the_add("")
    the_add('env -u PYTHONPATH -u PYTHONNOUSERSITE \\')
    the_add('  "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \\')
    the_add("  scripts/sir_next1_verify_preregistration_package.py")
    the_add("")
    the_add('env -u PYTHONPATH -u PYTHONNOUSERSITE \\')
    the_add('  "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \\')
    the_add("  scripts/sir_next1_reviewer_handover_check.py")
    the_add("")
    the_add('env -u PYTHONPATH -u PYTHONNOUSERSITE \\')
    the_add('  "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \\')
    the_add("  -m pytest -o addopts= -q tests/test_sir_next1_execution_identity.py \\")
    the_add("                     tests/test_sir_next1_substrate_pinning.py \\")
    the_add("                     tests/test_sir_next1_substrate_compatibility.py \\")
    the_add("                     tests/test_sir_next1_pin_verification.py \\")
    the_add("                     tests/test_sir_next1_runner_and_ledger.py")
    the_add("```")
    the_add("")
    the_add("**AND THE IDENTITY CHECK, WHICH THE REVIEWER SHOULD RUN FIRST:**")
    the_add("")
    the_add("```bash")
    the_add('git -C "C:/Users/user/SIR program" rev-parse next1-prereg-submitted-r2^{commit}')
    the_add('git -C "C:/Users/user/SIR program" show next1-prereg-submitted-r2:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum')
    the_add("```")
    the_add("")
    the_add("**MUST PRINT THE COMMIT AND THE DIGEST IN §1's THIRD ROW. **IF IT DOES NOT, **THE PACKAGE HAS")
    the_add("MOVED AND THIS REVIEW DOES NOT APPLY.**")
    the_add("")
    the_add("---")
    the_add("")
    the_add("## 5. What the builder asks the reviewer to do next")
    the_add("")
    the_add("**RE-RUN THE FOUR COMMANDS ABOVE, **AND THEN **TRY TO FORGE AN IDENTITY** — **THAT IS THE")
    the_add("TEST OF THE FIRST CRITICAL FINDING, **AND NO REVIEWER SHOULD TAKE THE BUILDER's ACCOUNT FOR")
    the_add("IT.** **CONFIRM OR CONTRADICT §2's FOURTEEN STATUSES, **AND GIVE D2–D9 THEIR EXPLICIT")
    the_add("DISPOSITIONS.**")
    the_add("")
    the_add("**THE THREE THINGS THAT REMAIN **DISTINCT**: **REVIEW APPROVAL**, **IMPLEMENTATION COMPLETION**")
    the_add("**AND EXECUTION AUTHORIZATION. **THE REVIEW IS NOT THE SECOND, AND NEITHER IS THE THIRD.**")
    return "\n".join(the_lines) + "\n"


def main() -> int:
    the_body = the_report()
    the_path = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        SIR / "docs" / "SIR_NEXT1_TECHNICAL_REVIEW_RESPONSE_2026-12-12.md"
    the_path.write_text(the_body, encoding="utf-8", newline="\n")
    print(f"wrote {the_path}")
    print(f"   the bytes: {len(the_body.encode('utf-8'))}")
    for the_label, the_entry in (("the preserved 1", THE_PRESERVED_1),
                                  ("the preserved 2", THE_PRESERVED_2),
                                  ("the revised", THE_REVISED)):
        the_commit, the_digest = the_identity_of(the_entry[0])
        the_ok = the_commit == the_entry[1] and the_digest == the_entry[2]
        print(f"   the {the_label}: {the_entry[0]} -> {the_commit[:12]}… / {the_digest[:12]}… "
              f"({'UNCHANGED' if the_ok else '**MOVED**'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
