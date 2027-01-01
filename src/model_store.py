import joblib
import sklearn
from sklearn.ensemble import IsolationForest
from sklearn.utils.validation import check_is_fitted

FEATURES = ("Flow Duration", "Flow Packets/s")
SCHEMA_VERSION = 1


def load_trusted_bundle(path):
    """Load only an artifact from a trusted source. Joblib uses pickle."""
    bundle = joblib.load(path)
    if not isinstance(bundle, dict) or bundle.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported model schema")
    if bundle.get("features") != list(FEATURES):
        raise ValueError("Unexpected model features")
    if bundle.get("sklearn_version") != sklearn.__version__:
        raise ValueError("Model and runtime scikit-learn versions differ")
    model = bundle.get("model")
    if not isinstance(model, IsolationForest):
        raise ValueError("Expected an IsolationForest")
    check_is_fitted(model)
    if list(getattr(model, "feature_names_in_", [])) != list(FEATURES):
        raise ValueError("Model feature names do not match")
    return bundle


def load_trusted_model(path):
    return load_trusted_bundle(path)["model"]
