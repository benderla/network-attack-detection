"""Evaluate a trusted model on separately labeled, user-provided flow data."""
import argparse
import csv
import io
import hashlib
import json
import math
import tempfile
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.validation_metrics import classification_metrics
from src.model_store import FEATURES, load_trusted_bundle


@contextmanager
def snapshot(path):
    """Hash the same bytes that will be read, even if the source is replaced."""
    digest = hashlib.sha256()
    with open(path, "rb") as source, tempfile.TemporaryFile() as copy:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
            copy.write(chunk)
        copy.seek(0)
        yield copy, digest.hexdigest()


def evaluate(model_path, data_path, positive_label, threshold):
    if not positive_label or positive_label == "BENIGN" or not math.isfinite(threshold):
        raise ValueError("Provide a distinct positive label and a finite threshold")
    with snapshot(model_path) as (model_file, model_hash):
        bundle = load_trusted_bundle(model_file)
    with snapshot(data_path) as (data_file, data_hash):
        training_hash = bundle.get("training_sha256")
        if not isinstance(training_hash, str) or len(training_hash) != 64:
            raise ValueError("Model must record its training SHA-256")
        if data_hash == training_hash:
            raise ValueError("Evaluation data is identical to the training file")
        # Pandas renames duplicate headers, so check the original header first.
        header = next(csv.reader(io.StringIO(data_file.readline().decode("utf-8-sig"))), [])
        header = [name.strip() for name in header]
        if len(header) != len(set(header)):
            raise ValueError("CSV must contain unique column names")
        data_file.seek(0)
        frame = pd.read_csv(data_file)
    frame.columns = frame.columns.str.strip()
    if not frame.columns.is_unique or not set((*FEATURES, "Label")).issubset(frame.columns):
        raise ValueError("CSV must contain unique feature and Label columns")
    if set(frame["Label"].unique()) != {"BENIGN", positive_label}:
        raise ValueError("Evaluation requires both BENIGN and the specified positive label only")
    features = frame.loc[:, list(FEATURES)].apply(pd.to_numeric, errors="raise")
    values = features.to_numpy(dtype=float)
    if (not np.isfinite(values).all() or (values < 0).any()
            or (values > np.finfo(np.float32).max).any()):
        raise ValueError("Features must be finite, nonnegative and within float32 range")
    scores = bundle["model"].decision_function(features)
    rows = zip((frame["Label"] == positive_label).astype(int), scores)
    metrics = classification_metrics(rows, threshold)
    return {
        "schema_version": 1,
        "scope": "user-provided holdout; independence not verified",
        "model_sha256": model_hash,
        "data_sha256": data_hash,
        "training_sha256": training_hash,
        "positive_label": positive_label,
        "threshold": threshold,
        "flag_rule": "anomaly_score < threshold",
        "rows": len(frame),
        "classification": metrics,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trusted-model", type=Path, required=True,
                        help="Trusted joblib artifact only; loading untrusted files can execute code")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--positive-label", required=True)
    parser.add_argument("--threshold", type=float, required=True,
                        help="Threshold selected on separate calibration data")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = evaluate(args.trusted_model, args.data, args.positive_label, args.threshold)
        with args.output.open("x", encoding="utf-8") as target:
            json.dump(report, target, indent=2, allow_nan=False)
            target.write("\n")
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
