import tempfile
import unittest
from pathlib import Path

from scripts.calibrate_threshold import calibrate
from scripts.evaluate_holdout import evaluate_with_calibration
from src.train_api_model import train_and_save


class CalibrationTests(unittest.TestCase):
    def test_candidate_is_separate_and_bound_to_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            header = "Flow Duration,Flow Packets/s,Label\n"
            training = root / "training.csv"
            training.write_text(header + "".join(f"{i},{i+1},BENIGN\n" for i in range(1, 41)))
            model = root / "model.joblib"
            train_and_save(training, model)
            calibration = root / "calibration.csv"
            calibration.write_text(header + "".join(f"{i},{i+1},BENIGN\n" for i in range(41, 81)))
            report = calibrate(model, calibration, 0.1)
            self.assertEqual(report["calibration_rows"], 40)
            self.assertEqual(report["scope"], "candidate only; approval required")
            self.assertNotEqual(report["data_sha256"], report["training_sha256"])
            holdout = root / "holdout.csv"
            holdout.write_text(header + "3,4,BENIGN\n900,900,ATTACK\n")
            result = evaluate_with_calibration(model, holdout, "ATTACK", report, calibration)
            self.assertEqual(result["threshold"], report["candidate_threshold"])
            edited = dict(report, candidate_threshold=report["candidate_threshold"] + 1)
            with self.assertRaises(ValueError):
                evaluate_with_calibration(model, holdout, "ATTACK", edited, calibration)
            altered = dict(report, model_sha256="0" * 64)
            with self.assertRaisesRegex(ValueError, "match the model"):
                evaluate_with_calibration(model, holdout, "ATTACK", altered, calibration)
            with self.assertRaisesRegex(ValueError, "calibration"):
                evaluate_with_calibration(model, calibration, "ATTACK", report, calibration)
            with self.assertRaisesRegex(ValueError, "training"):
                calibrate(model, training, 0.1)
            with self.assertRaisesRegex(ValueError, "(?i)target"):
                calibrate(model, calibration, 1.0)

    def test_rejects_mixed_calibration_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            header = "Flow Duration,Flow Packets/s,Label\n"
            training = root / "training.csv"
            training.write_text(header + "1,2,BENIGN\n2,3,BENIGN\n")
            model = root / "model.joblib"
            train_and_save(training, model)
            calibration = root / "calibration.csv"
            calibration.write_text(header + "5,6,ATTACK\n" + "".join(f"{i},{i+1},BENIGN\n" for i in range(20)))
            with self.assertRaisesRegex(ValueError, "BENIGN"):
                calibrate(model, calibration, 0.1)
