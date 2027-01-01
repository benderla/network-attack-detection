import os
from functools import lru_cache

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from sklearn.ensemble import IsolationForest

app = FastAPI()
FLOAT32_MAX = float(np.finfo(np.float32).max)


@lru_cache(maxsize=1)
def get_model():
    # Preserve the existing two-feature training behavior, but avoid loading
    # private training data when the module is imported.
    try:
        data = pd.read_csv(os.environ.get("NETWORK_TRAINING_DATA", "data/raw.csv"))
        data.columns = data.columns.str.strip()
        features = data[["Flow Duration", "Flow Packets/s"]]
        model = IsolationForest(random_state=42)
        model.fit(features)
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=503, detail="Training data unavailable or invalid") from exc
    return model


@app.get("/")
def root():
    return {"service": "network anomaly detection API"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict")
def predict(
    duration: float = Query(..., ge=0, le=FLOAT32_MAX, allow_inf_nan=False),
    packet_rate: float = Query(..., ge=0, le=FLOAT32_MAX, allow_inf_nan=False),
):
    inputs = pd.DataFrame(
        [[duration, packet_rate]],
        columns=["Flow Duration", "Flow Packets/s"],
    )
    score = get_model().decision_function(inputs)[0]
    return {"anomaly_score": float(score)}
