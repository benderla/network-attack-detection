import csv
import tempfile
import unittest
from pathlib import Path

from scripts.evaluate_holdout import evaluate
from src.train_api_model import train_and_save


class HoldoutTests(unittest.TestCase):
    def test_holdout_requires_distinct_labeled_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def write(name, rows):
                path = root / name
                with path.open("w", newline="") as target:
                    writer = csv.writer(target)
                    writer.writerow(["Flow Duration", "Flow Packets/s", "Label"])
                    writer.writerows(rows)
                return path

            training = write("train.csv", [(100 + i, 10 + i, "BENIGN") for i in range(40)])
            model = root / "model.joblib"
            train_and_save(training, model)
            with self.assertRaisesRegex(ValueError, "identical"):
                evaluate(model, training, "ATTACK", 0.0)
            holdout = write("holdout.csv", [(110, 12, "BENIGN"), (90000, 9000, "ATTACK")])
            report = evaluate(model, holdout, "ATTACK", 0.0)
            self.assertEqual(report["rows"], 2)
            self.assertEqual(sum(report["classification"]["counts"].values()), 2)
            self.assertNotEqual(report["data_sha256"], report["training_sha256"])
            with self.assertRaisesRegex(ValueError, "finite threshold"):
                evaluate(model, holdout, "ATTACK", float("nan"))
            with self.assertRaisesRegex(ValueError, "both BENIGN"):
                evaluate(model, holdout, "OTHER", 0.0)

    def test_invalid_features_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            training = root / "train.csv"
            training.write_text("Flow Duration,Flow Packets/s,Label\n1,2,BENIGN\n2,3,BENIGN\n")
            model = root / "model.joblib"
            train_and_save(training, model)
            holdout = root / "holdout.csv"
            holdout.write_text("Flow Duration,Flow Packets/s,Label\n1,2,BENIGN\ninf,3,ATTACK\n")
            with self.assertRaisesRegex(ValueError, "finite"):
                evaluate(model, holdout, "ATTACK", 0.0)

    def test_duplicate_headers_are_rejected_before_pandas_renames_them(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            training = root / "train.csv"
            training.write_text("Flow Duration,Flow Packets/s,Label\n1,2,BENIGN\n2,3,BENIGN\n")
            model = root / "model.joblib"
            train_and_save(training, model)
            holdout = root / "holdout.csv"
            holdout.write_text("Flow Duration,Flow Duration,Flow Packets/s,Label\n1,2,3,BENIGN\n4,5,6,ATTACK\n")
            with self.assertRaisesRegex(ValueError, "unique column"):
                evaluate(model, holdout, "ATTACK", 0.0)

    def test_training_hash_matches_bytes_used_for_fit(self):
        import hashlib
        from unittest.mock import patch
        import joblib
        import pandas as pd
        from sklearn.ensemble import IsolationForest

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            training = root / "train.csv"
            original = b"Flow Duration,Flow Packets/s,Label\n1,2,BENIGN\n2,3,BENIGN\n"
            training.write_bytes(original)
            model = root / "model.joblib"
            read_csv = pd.read_csv
            fit = IsolationForest.fit
            fitted_rows = []

            def record_fit(model, features, *args, **kwargs):
                fitted_rows.extend(features.to_numpy().tolist())
                return fit(model, features, *args, **kwargs)

            def replace_after_read(source, *args, **kwargs):
                frame = read_csv(source, *args, **kwargs)
                training.write_text("Flow Duration,Flow Packets/s,Label\n9,9,BENIGN\n")
                return frame

            with patch("src.train_api_model.pd.read_csv", side_effect=replace_after_read):
                with patch.object(IsolationForest, "fit", new=record_fit):
                    train_and_save(training, model)
            self.assertEqual(fitted_rows, [[1, 2], [2, 3]])
            self.assertEqual(joblib.load(model)["training_sha256"], hashlib.sha256(original).hexdigest())

    def test_training_rejects_duplicate_headers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            training = root / "train.csv"
            for header in (
                "Flow Duration,Flow Duration,Flow Packets/s,Label",
                "Flow Duration, Flow Duration,Flow Packets/s,Label",
                "Flow Duration,Flow Packets/s,Label, Label",
            ):
                with self.subTest(header=header):
                    training.write_text(header + "\n1,9,2,BENIGN\n2,8,3,BENIGN\n")
                    with self.assertRaisesRegex(ValueError, "unique column"):
                        train_and_save(training, root / "model.joblib")

    def test_training_uses_only_benign_labeled_rows(self):
        from unittest.mock import patch
        from sklearn.ensemble import IsolationForest

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            training = root / "train.csv"
            training.write_text("Flow Duration,Flow Packets/s,Label\n1,2,BENIGN\n2,3,BENIGN\n900,800,ATTACK\n")
            fit = IsolationForest.fit
            fitted_rows = []

            def record_fit(model, features, *args, **kwargs):
                fitted_rows.extend(features.to_numpy().tolist())
                return fit(model, features, *args, **kwargs)

            with patch.object(IsolationForest, "fit", new=record_fit):
                train_and_save(training, root / "model.joblib")
            self.assertEqual(fitted_rows, [[1, 2], [2, 3]])
