"""Build point-in-time customer features from validated warehouse facts."""
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import text

from finflow.pipeline import ROOT, engine_for

NUMERIC = [
    "amount_inr", "hour_sin", "hour_cos", "is_weekend",
    "prior_txn_1h", "prior_txn_24h", "prior_customer_txns",
    "prior_mean_amount", "amount_vs_prior_mean", "new_merchant",
]
CATEGORICAL = ["merchant_category"]
FEATURES = NUMERIC + CATEGORICAL
KEYS = ["transaction_id", "customer_id", "merchant_id", "event_time"]


@dataclass
class History:
    count: int = 0
    amount_sum: float = 0.0
    recent_1h: deque = field(default_factory=deque)
    recent_24h: deque = field(default_factory=deque)
    seen_merchants: set = field(default_factory=set)

    def add(self, ts, amount, merchant):
        self.count += 1
        self.amount_sum += amount
        self.recent_1h.append(ts)
        self.recent_24h.append(ts)
        self.seen_merchants.add(merchant)


def build_features(facts: pd.DataFrame) -> pd.DataFrame:
    """Use only current request fields and strictly earlier customer events.

    Rows with the same event timestamp cannot see each other. No IDs, status,
    future events, labels or global aggregates are model inputs.
    """
    required = set(KEYS + ["merchant_category", "amount_minor"])
    if not required.issubset(facts.columns) or facts.transaction_id.duplicated().any():
        raise ValueError("Missing required fact fields or duplicate transaction IDs")
    facts = facts.copy()
    facts["event_time"] = pd.to_datetime(facts.event_time, utc=True, format="mixed")
    if facts.event_time.isna().any() or (facts.amount_minor <= 0).any():
        raise ValueError("Invalid timestamp or amount in warehouse facts")
    facts = facts.sort_values(["event_time", "transaction_id"])
    history = defaultdict(History)
    output = []
    pending = []
    previous_ts = None
    for row in facts.itertuples(index=False):
        ts = row.event_time
        if previous_ts is not None and ts != previous_ts:
            for customer, earlier_ts, amount, merchant in pending:
                history[customer].add(earlier_ts, amount, merchant)
            pending = []
        previous_ts = ts
        h = history[row.customer_id]
        for window, queue in [(pd.Timedelta(hours=1), h.recent_1h),
                              (pd.Timedelta(hours=24), h.recent_24h)]:
            while queue and queue[0] < ts - window:
                queue.popleft()
        amount = row.amount_minor / 100.0
        mean = h.amount_sum / h.count if h.count else 0.0
        angle = 2 * np.pi * (ts.hour + ts.minute/60) / 24
        output.append({
            "transaction_id": row.transaction_id, "customer_id": row.customer_id,
            "merchant_id": row.merchant_id, "event_time": ts,
            "merchant_category": row.merchant_category, "amount_inr": amount,
            "hour_sin": np.sin(angle), "hour_cos": np.cos(angle),
            "is_weekend": int(ts.dayofweek >= 5),
            "prior_txn_1h": len(h.recent_1h), "prior_txn_24h": len(h.recent_24h),
            "prior_customer_txns": h.count, "prior_mean_amount": mean,
            "amount_vs_prior_mean": amount / mean if mean > 0 else 1.0,
            "new_merchant": int(row.merchant_id not in h.seen_merchants),
        })
        pending.append((row.customer_id, ts, amount, row.merchant_id))
    return pd.DataFrame(output, columns=KEYS + FEATURES)


def load_training_frame(url: str, labels_path: Path) -> pd.DataFrame:
    engine = engine_for(url)
    try:
        with engine.connect() as con:
            facts = pd.read_sql(text((ROOT / "sql/fraud_source.sql").read_text()), con)
    finally:
        engine.dispose()
    features = build_features(facts)
    labels = pd.read_csv(labels_path, dtype={"transaction_id": str})
    if set(labels.columns) != {"transaction_id", "is_fraud"}:
        raise ValueError("Unexpected labels schema")
    if labels.transaction_id.duplicated().any() or not labels.is_fraud.isin([0, 1]).all():
        raise ValueError("Duplicate or invalid fraud outcome label")
    if set(labels.transaction_id) != set(features.transaction_id):
        raise ValueError("Labels and validated warehouse facts do not match")
    return features.merge(labels, on="transaction_id", validate="one_to_one")
