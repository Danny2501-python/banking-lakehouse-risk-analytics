"""Reproduce the simulated dataset, rolling backtest, and seven-day forecast."""
import argparse
import csv
import json
import random
from datetime import date, timedelta
from math import sqrt
from pathlib import Path
from statistics import mean

START = date(2024, 11, 21)
END = date(2026, 11, 20)
FLOWS = {
    "DISBURSEMENT": (25, 170_000_000),
    "PRINCIPAL_RECEIPT": (40, 75_000_000),
    "INTEREST_RECEIPT": (40, 7_000_000),
}


def generate():
    randomizer = random.Random(20261207)
    days = (END - START).days + 1
    series = {flow: [] for flow in FLOWS}
    transactions = []
    for index in range(days):
        day = START + timedelta(days=index)
        weekday = [1.05, 1.12, 1.0, 1.08, 1.22, .43, .30][day.weekday()]
        growth = 1 + .35 * index / (days - 1)
        month_end = 1.16 if day.day >= 26 else 1
        for flow, (count, average) in FLOWS.items():
            count = max(1, round(count * weekday * growth * month_end
                                 * randomizer.uniform(.78, 1.22)))
            total = 0
            for _ in range(count):
                amount = round(average * randomizer.lognormvariate(-.125, .5))
                total += amount
                transactions.append(dict(transaction_id=f"SIM-{len(transactions)+1:07}",
                                         transaction_date=day.isoformat(), flow_type=flow,
                                         amount_vnd=amount, currency_code="VND",
                                         data_origin="SIMULATED"))
            series[flow].append(total)
    return series, transactions


def fit(history):
    groups = [range(day, len(history), 7) for day in range(7)]
    means = [(mean(indices), mean(history[i] for i in indices)) for indices in groups]
    covariance = sum((i - x) * (history[i] - y)
                     for indices, (x, y) in zip(groups, means) for i in indices)
    variance = sum((i - x) ** 2 for indices, (x, _) in zip(groups, means) for i in indices)
    slope = covariance / variance
    return dict(daily_trend=slope, weekday_intercepts=[y - slope * x for x, y in means])


def predict(model, index):
    return max(0, round(model["weekday_intercepts"][index % 7] + model["daily_trend"] * index))


def save(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    series, transactions = generate()
    metrics, backtest, future, models = [], [], [], {}
    for flow, history in series.items():
        days = len(history)
        errors = {"seasonal_naive": [], "weekday_trend": []}
        for origin in range(days - 56, days, 7):
            model = fit(history[:origin])
            for h in range(1, 8):
                index = origin + h - 1
                for method, value in (("seasonal_naive", history[index - 7]),
                                      ("weekday_trend", predict(model, index))):
                    errors[method].append(history[index] - value)
                    backtest.append(dict(flow_type=flow, model=method,
                                         forecast_date=(START + timedelta(days=index)).isoformat(),
                                         horizon_days=h, actual_vnd=history[index],
                                         predicted_vnd=value, data_origin="SIMULATED"))
        for method, values in errors.items():
            metrics.append(dict(flow_type=flow, model=method,
                                mae_vnd=round(mean(map(abs, values))),
                                rmse_vnd=round(sqrt(mean(v * v for v in values))),
                                origins=8, observations=len(values), data_origin="SIMULATED"))
        model = models[flow] = fit(history)
        for h in range(1, 8):
            index = days + h - 1
            for method, value in (("seasonal_naive", history[index - 7]),
                                  ("weekday_trend", predict(model, index))):
                future.append(dict(flow_type=flow, model=method,
                                   forecast_date=(START + timedelta(days=index)).isoformat(),
                                   horizon_days=h, forecast_vnd=value, data_origin="SIMULATED"))
    for name, rows in (("simulated_transactions", transactions), ("forecast_metrics", metrics),
                       ("backtest_7day", backtest), ("forecast_next_7_days", future)):
        save(output / f"{name}.csv", rows)
    (output / "model.json").write_text(json.dumps(dict(data_origin="SIMULATED",
        start=START.isoformat(), end=END.isoformat(), days=(END - START).days+1,
        transaction_count=len(transactions), models=models), indent=2))


if __name__ == "__main__":
    main()
