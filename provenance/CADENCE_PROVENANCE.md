# Provenance - Cadence (upstream research dependency)

**Repository:** https://github.com/muellerberndt/cadence
**Commit:** `d4a2cd09513daf0e49364d5bfee4a56bdab84f31`
**Commit date:** 2026-11-07T16:13:15+07:00
**Version:** 0.95.0
**Licence:** unknown - GPLv3: True
**Licence text:** preserved at `provenance/cadence_LICENSE.txt` (sha256 `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`)
**Upstream LICENSE sha256:** `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`

## Checkout configuration (this is part of the provenance)

- `core.autocrlf = false`
- `core.eol = lf`

> core.autocrlf=true rewrites LF->CRLF on checkout and changes published file bytes; the upstream digest verifier then fails on a clone that is otherwise byte-for-byte the upstream release

## Integrity receipts

- **upstream published benchmark copies** - verified: **True** (`Verified 151 published benchmark copies and their receipt digests.`)

## Protocol -> published receipt, by digest

| protocol file | sha256 | published receipts for this digest |
|---|---|---|
| `benchmarks\arena_confirmation\protocol.json` | `bd72b22681b25e1c...` | - |
| `benchmarks\arena_memory\protocol.json` | `51a919f3ece74b5d...` | - |
| `benchmarks\arena_phase_budget\protocol.json` | `f6bf7ec588ffd4bf...` | - |
| `benchmarks\chain\protocol.json` | `5b91764365c0256d...` | - |
| `benchmarks\competing\protocol.json` | `7431ddcc69298fba...` | `benchmarks\competing\results\development-hard-2026-10-10.json.gz`, `benchmarks\competing\results\development-hard-melee-2026-10-10.json.gz`, `benchmarks\competing\results\development-hard-melee-memory-rate-0.05-2026-10-10.json.gz`, `benchmarks\competing\results\development-hard-melee-memory-rate-0.2-2026-10-10.json.gz`, `benchmarks\competing\results\development-hard-melee-no-memory-2026-10-10.json.gz`, `benchmarks\competing\results\development-soft-2026-10-10.json.gz`, `benchmarks\competing\results\development-soft-melee-2026-10-10.json.gz` |
| `benchmarks\keydoor\protocol-3-reselection.json` | `14d097614282b8b6...` | - |
| `benchmarks\keydoor\protocol-3.json` | `f8bf4d7698c72905...` | `benchmarks\keydoor\results\audit-recurrent-maintainer-2026-10-08.json.gz`, `benchmarks\keydoor\results\confirmation-3-2026-10-08.json.gz`, `benchmarks\keydoor\results\development-eligibility-candidate-maintainer-2026-10-08.json.gz`, `benchmarks\keydoor\results\development-eligibility-control-maintainer-2026-10-08.json.gz` |
| `benchmarks\keydoor\protocol-eligibility-development.json` | `289f52cb20cb8f29...` | - |
| `benchmarks\keydoor\protocol-retention-development.json` | `f909950195a0e691...` | - |
| `benchmarks\keydoor\protocol.json` | `8cc9ed188c91a7f7...` | `benchmarks\keydoor\results\confirmation-2026-10-06.json.gz`, `benchmarks\keydoor\results\variant-composed-critic-2026-10-06.json.gz`, `benchmarks\keydoor\results\variant-scarcity-2026-10-06.json.gz` |
| `benchmarks\local_equilibrium\protocol.json` | `1ddcd7909ac6f8d3...` | - |
| `benchmarks\local_equilibrium_longer\protocol.json` | `52ae44bfa01bd607...` | - |
| `benchmarks\recall\protocol-finite-2.json` | `a91ddb6755ed476b...` | `benchmarks\recall\results\audit-finite-2-maintainer-2026-10-08.json.gz`, `benchmarks\recall\results\finite-2-2026-10-08.json.gz` |
| `benchmarks\recall\protocol-finite-3.json` | `957a66fbf60f077c...` | `benchmarks\recall\results\audit-finite-3-maintainer-2026-10-08.json.gz`, `benchmarks\recall\results\finite-3-2026-10-08.json.gz` |
| `benchmarks\recall\protocol-finite-4.json` | `767c45d47b2b50a9...` | `benchmarks\recall\results\finite-4-2026-10-10.json.gz` |
| `benchmarks\recall\protocol-finite-5.json` | `93fd102384f988ce...` | `benchmarks\recall\results\finite-5-2026-10-10.json.gz` |
| `benchmarks\recall\protocol-finite-history.json` | `df016e96394ec8f0...` | - |
| `benchmarks\recall\protocol-finite.json` | `5e0535ce38600560...` | `benchmarks\recall\results\development-finite-a1.0-d0.8-2026-10-08.json.gz`, `benchmarks\recall\results\finite-1-2026-10-08.json.gz` |
| `benchmarks\recall\protocol-reward.json` | `dfe3558aacf71499...` | - |
| `benchmarks\relevance\protocol.json` | `909410a8bed25db5...` | - |
| `benchmarks\reversal\protocol.json` | `2f60a49656f101f7...` | `benchmarks\reversal\results\confirmation-2026-10-06.json.gz`, `benchmarks\reversal\results\development-homeostasis-0.02-2026-10-11.json.gz`, `benchmarks\reversal\results\development-homeostasis-founder-2026-10-11.json.gz`, `benchmarks\reversal\results\development-income-candidate-additional-2026-10-08.json.gz`, `benchmarks\reversal\results\development-income-candidate-initial-2026-10-08.json.gz`, `benchmarks\reversal\results\development-income-control-additional-2026-10-08.json.gz`, `benchmarks\reversal\results\development-income-control-initial-2026-10-08.json.gz`, `benchmarks\reversal\results\development-temperature-combined-2026-10-08.json.gz`, `benchmarks\reversal\results\development-temperature-credit-only-2026-10-08.json.gz`, `benchmarks\reversal\results\variant-record-surprise-2026-10-06.json.gz` |
| `benchmarks\rhythm\protocol-2.json` | `017b7f8b2c9ea53c...` | `benchmarks\rhythm\results\confirmation-2-2026-10-08.json.gz`, `benchmarks\rhythm\results\confirmation-2-maintainer-2026-10-08.json.gz` |
| `benchmarks\rhythm\protocol-loop.json` | `13499a1dae5861e5...` | `benchmarks\rhythm\results\audit-loop-revision2-2026-10-08.json.gz`, `benchmarks\rhythm\results\confirmation-loop-2026-10-08.json.gz` |
| `benchmarks\rhythm\protocol-native-history.json` | `5359729de74b9fc5...` | - |
| `benchmarks\rhythm\protocol-reward-2.json` | `e942a1779f2da52e...` | `benchmarks\rhythm\results\audit-reward-2-maintainer-2026-10-08.json.gz`, `benchmarks\rhythm\results\confirmation-reward-2-2026-10-08.json.gz` |
| `benchmarks\rhythm\protocol-reward-3.json` | `7fc1bc9b5bf9d09a...` | `benchmarks\rhythm\results\audit-reward-3-maintainer-2026-10-08.json.gz`, `benchmarks\rhythm\results\confirmation-reward-3-2026-10-08.json.gz` |
| `benchmarks\rhythm\protocol-reward.json` | `f78c3f81f0c5d22c...` | `benchmarks\rhythm\results\audit-reward-1-maintainer-2026-10-08.json.gz`, `benchmarks\rhythm\results\confirmation-reward-2026-10-08.json.gz` |
| `benchmarks\rhythm\protocol-timing.json` | `fc714c04712eb588...` | `benchmarks\rhythm\results\development-timing-1.json.gz`, `benchmarks\rhythm\results\development-timing-2.json.gz` |
| `benchmarks\rhythm\protocol.json` | `424a1604308725b3...` | `benchmarks\rhythm\results\confirmation-2026-10-04.json.gz` |
| `benchmarks\stream_words\protocol-history.json` | `34f7aca8961ec32e...` | - |
| `benchmarks\stream_words\protocol.json` | `fad9ae7d52d01a71...` | - |
| `benchmarks\system1_cuda\protocol.json` | `6aea647ef6188926...` | - |

## Notes

- The upstream paper describes version 0.91.0 (29 October 2026). The evaluated commit is a later release; every claim about the code is verified against this commit, not against the paper.
- Separate processes do not by themselves settle the GPL question. Licensing advice is required before any integrated product is distributed.
- Machine-readable record: `prototypes/results/cadence_provenance.json`.
