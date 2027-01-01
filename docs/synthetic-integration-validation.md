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

## Candidate threshold and decision record

Use three separately collected sets for training, benign calibration and
labeled evaluation. Have the data owner confirm the permitted use, collection
periods, label quality and lack of overlap. File hashes detect identical files,
not overlapping rows or time periods. Keep raw logs and model files outside
GitHub unless their owners explicitly approve sharing.

For a trusted model and a benign-only calibration CSV, the following proposes
a threshold at the requested empirical false-positive fraction. The value
below is illustrative and needs operator approval before use.

```bash
python -m scripts.calibrate_threshold --trusted-model /path/to/trusted.joblib --data /path/to/calibration.csv --target-fpr 0.05 --output candidate.json
python -m scripts.evaluate_holdout --trusted-model /path/to/trusted.joblib --data /path/to/holdout.csv --positive-label ATTACK --calibration-report candidate.json --calibration-data /path/to/calibration.csv --output holdout-report.json
```

Calibration reports the observed fraction below the threshold. Ties can
change that fraction. The holdout command recomputes the candidate from the supplied calibration
file, checks the report against the model and rejects an identical training
or calibration file. The manual `--threshold` path marks provenance as
unverified. Reports do not prove that the
samples are independent. The candidate is not a production approval.

Proposed decision owners are Data Engineering for provenance and split
review, ML for the candidate and holdout results, and Security for alert
costs and threshold approval. Confirm the actual people before a decision.
Record the approved artifact hash, data provenance, threshold, precision,
recall, false-positive rate, limits and reviewer decision in issue #13.
Treat missing labels or approval as open. Do not enable production alerts
from a candidate report alone.

## Public research benchmark

The [Canadian Institute for Cybersecurity CIC-IDS2017 page](https://www.unb.ca/cic/datasets/ids-2017.html)
describes labeled flow CSVs and a five-day test environment. It requests
citation of Sharafaldin, Lashkari and Ghorbani, *Toward Generating a New
Intrusion Detection Dataset and Intrusion Traffic Characterization* (2018).
This is a research benchmark. Its traffic and age limit its use as evidence
for the intended operating environment. No benchmark data was downloaded or
approved as a representative production holdout here.
