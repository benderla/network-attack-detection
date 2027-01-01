"""Run a synthetic scoring and monitoring integration check."""
import argparse
import csv
import json
import math
import os
import random
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts.validation_metrics import calibrate_threshold, classification_metrics


def write_csv(path, fields, rows):
    with path.open("w", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(fields)
        writer.writerows(rows)


def revision(path):
    result = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        capture_output=True, text=True, check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def run_demo(monitoring_repo, monitor_python):
    from fastapi.testclient import TestClient
    from src.api import app
    from src.train_api_model import train_and_save

    rng = random.Random(42)

    def normal():
        return (max(1, rng.gauss(1000, 80)), max(1, rng.gauss(20, 2)))

    training = [(*normal(), "BENIGN") for _ in range(300)]
    calibration = [(*normal(), 0) for _ in range(200)]
    baseline = [(*normal(), 0) for _ in range(120)]
    current = [(*normal(), 0) for _ in range(80)]
    current += [(1000000 + i * 1000, 1000 + i, 1) for i in range(20)]
    rng.shuffle(current)

    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        write_csv(tmp / "training.csv", ["Flow Duration", "Flow Packets/s", "Label"], training)
        train_and_save(tmp / "training.csv", tmp / "model.joblib")
        timings = []
        with patch.dict(os.environ, {"NETWORK_MODEL_PATH": str(tmp / "model.joblib")}):
            with TestClient(app) as client:
                client.get("/ready").raise_for_status()

                def score(rows):
                    scored = []
                    for duration, rate, label in rows:
                        start = time.perf_counter()
                        response = client.post("/predict", params={"duration": duration, "packet_rate": rate})
                        timings.append((time.perf_counter() - start) * 1000)
                        response.raise_for_status()
                        value = response.json()["anomaly_score"]
                        if not math.isfinite(value):
                            raise ValueError("Non-finite API score")
                        scored.append((label, value))
                    return scored

                calibration_scores = score(calibration)
                threshold = calibrate_threshold([v for _, v in calibration_scores])
                baseline_scores = score(baseline)
                current_scores = score(current)

        write_csv(tmp / "baseline.csv", ["prediction"], [(v,) for _, v in baseline_scores])
        write_csv(tmp / "current.csv", ["prediction"], [(v,) for _, v in current_scores])
        monitor = subprocess.run(
            [os.path.abspath(monitor_python), "monitor.py",
             "--baseline", str(tmp / "baseline.csv"), "--input", str(tmp / "current.csv"),
             "--format", "json"],
            cwd=monitoring_repo, capture_output=True, text=True, check=True,
        )
        monitor_result = json.loads(monitor.stdout)
        if (monitor_result.get("schema_version") != 1
                or not isinstance(monitor_result.get("drift_detected"), bool)):
            raise ValueError("Unsupported monitoring JSON contract")
        drift = monitor_result["drift_detected"]

    metrics = classification_metrics(current_scores, threshold)
    timings.sort()
    report = {
        "scope": "synthetic integration only",
        "seed": 42,
        "network_commit": revision(Path(__file__).resolve().parents[1]),
        "monitoring_commit": revision(monitoring_repo),
        "training_rows": len(training),
        "baseline_rows": len(baseline),
        "evaluation_rows": len(current),
        "calibration_rows": len(calibration),
        "threshold": threshold,
        "flag_rule": "anomaly_score < calibrated threshold",
        "classification": metrics,
        "drift_detected": drift,
        "monitor_result": monitor_result,
        "testclient_p95_ms": round(timings[math.ceil(0.95 * len(timings)) - 1], 3),
    }
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--monitoring-repo", type=Path, required=True)
    parser.add_argument("--monitor-python", default=sys.executable)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run_demo(args.monitoring_repo.resolve(), args.monitor_python)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    metrics = report["classification"]
    if (not report["drift_detected"] or metrics["recall"] is None
            or metrics["recall"] < 0.8 or metrics["false_positive_rate"] is None
            or metrics["false_positive_rate"] > 0.25):
        raise SystemExit("Synthetic integration gate failed")


if __name__ == "__main__":
    main()
