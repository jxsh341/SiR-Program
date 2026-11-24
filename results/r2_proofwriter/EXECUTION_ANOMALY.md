# Post-production console-reporting anomaly

After all 120 production units had been processed and every production/control artefact in
this directory had been written, `scripts/r2_execute.py` failed at its final console
`print(json.dumps(...))` because the returned `answers_path` was a `WindowsPath`:

```
TypeError: Object of type WindowsPath is not JSON serializable
```

This occurred at the wrapper's final summary statement, after `answers_frozen.json`,
`units.jsonl`, provenance records and their digests already existed. It did not affect any
unit, answer, failure category or measurement. Production was **not rerun**. The frozen
answers were verified and the separate evaluation process then completed normally.

The wrapper remains unchanged because its hash is bound by the execution authorization and
no code may be changed after the first answer. This note preserves the anomaly rather than
silently hiding it or retrofitting the wrapper mid-experiment.
