### Synthetic graphs (Stage 7-C re-run, 30 nodes)

| Capacity | Legacy best-epoch | Legacy final | **Held-out test (95% CI)** | Per-seed range | Verdict |
|---|---|---|---|---|---|
| Memory | 0.8125 | 0.1875 | **0.5350 ± 0.0416** | [0.500, 0.575] | ⚠️ above chance, CI touches chance |
| Perception | 1.0000 | 1.0000 | **0.9700 ± 0.0322** | [0.938, 1.000] | ✅ holds up |
| Reasoning (delay 5) | 0.8750 | 0.5000 | **0.7200 ± 0.3176** | [0.525, 1.000] | ⚠️ above chance, CI touches chance |
| Adaptation phase A | 0.6154 | 0.6250 | **0.5250 ± 0.0219** | [0.500, 0.550] | ⚠️ marginal (CI excludes chance, barely) |
| Adaptation phase B | 0.6154 | 0.6250 | **0.5250 ± 0.0219** | [0.500, 0.550] | ⚠️ marginal (CI excludes chance, barely) |
| Adaptation retention | 0.6154 | 0.3750 | **0.4750 ± 0.0219** | [0.450, 0.500] | ❌ at/below chance |

### Real human connectome (Stage 9 re-run, 78 regions)

| Capacity | Legacy best-epoch | Legacy final | **Held-out test (95% CI)** | Per-seed range | Verdict |
|---|---|---|---|---|---|
| Memory | 0.6667 | 0.6667 | **0.5200 ± 0.0405** | [0.475, 0.550] | ⚠️ above chance, CI touches chance |
| Perception | 0.5417 | 0.4167 | **0.6250 ± 0.0611** | [0.588, 0.700] | ✅ holds up |
| Reasoning (delay 5) | 0.6667 | 0.6667 | **0.6200 ± 0.2647** | [0.500, 1.000] | ⚠️ above chance, CI touches chance |
| Adaptation phase A | 0.8000 | 0.6667 | **0.5100 ± 0.0278** | [0.500, 0.550] | ⚠️ above chance, CI touches chance |
| Adaptation phase B | 0.8000 | 0.6667 | **0.5100 ± 0.0354** | [0.475, 0.550] | ⚠️ above chance, CI touches chance |
| Adaptation retention | 0.8000 | 0.3333 | **0.4600 ± 0.0809** | [0.350, 0.500] | ❌ at/below chance |
