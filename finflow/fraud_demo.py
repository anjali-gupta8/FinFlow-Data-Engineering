"""Run the complete fraud extension without modifying your original FinFlow DB."""
import argparse
import json
from pathlib import Path

from sqlalchemy import text

from finflow.fraud_data import generate_fraud
from finflow.fraud_features import load_training_frame
from finflow.fraud_model import train_models
from finflow.fraud_report import export_report
from finflow.pipeline import run, engine_for


def demo(rows=30000, seed=42, directory=Path("data/fraud"), output=Path("output/fraud")):
    directory = Path(directory) / f"rows_{rows}_seed_{seed}"
    output = Path(output)
    # Every seed/size has its own raw dataset and SQLite database.
    result = generate_fraud(directory, rows, seed)
    url = f"sqlite:///{(directory / 'finflow_fraud.db').resolve().as_posix()}"
    print("Generated synthetic source:", result, flush=True)
    print("ETL:", json.dumps(run(directory / "raw", url)), flush=True)
    engine = engine_for(url)
    try:
        with engine.connect() as con:
            audit = dict(con.execute(text("""SELECT SUM(raw_rows) AS raw_rows,
                SUM(inserted_rows) AS inserted_rows, SUM(duplicate_rows) AS duplicate_rows,
                SUM(rejected_rows) AS rejected_rows FROM pipeline_audit""")).mappings().one())
    finally:
        engine.dispose()
    if audit != {"raw_rows": rows + 12, "inserted_rows": rows,
                 "duplicate_rows": 10, "rejected_rows": 2}:
        raise RuntimeError("Unexpected fraud demo reconciliation. Check demo database before proceeding.")
    frame = load_training_frame(url, directory / "labels.csv")
    output.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output / "model_dataset.csv", index=False)
    print("Feature engineering:", len(frame), "validated records", flush=True)
    metrics, scores = train_models(frame, output, seed)
    path = export_report(metrics, scores, audit, output)
    print("Selected model:", metrics["selected_model"])
    print("Test metrics:", json.dumps(metrics["holdout"], indent=2))
    print("Dashboard:", path)
    return metrics, path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=30000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--directory", type=Path, default=Path("data/fraud"))
    parser.add_argument("--output", type=Path, default=Path("output/fraud"))
    args = parser.parse_args()
    demo(args.rows, args.seed, args.directory, args.output)
