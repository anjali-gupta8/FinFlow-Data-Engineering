"""Create a self-contained HTML fraud evaluation report and downloadable CSVs."""
import base64
from html import escape
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

TEAL = "#007f86"
BLUE = "#244b86"
GOLD = "#c47d1c"


def picture(fig, alt):
    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=140, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    data = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f'<img alt="{escape(alt)}" src="data:image/png;base64,{data}">'


def export_report(metrics, scores, audit, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    hold = metrics["holdout"]
    test = metrics["splits"]["test"]
    pr = pd.read_csv(output / "precision_recall.csv")
    # Precision-recall curve with prevalence reference, appropriate for rare labels.
    fig, ax = plt.subplots(figsize=(6.2, 3.6), layout="constrained")
    ax.plot(pr.recall, pr.precision, color=TEAL, linewidth=2.4, label="Selected model")
    ax.axhline(test["fraud_rate"], color=GOLD, linestyle="--", label="Label prevalence")
    ax.set(xlim=(0,1), ylim=(0,1.03), xlabel="Recall", ylabel="Precision")
    ax.grid(alpha=.2); ax.legend(loc="upper right", frameon=False)
    pr_img = picture(fig, "Test precision recall curve and prevalence baseline")

    fig, ax = plt.subplots(figsize=(5.1, 3.7), layout="constrained")
    cm = np.array([[hold["tn"], hold["fp"]], [hold["fn"], hold["tp"]]])
    ax.imshow(np.log1p(cm), cmap="Blues", vmin=0, vmax=np.log1p(cm.max()))
    for (i,j), value in np.ndenumerate(cm):
        ax.text(j, i, f'{value:,}', ha="center", va="center", fontsize=17,
                fontweight="bold", color="white" if np.log1p(value) > .55*np.log1p(cm.max()) else "#10233b")
    ax.set_xticks([0,1], ["Not flagged", "Flagged"])
    ax.set_yticks([0,1], ["Legitimate", "Fraud"])
    ax.set_xlabel("Prediction"); ax.set_ylabel("Simulated outcome")
    cm_img = picture(fig, "Confusion matrix with observed counts")

    daily = scores.assign(day=pd.to_datetime(scores.event_time, utc=True).dt.date).groupby("day").agg(
        labelled_fraud=("is_fraud","sum"), flagged=("flagged","sum"), transactions=("transaction_id","count")).reset_index()
    daily.to_csv(output / "daily_fraud_metrics.csv", index=False)
    fig, ax = plt.subplots(figsize=(10.2, 3.3), layout="constrained")
    ax.plot(daily.day, daily.labelled_fraud, label="Simulated fraud", color=TEAL, linewidth=2, marker="o", markersize=3)
    ax.plot(daily.day, daily.flagged, label="Model alerts", color=GOLD, linewidth=2, linestyle="--")
    ax.set_ylabel("Transactions"); ax.grid(axis="y",alpha=.22)
    ax.legend(frameon=False,ncol=2); fig.autofmt_xdate(rotation=20)
    trend_img = picture(fig, "Daily fraud labels and model alerts in the holdout window")

    val = pd.DataFrame(metrics["validation_models"]).T
    val.index.name = "Model"
    val = val[["average_precision","roc_auc","precision","recall","f1","threshold"]].reset_index()
    val.columns = ["Model", "Average precision", "ROC AUC", "Precision", "Recall", "F1", "Chosen threshold"]
    val_html = val.to_html(index=False, border=0, float_format=lambda x:f"{x:.3f}")
    split = pd.DataFrame(metrics["splits"]).T[["rows","fraud_count","fraud_rate","start","end"]]
    split.index.name = "Split"
    split["fraud_rate"] = split.fraud_rate.map(lambda x:f"{x:.1%}")
    split["start"] = split.start.str[:10]; split["end"] = split.end.str[:10]
    split.columns = ["Records","Fraud labels","Fraud rate","First date (UTC)","Last date (UTC)"]
    split_html = split.reset_index().to_html(index=False, border=0)
    top = scores.sort_values("risk_score",ascending=False).head(12)[
        ["transaction_id","event_time","merchant_category","amount_inr","risk_score","flagged","is_fraud"]].copy()
    top["event_time"] = pd.to_datetime(top.event_time,utc=True).dt.strftime("%Y-%m-%d %H:%M")
    top.columns = ["ID","Time (UTC)","Category","Amount (INR)","Score","Alert","Simulated label"]
    table = top.to_html(index=False,border=0,float_format=lambda x:f"{x:,.2f}")
    def metric(label,value,desc):
        return f'<div class="metric"><span>{escape(label)}</span><strong>{escape(value)}</strong><small>{escape(desc)}</small></div>'
    cards = "".join([
        metric("Holdout records",f'{test["rows"]:,}',f'{test["fraud_count"]:,} simulated fraud labels'),
        metric("Average precision",f'{hold["average_precision"]:.3f}',f'Baseline: {test["fraud_rate"]:.3f}'),
        metric("Recall",f'{hold["recall"]:.1%}',f'{hold["tp"]:,} true positives'),
        metric("Precision",f'{hold["precision"]:.1%}',f'{hold["fp"]:,} false positives'),
        metric("F1 score",f'{hold["f1"]:.3f}',"Precision / recall balance"),
        metric("ROC AUC",f'{hold["roc_auc"]:.3f}',"Ranking discrimination")
    ])
    audit_text = (f'{audit["raw_rows"]:,} raw rows · {audit["inserted_rows"]:,} valid facts · '
                  f'{audit["duplicate_rows"]:,} duplicates · {audit["rejected_rows"]:,} rejected')
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>FinFlow | Fraud Analytics</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f3f6fa;color:#11243b;font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}}
header{{background:#102e4c;color:white;padding:24px max(24px,calc((100% - 1140px)/2)) 30px}}header small{{color:#b7d9e7}}header h1{{font-size:32px;letter-spacing:-1px;margin:6px 0}}header p{{margin:0;color:#d4e4ee}}
main{{max-width:1188px;margin:auto;padding:28px 24px 45px}}.notice{{background:#e0f2f1;border-left:4px solid #007f86;padding:12px 16px;margin:0 0 22px}}
.metrics{{display:grid;grid-template-columns:repeat(3,1fr);gap:13px}}.metric,section{{background:white;border:1px solid #dde5ec;border-radius:12px;padding:18px}}
.metric span,.metric small{{display:block;color:#566b7d}}.metric strong{{display:block;font-size:30px;line-height:1.25;margin:6px 0;color:#102e4c;font-variant-numeric:tabular-nums}}
h2{{font-size:20px;margin:0 0 10px}}section p{{color:#536b7c;margin:0 0 12px}}section{{margin-top:18px}}.pair{{display:grid;grid-template-columns:1.15fr 1fr;gap:18px}}.pair section{{min-width:0}}
img{{max-width:100%;height:auto;display:block;margin:auto}}.scroll{{overflow:auto}}table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;white-space:nowrap}}
td,th{{padding:10px 12px;border-bottom:1px solid #e4eaf0;text-align:right}}th{{background:#eef3f7;color:#334b61;font-size:13px}}td:first-child,th:first-child{{text-align:left}}footer{{color:#536b7c;padding-top:22px;font-size:13px}}
a{{color:#006d80}}.links a{{display:inline-block;background:#e3f1f2;border-radius:6px;padding:9px 14px;margin:4px 8px 4px 0;text-decoration:none}}
@media(max-width:720px){{.metrics{{grid-template-columns:repeat(2,1fr)}}.pair{{grid-template-columns:1fr}}header h1{{font-size:25px}}}}
</style></head><body><header><small>FINFLOW / MODEL EVALUATION</small><h1>Credit card fraud analytics</h1>
<p>{escape(metrics["selected_model"])} · Chronological holdout evaluation · Synthetic transactions</p></header>
<main><div class="notice"><b>Simulation only.</b> All records and fraud outcomes are generated. No production model, actual customer data or estimated financial losses. Scores are ranking scores, not calibrated probabilities. <br>{escape(audit_text)}</div>
<div class="metrics">{cards}</div>
<div class="pair"><section><h2>Precision–recall trade-off</h2><p>Average precision summarizes ranking quality for a rare outcome.</p>{pr_img}</section>
<section><h2>Confusion matrix</h2><p>Model threshold {hold["threshold"]:.4f}, chosen on validation data before testing.</p>{cm_img}</section></div>
<section><h2>Alerts over time</h2><p>Only the held-out evaluation period is shown.</p>{trend_img}</section>
<section><h2>Model selection</h2><p>Logistic Regression and Random Forest are compared on validation data. Best validation average precision determines the selected model; threshold maximizes validation F1.</p><div class="scroll">{val_html}</div></section>
<section><h2>Chronological split</h2><p>Features use only earlier customer history. Labels are never included in model inputs.</p><div class="scroll">{split_html}</div></section>
<section><h2>Highest-scored held-out transactions</h2><p>Simulated labels are shown for evaluation, not available to the classifier at scoring time.</p><div class="scroll">{table}</div></section>
<section class="links"><h2>Generated outputs</h2><a href="metrics.json">Metrics JSON</a><a href="test_predictions.csv">Predictions CSV</a><a href="daily_fraud_metrics.csv">Daily metrics CSV</a><a href="precision_recall.csv">Precision–recall CSV</a></section>
<footer>Local portfolio demonstration · INR amounts · UTC timestamps · Not affiliated with American Express.</footer></main></body></html>"""
    dashboard = output / "fraud_dashboard.html"
    dashboard.write_text(html, encoding="utf-8")
    return dashboard
