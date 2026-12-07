"""Fit a regularized seasonal autoregression to simulated daily VND flows."""
import argparse
import csv
import json
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

from backtest import TARGETS, score


def fit(history):
    lag, target = history[:-7], history[7:]
    x_mean, y_mean = mean(lag), mean(target)
    variance = sum((x - x_mean) ** 2 for x in lag)
    covariance = sum((x - x_mean) * (y - y_mean) for x, y in zip(lag, target))
    slope = covariance / (1.25 * variance) if variance else 0.0
    return y_mean - slope * x_mean, slope


def predict(model, last_week):
    intercept, slope = model
    return max(0, round(intercept + slope * last_week))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.input.open(newline="") as file:
        rows = sorted(csv.DictReader(file), key=lambda row: row["snapshot_date"])
    dates = [date.fromisoformat(row["snapshot_date"]) for row in rows]
    if (len(rows) < 20
        or any(row["currency_code"] != "VND" or not row["data_origin"].startswith("SIMULATED") for row in rows)
        or any(b - a != timedelta(days=1) for a, b in zip(dates, dates[1:]))):
        raise ValueError("Expected at least 20 consecutive simulated VND observations.")
    args.output.mkdir(parents=True, exist_ok=True)
    start = len(rows) - 6
    metrics, models, forecasts = {}, {}, []
    for target in TARGETS:
        values = [int(row[target]) for row in rows]
        errors = {"previous_day": [], "weekday_mean": [], "seasonal_ridge": []}
        for i in range(start, len(values)):
            history = values[:i]
            predictions = (history[-1], mean(history[-7::-7]), predict(fit(history), history[-7]))
            for model, prediction in zip(errors, predictions):
                errors[model].append(values[i] - prediction)
        metrics[target] = {name: score(errors_for_model) for name, errors_for_model in errors.items()}
        model = fit(values)
        models[target] = dict(intercept_vnd=model[0], lag7_coefficient=model[1])
        for h, last_week in enumerate(values[-7:], 1):
            forecasts.append(dict(target=target, forecast_date=(dates[-1] + timedelta(days=h)).isoformat(),
                                  horizon_days=h, forecast_vnd=predict(model, last_week),
                                  model="seasonal_ridge", data_origin="SIMULATED"))
    (args.output / "seasonal_ridge_model.json").write_text(json.dumps(models, indent=2))
    summary = dict(data_origin="SIMULATED", test_start=dates[start].isoformat(),
                   test_end=dates[-1].isoformat(), evaluation_horizon_days=1, metrics=metrics)
    (args.output / "forecast_metrics.json").write_text(json.dumps(summary, indent=2))
    with (args.output / "forecast_next_7_days.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(forecasts[0]))
        writer.writeheader()
        writer.writerows(forecasts)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
