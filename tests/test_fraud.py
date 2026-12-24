import json
import pandas as pd
import numpy as np
import pytest
pytest.importorskip('sklearn')
pytest.importorskip('matplotlib')
joblib = pytest.importorskip('joblib')

from finflow.fraud_data import generate_fraud
from finflow.fraud_features import build_features, FEATURES
from finflow.fraud_model import time_split, choose_threshold, evaluate
from finflow.fraud_demo import demo


def test_reproducible_generator(tmp_path):
    one, two = tmp_path / "one", tmp_path / "two"
    a, b = generate_fraud(one, 1000), generate_fraud(two, 1000)
    assert a == b and a["raw_rows"] == 1012
    assert (one / "labels.csv").read_bytes() == (two / "labels.csv").read_bytes()
    labels = pd.read_csv(one / "labels.csv")
    assert labels.transaction_id.is_unique and labels.is_fraud.nunique() == 2
    assert "is_fraud" not in pd.read_csv(one / "raw/batch_001.csv").columns


def test_point_in_time_features():
    df = pd.DataFrame([
        ["T2","C1","M2","Dining","2026-01-01T00:30:00Z",30000],
        ["T1","C1","M1","Retail","2026-01-01T00:00:00Z",10000],
        ["T3","C1","M1","Retail","2026-01-01T00:30:00Z",20000],
        ["T4","C1","M1","Retail","2026-01-02T02:00:00Z",20000],
    ], columns=["transaction_id","customer_id","merchant_id","merchant_category","event_time","amount_minor"])
    f = build_features(df).set_index("transaction_id")
    assert f.loc["T1","prior_customer_txns"] == 0
    assert f.loc["T2","prior_txn_1h"] == f.loc["T3","prior_txn_1h"] == 1
    assert f.loc["T2","amount_vs_prior_mean"] == 3
    assert f.loc["T2","new_merchant"] == 1 and f.loc["T3","new_merchant"] == 0
    assert f.loc["T4","prior_txn_24h"] == 0 and f.loc["T4","prior_mean_amount"] == 200
    assert not {"is_fraud","status","customer_id","transaction_id"}.intersection(FEATURES)


def test_chronological_split_and_threshold():
    frame = pd.DataFrame({"event_time":pd.date_range("2026-01-01",periods=100,freq="h",tz="UTC"),
                          "transaction_id":[str(x) for x in range(100)],"is_fraud":[0,1]*50})
    train, val, test = time_split(frame)
    assert [len(x) for x in (train,val,test)] == [60,20,20]
    assert train.event_time.max() < val.event_time.min() < test.event_time.min()
    y = [0,0,1,1]; prob = [0.05,0.2,0.6,0.8]
    threshold = choose_threshold(y,prob)
    assert threshold == pytest.approx(.6)
    assert evaluate(y,prob,threshold)["f1"] == 1.0


def test_fraud_demo_end_to_end(tmp_path):
    metrics, path = demo(2000,42,tmp_path / "data",tmp_path / "out")
    assert path.exists()
    result = json.loads((path.parent / "metrics.json").read_text())
    assert result == metrics and result["synthetic_data"]
    assert sum(p["rows"] for p in result["splits"].values()) == 2000
    winner = max(result["validation_models"],key=lambda n:result["validation_models"][n]["average_precision"])
    assert winner == result["selected_model"]
    preds = pd.read_csv(path.parent / "test_predictions.csv")
    assert len(preds) == result["splits"]["test"]["rows"]
    cm = result["holdout"]
    assert sum(cm[k] for k in ["tn","fp","fn","tp"]) == len(preds)
    dataset = pd.read_csv(path.parent / "model_dataset.csv")
    saved = joblib.load(path.parent / "fraud_model.joblib") # trusted fixture produced above
    aligned = dataset.set_index("transaction_id").loc[preds.transaction_id]
    assert np.allclose(saved["model"].predict_proba(aligned[saved["features"]])[:,1],preds.risk_score)
    assert "Simulation only" in path.read_text(encoding="utf-8")
