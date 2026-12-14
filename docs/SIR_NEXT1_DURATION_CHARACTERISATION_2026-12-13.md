# NEXT-1 duration characterisation (measured)

THIS IS ENGINEERING EVIDENCE. IT IS NOT SCIENTIFIC EVIDENCE AND IT AUTHORISES
NO NEXT-1 UNIT. The source of every number is named.

## 1. The measured real-substrate serial baseline

The existing 240-run real set supplies per-cell-condition telemetry. Each
figure below is the mean over the runs already recorded.

| Condition | n runs | wall h (mean) | wall h (sd) | CPU h (mean) |
|---|---:|---:|---:|---:|
| `C0` | 24 | 1.900 | 0.671 | 1.399 |
| `C1` | 24 | 1.918 | 0.680 | 1.398 |
| `C2` | 24 | 4.312 | 1.590 | 3.227 |
| `C3` | 24 | 4.250 | 1.565 | 3.197 |
| `C3__ideal_drive` | 24 | 0.432 | 0.194 | 0.399 |
| `C3__misaligned_drive` | 24 | 0.358 | 0.167 | 0.330 |
| `C3__pristine_restore` | 24 | 1.937 | 0.181 | 1.883 |
| `C3__random_channel` | 24 | 0.451 | 0.205 | 0.408 |
| `C3__shuffled_response` | 24 | 0.367 | 0.215 | 0.343 |
| `C3__stateless_substrate` | 24 | 0.416 | 0.189 | 0.380 |

## 2. The measured orchestration scaling

This is a tiny double-driver rehearsal, used to measure how the orchestration
scales, not to substitute for the real path.

| Workers | n units | units/h | mean run wall s | distinct worker pids |
|---:|---:|---:|---:|---:|
| 1 | 2 | 988.20 | 3.178 | 1 |
| 2 | 4 | 2397.09 | 2.500 | 2 |
| 4 | 8 | 3799.10 | 3.204 | 4 |

## 3. The 336-unit forecast

The serial figure is built from the measured per-condition times above. The
missing conditions use the closest measured analog, explicitly declared in the
machine-readable report.

- Serial wall: **27.87 days**
- Serial CPU: **21.62 CPU-days**
- Measured 4-worker efficiency: **0.961**
- Projected 4-worker wall: **7.25 days**

The report and the full evidence file live at:
`results/sir_next1_duration_characterisation/sir_next1_duration_characterisation.json`.
