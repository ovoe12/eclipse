from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent


def feature_matrix(
    rows: list[dict],
    degree: int,
    mode: str,
    scaler: tuple[np.ndarray, np.ndarray] | None = None,
) -> tuple[np.ndarray, tuple[np.ndarray, np.ndarray]]:
    base = []
    for row in rows:
        region_flag = 1.0 if row["region_id"] == "cornwall" else 0.0
        time_value = row["eclipse_time_offset_hours"] if mode == "eclipse" else row["window_hour_index"]
        base.append([row["wind_speed_ms"], time_value, region_flag])
    base_array = np.array(base, dtype=float)
    if scaler is None:
        mean = base_array.mean(axis=0)
        std = base_array.std(axis=0)
        std[std < 1e-9] = 1.0
    else:
        mean, std = scaler
    z = (base_array - mean) / std

    specs = [[]]

    def extend(start: int, depth: int, current: list[int]) -> None:
        if depth == 0:
            specs.append(current.copy())
            return
        for index in range(start, 3):
            current.append(index)
            extend(index, depth - 1, current)
            current.pop()

    for current_degree in range(1, degree + 1):
        extend(0, current_degree, [])

    columns = []
    for spec in specs:
        if not spec:
            columns.append(np.ones(len(rows)))
        else:
            column = np.ones(len(rows))
            for index in spec:
                column *= z[:, index]
            columns.append(column)
    return np.column_stack(columns), (mean, std)


def metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    residuals = actual - predicted
    sse = float(np.sum(residuals**2))
    sst = float(np.sum((actual - actual.mean()) ** 2))
    return {
        "r2": 1.0 - sse / sst if sst > 1e-12 else None,
        "rmse": math.sqrt(sse / len(actual)),
        "mean_residual": float(residuals.mean()),
    }


def main() -> None:
    payload = json.loads((ROOT / "data" / "eclipse_analysis_data.json").read_text(encoding="utf-8"))
    rows = payload["records"]
    normal = [row for row in rows if row["period_type"] == "normal"]
    eclipse_window = [row for row in rows if row["in_eclipse_window"]]
    y_normal = np.array([row["sea_level_anomaly_m"] for row in normal], dtype=float)
    x_normal, scaler = feature_matrix(normal, degree=2, mode="normal")
    beta, *_ = np.linalg.lstsq(x_normal, y_normal, rcond=None)

    x_eclipse, _ = feature_matrix(eclipse_window, degree=2, mode="normal", scaler=scaler)
    y_eclipse = np.array([row["sea_level_anomaly_m"] for row in eclipse_window], dtype=float)
    predicted = x_eclipse @ beta
    out = metrics(y_eclipse, predicted)
    out["normal_rows"] = len(normal)
    out["eclipse_window_rows"] = len(eclipse_window)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
