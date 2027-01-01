import math

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.api import app, get_model


@pytest.fixture(autouse=True)
def clear_model_cache():
    get_model.cache_clear()
    yield
    get_model.cache_clear()


def test_health_does_not_require_training_data(monkeypatch, tmp_path):
    monkeypatch.setenv("NETWORK_TRAINING_DATA", str(tmp_path / "missing.csv"))
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_prediction_uses_training_data(monkeypatch, tmp_path):
    path = tmp_path / "training.csv"
    pd.DataFrame({
        "Flow Duration": range(10, 30),
        "Flow Packets/s": range(20, 40),
    }).to_csv(path, index=False)
    monkeypatch.setenv("NETWORK_TRAINING_DATA", str(path))
    with TestClient(app) as client:
        response = client.post("/predict", params={"duration": 15, "packet_rate": 25})
    assert response.status_code == 200
    assert math.isfinite(response.json()["anomaly_score"])


def test_prediction_without_training_data_is_unavailable(monkeypatch, tmp_path):
    monkeypatch.setenv("NETWORK_TRAINING_DATA", str(tmp_path / "missing.csv"))
    with TestClient(app) as client:
        response = client.post("/predict", params={"duration": 15, "packet_rate": 25})
    assert response.status_code == 503


@pytest.mark.parametrize("duration,packet_rate", [(-1, 2), (1, -2), ("nan", 2), (1, "inf"), ("1e300", 2)])
def test_invalid_prediction_inputs_are_rejected(duration, packet_rate):
    with TestClient(app) as client:
        response = client.post("/predict", params={"duration": duration, "packet_rate": packet_rate})
    assert response.status_code == 422

def test_unusual_flow_scores_lower_than_central_flow(monkeypatch, tmp_path):
    path = tmp_path / "training.csv"
    pd.DataFrame({
        "Flow Duration": range(10, 110),
        "Flow Packets/s": range(20, 120),
    }).to_csv(path, index=False)
    monkeypatch.setenv("NETWORK_TRAINING_DATA", str(path))
    with TestClient(app) as client:
        central = client.post("/predict", params={"duration": 60, "packet_rate": 70})
        unusual = client.post("/predict", params={"duration": 10000, "packet_rate": 10000})
    assert central.status_code == unusual.status_code == 200
    assert unusual.json()["anomaly_score"] < central.json()["anomaly_score"]
