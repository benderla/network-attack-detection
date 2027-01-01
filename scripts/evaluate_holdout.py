"""Evaluate a trusted model on separately labeled, user-provided flow data."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.calibrate_threshold import calibrate
from scripts.validation_metrics import classification_metrics
from src.data_snapshot import snapshot, validate_csv_header
from src.model_store import FEATURES, load_trusted_bundle



def evaluate(model_path, data_path, positive_label, threshold, calibration_hash=None):
    if not positive_label or positive_label == "BENIGN" or not math.isfinite(threshold):
        raise ValueError("Provide a distinct positive label and a finite threshold")
    with snapshot(model_path) as (model_file, model_hash):
        bundle = load_trusted_bundle(model_file)
    with snapshot(data_path) as (data_file, data_hash):
        training_hash = bundle.get("training_sha256")
        if not isinstance(training_hash, str) or len(training_hash) != 64:
            raise ValueError("Model must record its training SHA-256")
        if calibration_hash and data_hash == calibration_hash:
            raise ValueError("Evaluation must be separate from calibration")
        if data_hash == training_hash:
            raise ValueError("Evaluation data is identical to the training file")
        validate_csv_header(data_file)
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
        "threshold_status": "manual; provenance unverified",
        "flag_rule": "anomaly_score < threshold",
        "rows": len(frame),
        "classification": metrics,
    }


def evaluate_with_calibration(model_path, data_path, positive_label, calibration, calibration_data):
    if (not isinstance(calibration, dict) or calibration.get("schema_version") != 1
            or calibration.get("scope") != "candidate only; approval required"):
        raise ValueError("Unsupported calibration report")
    verified = calibrate(model_path, calibration_data, calibration["target_fpr"])
    if calibration != verified:
        raise ValueError("Calibration report does not match the model or calibration data")
    result = evaluate(model_path, data_path, positive_label, calibration["candidate_threshold"],
                      calibration.get("data_sha256"))
    if (calibration.get("model_sha256") != result["model_sha256"]
            or calibration.get("training_sha256") != result["training_sha256"]):
        raise ValueError("Calibration report does not match the model")
    if not calibration.get("data_sha256") or calibration["data_sha256"] in (
            result["data_sha256"], result["training_sha256"]):
        raise ValueError("Evaluation must be separate from calibration and training")
    result["calibration_sha256"] = calibration["data_sha256"]
    result["threshold_status"] = "candidate; approval required"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trusted-model", type=Path, required=True,
                        help="Trusted joblib artifact only; loading untrusted files can execute code")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--positive-label", required=True)
    threshold = parser.add_mutually_exclusive_group(required=True)
    threshold.add_argument("--threshold", type=float,
                           help="Threshold selected on separate calibration data")
    threshold.add_argument("--calibration-report", type=Path,
                           help="Candidate report from scripts.calibrate_threshold")
    parser.add_argument("--calibration-data", type=Path, help="Original benign calibration CSV for verification")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if bool(args.calibration_report) != bool(args.calibration_data):
        parser.error("--calibration-report and --calibration-data must be used together")
    try:
        if args.calibration_report:
            calibration = json.loads(args.calibration_report.read_text(encoding="utf-8"))
            report = evaluate_with_calibration(args.trusted_model, args.data, args.positive_label, calibration, args.calibration_data)
        else:
            report = evaluate(args.trusted_model, args.data, args.positive_label, args.threshold)
        with args.output.open("x", encoding="utf-8") as target:
            json.dump(report, target, indent=2, allow_nan=False)
            target.write("\n")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
