# Network Attack Detection

This project explores network-flow anomaly detection with Isolation Forest.
It includes research notebooks, training scripts and a two-feature FastAPI
serving example. An anomaly score is a signal for review, not a confirmed attack.

## Run the API

Use Python 3.12. Install the pinned runtime dependencies with
`python -m pip install -r requirements-api.txt`.

Create a model from a trusted CSV with `Flow Duration` and `Flow Packets/s`
columns. If a `Label` column is present, only `BENIGN` rows are used.

```bash
mkdir -p models
python -m src.train_api_model --data /path/to/trusted.csv --output models/network-model.joblib
NETWORK_MODEL_PATH=models/network-model.joblib uvicorn src.api:app
```

The output cannot overwrite an existing file. The API loads the model at
startup. Restart the service to load a replacement. Only load trusted
joblib files. Deserializing an untrusted file can execute code.

- `GET /health` checks process liveness.
- `GET /ready` returns 503 until a compatible model is loaded.
- `POST /predict?duration=15&packet_rate=25` returns an anomaly score.

For Docker Compose, point `NETWORK_MODEL_FILE` to the absolute path of the
trusted artifact. The file is mounted read-only.

```bash
NETWORK_MODEL_FILE="$PWD/models/network-model.joblib" docker compose up --build
```

## Verify

Install `requirements-ci.txt` and run `python -m pytest -q`. Tests create
synthetic models. CI also builds the container. No real dataset is included.

## Research and limits

The notebooks and scripts contain separate experiments. Historical results in
the model card describe a broader feature set. They have not been verified
for the two-feature serving model. Evaluate the exact artifact on held-out
labeled data before making performance claims.

The training artifact records its feature schema, scikit-learn version and
training-file hash. It does not establish production performance.


### Dependency environments

The default `requirements.txt` uses the pinned CI lock and excludes Pillow and notebook tools. For the network API, use `requirements-api.txt` for the smaller runtime environment.

Research and plotting dependencies are optional. Install `requirements-research.in` in a separate virtual environment when working with notebooks. These tools may install Pillow. Avoid processing untrusted images in that environment until the upstream advisory is resolved. See [the advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) and issue #8.

## Integration validation

Run the [synthetic scoring and monitoring demo](docs/synthetic-integration-validation.md) to produce a JSON report with labeled metrics and drift results. CI verifies the demo. Its results do not establish production performance.
