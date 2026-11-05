#!/usr/bin/env bash
# Launch the full protocol-v2 ablation, sharded across processes.
#
# Each arm is split into two disjoint seed ranges so the 8 arms can be
# run in parallel on the 12-core host. The protocol is IDENTICAL for every
# shard - only the seed range differs - and the merger deduplicates by
# seed.
#
# 12 seeds per arm (42..53), 3 restarts per seed. The two cheap ALS arms
# run unsharded (one job each); the six expensive adapter arms are split
# into two disjoint seed ranges each, so the wall clock is set by HALF an
# arm rather than a whole one.
#
# 14 jobs on 12 cores. Measured: running 16 jobs on this host dropped the
# effective parallelism to about 4x - the adapter's per-call Python
# overhead contends badly - so oversubscribing is actively
# counterproductive. The merger deduplicates by seed, so the shards
# combine cleanly.
#
# Protocol: 100 samples, 60 epochs, training minibatch 8, delay 30,
# Icarus leak 0.995, 3 restarts per seed. Identical for every shard.

set -u
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="/c/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python"
LOG="${TMPDIR:-/tmp}"
mkdir -p "$LOG"

COMMON="--samples 100 --epochs 60 --train-batch 8 --delay 30 \
        --icarus-leak 0.995 --restarts 3"

launch () {   # arm  outfile  start  n
    local arm="$1" out="$2" start="$3" n="$4"
    OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 "$PY" -u \
        prototypes/ablation_als_icarus_integration.py \
        --arms "$arm" --seed-start "$start" --seeds "$n" \
        $COMMON --out "$out" \
        > "$LOG/$out.log" 2>&1 &
    echo "launched $arm seeds $start..$((start + n - 1)) -> $out"
}

# 12 seeds per arm (42..53), 3 restarts each. The two cheap ALS arms run
# unsharded (one job each); the six expensive adapter arms are split into
# two disjoint seed ranges each, so the wall clock is set by half an arm
# rather than a whole one.
#
# 14 jobs on 12 cores: measured, running 16 jobs on this host dropped the
# effective parallelism to ~4x (the adapter's per-call Python overhead
# contends badly), so oversubscribing is actively counterproductive.
launch als_alone,icarus_alone ablation_solo_a.json        42 12
launch als_alone_longmemory       ablation_longmem_a.json  42 12
launch forward_only               ablation_forward_a.json  42 6
launch forward_only               ablation_forward_b.json  48 6
launch reverse_only               ablation_reverse_a.json  42 6
launch reverse_only               ablation_reverse_b.json  48 6
launch bidirectional              ablation_bidirectional_a.json 42 6
launch bidirectional              ablation_bidirectional_b.json 48 6
launch bidirectional_consolidation ablation_consol_a.json 42 6
launch bidirectional_consolidation ablation_consol_b.json 48 6
launch reverse_only_lowleak       ablation_lowleak_a.json  42 6
launch reverse_only_lowleak       ablation_lowleak_b.json  48 6
launch reverse_only_notrace       ablation_notrace_a.json  42 6
launch reverse_only_notrace       ablation_notrace_b.json  48 6

echo ""
echo "14 shards launched; waiting..."
wait
echo "ALL SHARDS COMPLETE"
