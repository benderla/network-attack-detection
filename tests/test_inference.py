import math
import os
import subprocess
import sys

import joblib
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.api import app


@pytest.fixture(scope="module")
def model_path(tmp_path_factory):
    directory = tmp_path_factory.mktemp("model")
    data = directory / "training.csv"
    output = directory / "model.joblib"
    pd.DataFrame({
        "Flow Duration": range(10, 110),
        "Flow Packets/s": range(20, 120),
    }).to_csv(data, index=False)
    subprocess.run(
        [sys.executable, "-m", "src.train_api_model", "--data", str(data),
         "--output", str(output)],
        check=True,
    )
    return output


def test_liveness_and_readiness_without_model(monkeypatch, tmp_path):
    monkeypatch.setenv("NETWORK_MODEL_PATH", str(tmp_path / "missing.joblib"))
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/ready").status_code == 503
        assert client.post("/predict", params={"duration": 15, "packet_rate": 25}).status_code == 503


def test_serves_loaded_model_without_training_on_request(monkeypatch, model_path, tmp_path):
    model = tmp_path / "model.joblib"
    model.write_bytes(model_path.read_bytes())
    monkeypatch.setenv("NETWORK_MODEL_PATH", str(model))
    with TestClient(app) as client:
        assert client.get("/ready").status_code == 200
        model.unlink()
        central = client.post("/predict", params={"duration": 60, "packet_rate": 70})
        unusual = client.post("/predict", params={"duration": 10000, "packet_rate": 10000})
        assert central.status_code == unusual.status_code == 200
        assert math.isfinite(central.json()["anomaly_score"])
        assert unusual.json()["anomaly_score"] < central.json()["anomaly_score"]


def test_incompatible_artifact_is_not_ready(monkeypatch, tmp_path):
    model = tmp_path / "bad.joblib"
    joblib.dump({"schema_version": 1, "features": ["wrong"], "model": None}, model)
    monkeypatch.setenv("NETWORK_MODEL_PATH", str(model))
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503
        assert client.post("/predict", params={"duration": 1, "packet_rate": 2}).status_code == 503


@pytest.mark.parametrize("duration,packet_rate", [(-1, 2), (1, -2), ("nan", 2), (1, "inf"), ("1e300", 2)])
def test_invalid_prediction_inputs_are_rejected(monkeypatch, tmp_path, duration, packet_rate):
    monkeypatch.setenv("NETWORK_MODEL_PATH", str(tmp_path / "missing.joblib"))
    with TestClient(app) as client:
        assert client.post("/predict", params={"duration": duration, "packet_rate": packet_rate}).status_code == 422


def test_training_rejects_invalid_rows_and_preserves_existing_output(tmp_path):
    from src.train_api_model import train_and_save

    data = tmp_path / "invalid.csv"
    output = tmp_path / "model.joblib"
    pd.DataFrame({"Flow Duration": [1, -1], "Flow Packets/s": [2, 3]}).to_csv(data, index=False)
    with pytest.raises(ValueError):
        train_and_save(data, output)
    assert not output.exists()
    data.write_text("Flow Duration,Flow Packets/s\n1,2\n3,4\n")
    output.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        train_and_save(data, output)
    assert output.read_bytes() == b"existing"


def test_failed_model_write_does_not_publish_partial_artifact(tmp_path, monkeypatch):
    from src.train_api_model import train_and_save

    data = tmp_path / "training.csv"
    output = tmp_path / "model.joblib"
    data.write_text("Flow Duration,Flow Packets/s\n1,2\n3,4\n")

    def fail_dump(bundle, target):
        target.write(b"partial")
        raise OSError("disk failure")

    monkeypatch.setattr(joblib, "dump", fail_dump)
    with pytest.raises(OSError):
        train_and_save(data, output)
    assert not output.exists()
