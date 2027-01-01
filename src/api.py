import logging
import os
from contextlib import asynccontextmanager

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query

from src.model_store import FEATURES, load_trusted_model

logger = logging.getLogger(__name__)
FLOAT32_MAX = float(np.finfo(np.float32).max)


@asynccontextmanager
async def lifespan(app):
    app.state.model = None
    path = os.environ.get("NETWORK_MODEL_PATH", "models/network-model.joblib")
    try:
        app.state.model = load_trusted_model(path)
    except Exception as exc:
        # A missing or invalid artifact must never make readiness succeed.
        logger.warning("Model unavailable at startup (%s)", type(exc).__name__)
    yield
    app.state.model = None


app = FastAPI(lifespan=lifespan)
app.state.model = None


@app.get("/")
def root():
    return {"service": "network anomaly detection API"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    if app.state.model is None:
        raise HTTPException(status_code=503, detail="Model unavailable")
    return {"status": "ready"}


@app.post("/predict")
def predict(
    duration: float = Query(..., ge=0, le=FLOAT32_MAX, allow_inf_nan=False),
    packet_rate: float = Query(..., ge=0, le=FLOAT32_MAX, allow_inf_nan=False),
):
    if app.state.model is None:
        raise HTTPException(status_code=503, detail="Model unavailable")
    inputs = pd.DataFrame([[duration, packet_rate]], columns=list(FEATURES))
    score = app.state.model.decision_function(inputs)[0]
    return {"anomaly_score": float(score)}
