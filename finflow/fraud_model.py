"""Chronological train/validation/test, model comparison and risk scoring."""
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             f1_score, precision_score, recall_score,
                             roc_auc_score, precision_recall_curve)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from finflow.fraud_features import NUMERIC, CATEGORICAL, FEATURES

TARGET = "is_fraud"


def time_split(frame):
    frame = frame.sort_values(["event_time", "transaction_id"]).reset_index(drop=True)
    # Cut on distinct timestamps so equal-time events do not cross boundaries.
    times = frame.event_time.drop_duplicates().reset_index(drop=True)
    if len(times) < 10:
        raise ValueError("Insufficient event times for chronological splitting")
    cut1, cut2 = times.iloc[int(len(times)*0.60)], times.iloc[int(len(times)*0.80)]
    parts = (frame[frame.event_time < cut1],
             frame[(frame.event_time >= cut1) & (frame.event_time < cut2)],
             frame[frame.event_time >= cut2])
    if any(p[TARGET].nunique() != 2 for p in parts):
        raise ValueError("Every split must contain both classes; increase dataset size")
    return parts


def make_model(name, seed=42):
    prep = ColumnTransformer([
        ("numeric", StandardScaler(), NUMERIC),
        ("category", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
    ])
    if name == "Logistic Regression":
        clf = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=seed)
    elif name == "Random Forest":
        clf = RandomForestClassifier(n_estimators=120, max_depth=10, min_samples_leaf=8,
                                     class_weight="balanced", random_state=seed, n_jobs=2)
    else:
        raise ValueError(f"Unknown model: {name}")
    return Pipeline([("preprocessing", prep), ("classifier", clf)])


def choose_threshold(y, prob):
    """Choose the best F1 threshold on validation only (not the test set)."""
    precision, recall, thresholds = precision_recall_curve(y, prob)
    f1 = 2*precision[:-1]*recall[:-1] / np.maximum(precision[:-1]+recall[:-1], 1e-15)
    return float(thresholds[int(np.argmax(f1))])


def evaluate(y, prob, threshold):
    pred = np.asarray(prob) >= threshold
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y, prob)),
        "average_precision": float(average_precision_score(y, prob)),
        "threshold": float(threshold),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def split_info(frame):
    return {"rows": int(len(frame)), "fraud_count": int(frame[TARGET].sum()),
            "fraud_rate": float(frame[TARGET].mean()),
            "start": frame.event_time.min().isoformat(), "end": frame.event_time.max().isoformat()}


def train_models(frame, output, seed=42):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    train, val, test = time_split(frame)
    fitted, validation = {}, {}
    for name in ("Logistic Regression", "Random Forest"):
        model = make_model(name, seed)
        model.fit(train[FEATURES], train[TARGET])
        prob = model.predict_proba(val[FEATURES])[:, 1]
        threshold = choose_threshold(val[TARGET], prob)
        validation[name] = evaluate(val[TARGET], prob, threshold)
        fitted[name] = model
    # Model selection uses validation average precision; never test performance.
    winner = max(validation, key=lambda n: validation[n]["average_precision"])
    model = fitted[winner]
    threshold = validation[winner]["threshold"]
    scores = model.predict_proba(test[FEATURES])[:, 1]
    heldout = evaluate(test[TARGET], scores, threshold)
    # Constant-score reference model: average precision equals test prevalence.
    baseline = evaluate(test[TARGET], np.zeros(len(test)), 0.5)
    metrics = {"selected_model": winner, "selection_metric": "validation average precision",
               "threshold_policy": "maximize validation F1",
               "synthetic_data": True, "seed": int(seed),
               "splits": {n: split_info(p) for n, p in zip(("train", "validation", "test"), (train, val, test))},
               "validation_models": validation,
               "holdout": heldout, "holdout_baseline": baseline}
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    scored = test[["transaction_id", "customer_id", "event_time", "merchant_category",
                   "amount_inr", TARGET]].copy()
    scored["risk_score"] = scores
    scored["flagged"] = (scores >= threshold).astype(int)
    scored.to_csv(output / "test_predictions.csv", index=False)
    pr_precision, pr_recall, _ = precision_recall_curve(test[TARGET], scores)
    pd.DataFrame({"precision": pr_precision, "recall": pr_recall}).to_csv(
        output / "precision_recall.csv", index=False)
    # Internal artifact, only deserialize a file generated by this project.
    joblib.dump({"model": model, "features": FEATURES, "threshold": threshold,
                 "name": winner}, output / "fraud_model.joblib")
    return metrics, scored
