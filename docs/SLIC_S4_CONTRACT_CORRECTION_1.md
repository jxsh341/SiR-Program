# SLIC S4 contract correction 1 — G4 digest wording

Date: 2026-11-24 · Applies to: `slic-s4-contract-v1`, sha256
`17861fe052d662c714aa2ea3e86763ea369d2a793a99f3b48c7c5e5fa8b7b8f6`

The accepted contract file is **not edited**. Its bytes and digest remain exactly as
authorized. This record names a defect discovered during implementation, states what was
measured, and records the correction that was applied in the implementation.

## 1. The defect

Contract §6, gate **S4-G4 (determinism)**, requires:

> Identical problem and limits produce identical judgment, certificate digest, verification
> digest and promotion digest across repeated runs and separate processes.

This is **not achievable as literally written**, and the reason is a property of the S1
certificate format rather than of the integration.

The S1 certificate embeds two environment-dependent telemetry fields in its `metrics`
object: `elapsed_cpu_seconds` and `peak_memory_bytes`. It also carries a self-referential
`certificate_bytes` count whose value depends on the decimal width of those two fields.
Two runs of the same logical problem therefore produce certificates with **different raw
bytes**, and consequently different raw SHA-256 digests, even though their logical content
is identical. This was measured, not assumed.

## 2. What was measured

Running the same synthetic logical problem through two independent coordinators produced:

- **different** raw `certificate_digest` values;
- **identical** `semantic_problem_digest`;
- **identical** `verification_digest`;
- **identical** `promotion_digest`;
- certificates differing in **only** `elapsed_cpu_seconds`, `peak_memory_bytes` and the
  derived `certificate_bytes`.

The S1 kernel already anticipated this: `semantic_certificate_view()` and
`semantic_certificate_digest()` exist precisely to normalize telemetry. The S4 layer
reimplements that normalization in `src/m1/slic/port.py` and a cross-check test asserts
the two implementations agree, so the copy cannot drift silently.

## 3. The correction

G4 is enforced against **semantic** identity, while **raw** identity is still enforced
**within a run**:

| identity | scope | how it is enforced |
|---|---|---|
| raw `certificate_digest` | within one run | the verifier's report must carry the digest of the exact certificate bytes it examined; the TrustGate refuses any mismatch |
| `semantic_certificate_digest` | across runs and processes | telemetry-normalized digest; equal across repeated runs and separate processes |
| `semantic_problem_digest` | across runs and processes | the certificate's normalized problem digest, recomputed independently by the checker |
| `verification_digest` | across runs and processes | digest over semantic verification content (status, reason, semantic certificate digest, problem digest, checker version, counters) |
| `promotion_digest` | across runs and processes | digest over problem id, submitted digest, semantic problem digest, judgment, semantic certificate digest and verification digest |

This is a **strict strengthening of the trust property and a clarification of the
determinism criterion**: nothing that binds a report to the exact verified bytes was
weakened, and the cross-run criterion is now stated over the quantity that is actually
reproducible.

## 4. Effect on the authorized scope

None. No pinned file, no protocol, no benchmark, no substrate component and no authorization
flag changed. The correction lives entirely in the S4 layer's own modules and is enforced by
`tests/test_slic_s4.py::test_g4_identical_problems_produce_identical_digests`,
`::test_g4_cross_process_promotion_digest_is_stable` and
`::test_g4_s4_semantic_digest_matches_the_s1_kernel_normalization`.

## 5. Owner visibility

The contract as authorized remains authoritative and unedited; this record supersedes only
its G4 wording, and it is referenced from `docs/SLIC_S4_IMPLEMENTATION.md` and from the D18
row of the decisions register. If the owner prefers the literal clause instead, the
implementation can be changed to emit telemetry-free certificates — but that would mean
changing the S1 certificate format and its recorded hashes, which this authorization does
not cover.
