# Synthetic integration validation

This demo trains a trusted two-feature model on synthetic benign flows, scores separate held-out flows through the FastAPI test client, and passes score CSVs to the monitoring CLI. It measures classification against synthetic labels and checks for drift.

## Run

Use Python 3.12. Install `requirements.txt` in one virtual environment. Check out [ML Model Monitoring](https://github.com/benderla/ml-model-monitoring) at `49aa584308afa005b03b269a10642ed203f6adbe` and install its `requirements-ci.txt` in a second virtual environment.

```bash
python -m scripts.run_validation_demo --monitoring-repo /path/to/monitoring --monitor-python /path/to/monitor-venv/bin/python --output validation-report.json
```

CI performs these steps and saves the JSON report as an artifact. The report includes confusion counts, precision, recall, false-positive rate, drift output, revisions and test-client p95 timing. A score below the fifth-percentile threshold from a separate benign calibration set is flagged. Undefined rates are null.

## Limits

The default zero threshold produced too many false positives in the first CI run. Calibration uses separate data and keeps the evaluation gates unchanged.

The data is generated with a fixed seed. The CI gate expects drift, recall of at least 0.8 and a false-positive rate no higher than 0.25 for this synthetic scenario. These are demonstration checks. Test-client timing includes local request overhead and does not measure deployed latency. Real performance requires representative held-out labels, a deployed load test and an approved monitoring policy. No production data or service is used.

## Holdout evaluation

For a trusted model produced by `src.train_api_model`, supply a separately
collected labeled CSV with `Flow Duration`, `Flow Packets/s` and `Label`.
The label must be BENIGN or the single positive label you specify. Select
the threshold on separate calibration data before evaluation.

```bash
python -m scripts.evaluate_holdout --trusted-model /path/to/trusted.joblib --data /path/to/holdout.csv --positive-label ATTACK --threshold -0.1 --output holdout-report.json
```

The threshold above is an example only. The tool rejects an exact copy of
the training file and records hashes. Different files can still contain
overlapping rows or time periods. Verify the split and label quality
independently. The report contains aggregate counts and rates, and undefined
rates are null. Output is created without overwriting an existing file.
Only load trusted joblib files. Loading one can execute code.

The API returns a raw score. A production alert threshold and response
policy still require approval from the operating team. Historical scripts
and notebook outputs are exploratory. Their in-sample scores do not
establish holdout performance. The synthetic integration requires
[monitoring PR 12](https://github.com/benderla/ml-model-monitoring/pull/12)
to land first. The workflow pins the merged main commit.
