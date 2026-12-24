"""Build a reproducible *synthetic* labelled fraud dataset for model experiments.

Transaction CSVs have exactly the original FinFlow schema. Labels are saved
separately (simulated post-event outcomes, never an input to the ETL).
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from finflow.generate import COLUMNS


def generate_fraud(root: Path, rows: int = 30000, seed: int = 42) -> dict:
    if not 500 <= rows <= 500_000:
        raise ValueError("rows must be between 500 and 500,000")
    root = Path(root)
    raw = root / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    customers, merchants = 500, 100
    categories = ["Grocery", "Travel", "Dining", "Retail", "Fuel", "Entertainment"]
    start = pd.Timestamp("2026-01-01T00:00:00Z")
    # Unique chronological UTC timestamps spanning 90 days.
    seconds = np.sort(rng.choice(90 * 86400, size=rows, replace=False))
    typical = rng.lognormal(np.log(1700), 0.65, customers)
    favourites = [rng.choice(merchants, size=6, replace=False) for _ in range(customers)]
    records, labels, earlier = [], [], []
    for i, second in enumerate(seconds):
        hour = int(second // 3600 % 24)
        # A latent simulated label; both classes have overlapping behavior.
        p = 0.065 if hour < 5 else 0.036
        label = int(rng.random() < p)
        if earlier and rng.random() < (0.30 if label else 0.10):
            customer = earlier[int(rng.integers(max(0, len(earlier)-5), len(earlier)))]
        else:
            customer = int(rng.integers(customers))
        earlier.append(customer)
        if rng.random() < (0.35 if label else 0.82):
            merchant = int(rng.choice(favourites[customer]))
        else:
            merchant = int(rng.integers(merchants))
        # Fraud labels influence the simulation; not all fraud is high value.
        multiplier = (rng.lognormal(0.95, 0.90)
                      if label and rng.random() < 0.75
                      else rng.lognormal(0.0, 0.75))
        amount = max(1.0, min(200000.0, typical[customer] * multiplier))
        tid = f"F{i:08d}"
        records.append([tid, f"C{customer+1:04d}", f"M{merchant+1:03d}",
                        categories[merchant % len(categories)],
                        (start + pd.Timedelta(seconds=int(second))).isoformat(),
                        f"{amount:.2f}", "INR",
                        "APPROVED" if rng.random() < 0.92 else "DECLINED"])
        labels.append((tid, label))
    frame = pd.DataFrame(records, columns=COLUMNS)
    labels = pd.DataFrame(labels, columns=["transaction_id", "is_fraud"])
    cut = len(frame) // 2
    first, second = frame.iloc[:cut], frame.iloc[cut:]
    invalid = second.iloc[:2].copy()
    invalid["transaction_id"] = ["F_BAD_AMOUNT", "F_BAD_TIME"]
    invalid.loc[invalid.index[0], "amount"] = "-10.00"
    invalid.loc[invalid.index[1], "event_time"] = "not-a-date"
    # Replays/invalid rows demonstrate the original pipeline's protections.
    first.to_csv(raw / "batch_001.csv", index=False)
    pd.concat([second, first.iloc[:10], invalid], ignore_index=True).to_csv(
        raw / "batch_002.csv", index=False)
    labels.to_csv(root / "labels.csv", index=False)
    return {"raw_rows": rows + 12, "valid_rows": rows,
            "fraud_labels": int(labels.is_fraud.sum())}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, default=Path("data/fraud"))
    p.add_argument("--rows", type=int, default=30000)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()
    print(generate_fraud(args.directory, args.rows, args.seed))
