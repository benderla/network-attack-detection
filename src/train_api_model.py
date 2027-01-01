import argparse
import os
import tempfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import IsolationForest

from src.data_snapshot import snapshot, validate_csv_header
from src.model_store import FEATURES, SCHEMA_VERSION


def train_and_save(data_path, output_path):
    with snapshot(data_path) as (data_file, data_hash):
        validate_csv_header(data_file)
        data = pd.read_csv(data_file)
    data.columns = data.columns.str.strip()
    if "Label" in data:
        data = data.loc[data["Label"] == "BENIGN"]
    if not set(FEATURES).issubset(data.columns):
        raise ValueError("Training CSV is missing required feature columns")
    features = data.loc[:, list(FEATURES)].apply(pd.to_numeric, errors="raise")
    values = features.to_numpy(dtype=float)
    if len(features) < 2 or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Training features must contain at least two finite nonnegative rows")
    if (values > np.finfo(np.float32).max).any():
        raise ValueError("Training features exceed the supported range")
    model = IsolationForest(random_state=42).fit(features)
    bundle = {
        "schema_version": SCHEMA_VERSION,
        "features": list(FEATURES),
        "sklearn_version": sklearn.__version__,
        "training_sha256": data_hash,
        "training_rows": len(features),
        "model": model,
    }
    output = Path(output_path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix=".model-", delete=False) as target:
            temporary = Path(target.name)
            joblib.dump(bundle, target)
        # A hard link publishes the complete file without overwriting an existing one.
        os.link(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        train_and_save(args.data, args.output)
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
