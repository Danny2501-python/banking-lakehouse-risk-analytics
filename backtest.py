"""Offline one-day-ahead benchmark; runs with Python 3 in SageMaker."""
import argparse
import csv
import json
from datetime import date, timedelta
from math import sqrt
from pathlib import Path
from statistics import mean

TARGETS = ("simulated_disbursements_vnd", "simulated_interest_collected_vnd")


def score(errors):
    return {"mae_vnd": round(mean(map(abs, errors))), 
            "rmse_vnd": round(sqrt(mean(e * e for e in errors)))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.input.open(newline="") as file:
        rows = sorted(csv.DictReader(file), key=lambda row: row["snapshot_date"])
    dates = [date.fromisoformat(row["snapshot_date"]) for row in rows]
    if (len(rows) < 20 or any(row["currency_code"] != "VND" or
            not row["data_origin"].startswith("SIMULATED") for row in rows)
            or any(b - a != timedelta(days=1) for a, b in zip(dates, dates[1:]))):
        raise ValueError("Expected at least 20 consecutive days of simulated VND data.")
    args.output.mkdir(parents=True, exist_ok=True)
    start = len(rows) - 6
    forecasts, metrics = [], {}
    for target in TARGETS:
        values = [int(row[target]) for row in rows]
        errors = {"previous_day": [], "weekday_mean": []}
        for i in range(start, len(rows)):
            predictions = {
                "previous_day": values[i - 1],
                "weekday_mean": round(mean(values[i - 7::-7])),
            }
            for model, prediction in predictions.items():
                errors[model].append(values[i] - prediction)
                forecasts.append(dict(target=target, model=model, date=dates[i].isoformat(),
                                      actual_vnd=values[i], predicted_vnd=prediction,
                                      data_origin="SIMULATED"))
        metrics[target] = {model: score(values) for model, values in errors.items()}
    with (args.output / "backtest_predictions.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(forecasts[0]))
        writer.writeheader()
        writer.writerows(forecasts)
    result = dict(data_origin="SIMULATED", test_start=dates[start].isoformat(),
                  test_end=dates[-1].isoformat(), horizon_days=1, metrics=metrics)
    (args.output / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
