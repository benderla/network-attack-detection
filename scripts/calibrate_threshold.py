"""Propose a threshold using a separate benign calibration CSV."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.validation_metrics import calibrate_threshold
from src.data_snapshot import snapshot, validate_csv_header
from src.model_store import FEATURES, load_trusted_bundle


def calibrate(model_path, data_path, target_fpr):
    if not math.isfinite(target_fpr) or not 0 < target_fpr < 1:
        raise ValueError("Target FPR must be between zero and one")
    with snapshot(model_path) as (model_file, model_hash):
        bundle = load_trusted_bundle(model_file)
    training_hash = bundle.get("training_sha256")
    if not isinstance(training_hash, str) or len(training_hash) != 64:
        raise ValueError("Model must record its training SHA-256")
    with snapshot(data_path) as (data_file, data_hash):
        if data_hash == training_hash:
            raise ValueError("Calibration data is identical to training data")
        validate_csv_header(data_file)
        frame = pd.read_csv(data_file)
    frame.columns = frame.columns.str.strip()
    if not set((*FEATURES, "Label")).issubset(frame.columns):
        raise ValueError("Calibration CSV must contain features and Label")
    if set(frame["Label"].unique()) != {"BENIGN"}:
        raise ValueError("Calibration requires BENIGN rows only")
    features = frame.loc[:, list(FEATURES)].apply(pd.to_numeric, errors="raise")
    values = features.to_numpy(dtype=float)
    if (not np.isfinite(values).all() or (values < 0).any()
            or (values > np.finfo(np.float32).max).any()):
        raise ValueError("Features must be finite, nonnegative and within float32 range")
    scores = bundle["model"].decision_function(features)
    threshold = calibrate_threshold(scores, target_fpr)
    return {
        "schema_version": 1,
        "scope": "candidate only; approval required",
        "model_sha256": model_hash,
        "training_sha256": training_hash,
        "data_sha256": data_hash,
        "calibration_rows": len(scores),
        "target_fpr": target_fpr,
        "candidate_threshold": threshold,
        "observed_calibration_fpr": float(np.mean(scores < threshold)),
        "flag_rule": "anomaly_score < threshold",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trusted-model", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--target-fpr", type=float, required=True,
                        help="Proposed false-positive fraction, chosen by the operator")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = calibrate(args.trusted_model, args.data, args.target_fpr)
        with args.output.open("x", encoding="utf-8") as target:
            json.dump(report, target, indent=2, allow_nan=False)
            target.write("\n")
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
