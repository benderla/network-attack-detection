# Synthetic integration validation

This demo trains a trusted two-feature model on synthetic benign flows, scores separate held-out flows through the FastAPI test client, and passes score CSVs to the monitoring CLI. It measures classification against synthetic labels and checks for drift.

## Run

Use Python 3.12. Install `requirements.txt` in one virtual environment. Check out [ML Model Monitoring](https://github.com/benderla/ml-model-monitoring) at `4fc084594118cb94547ffc10bc613661ba8f6ac1` and install its `requirements-ci.txt` in a second virtual environment.

```bash
python -m scripts.run_validation_demo --monitoring-repo /path/to/monitoring --monitor-python /path/to/monitor-venv/bin/python --output validation-report.json
```

CI performs these steps and saves the JSON report as an artifact. The report includes confusion counts, precision, recall, false-positive rate, drift output, revisions and test-client p95 timing. A score below the fifth-percentile threshold from a separate benign calibration set is flagged. Undefined rates are null.

## Limits

The default zero threshold produced too many false positives in the first CI run. Calibration uses separate data and keeps the evaluation gates unchanged.

The data is generated with a fixed seed. The CI gate expects drift, recall of at least 0.8 and a false-positive rate no higher than 0.25 for this synthetic scenario. These are demonstration checks. Test-client timing includes local request overhead and does not measure deployed latency. Real performance requires representative held-out labels, a deployed load test and an approved monitoring policy. No production data or service is used.
