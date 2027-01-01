import math


def calibrate_threshold(scores, fraction=0.05):
    values = sorted(scores)
    if len(values) < 20 or not 0 < fraction < 1 or not all(map(math.isfinite, values)):
        raise ValueError("Expected at least 20 finite calibration scores and a valid fraction")
    return values[math.floor(fraction * len(values))]


def classification_metrics(rows, threshold=0.0):
    if not math.isfinite(threshold):
        raise ValueError("Expected a finite threshold")
    counts = dict(tp=0, fp=0, tn=0, fn=0)
    for label, score in rows:
        if label not in (0, 1) or not math.isfinite(score):
            raise ValueError("Expected binary labels and finite scores")
        flagged = score < threshold
        key = ("tp" if flagged else "fn") if label else ("fp" if flagged else "tn")
        counts[key] += 1

    def rate(numerator, denominator):
        return numerator / denominator if denominator else None

    return {
        "counts": counts,
        "precision": rate(counts["tp"], counts["tp"] + counts["fp"]),
        "recall": rate(counts["tp"], counts["tp"] + counts["fn"]),
        "false_positive_rate": rate(counts["fp"], counts["fp"] + counts["tn"]),
    }
