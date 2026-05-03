"""Анализ чувствительности и сценарный анализ."""
import pandas as pd
import numpy as np
from typing import Callable, Optional
from itertools import product


def sensitivity_1d(
    base_value: float,
    parameter_name: str,
    variations: list[float],
    model_func: Callable[[float], dict],
    output_metrics: list[str] = None,
) -> pd.DataFrame:
    """
    Одномерный анализ чувствительности.

    Parameters
    ----------
    base_value    : базовое значение параметра
    variations    : список вариаций (например, [-0.20, -0.10, 0, 0.10, 0.20])
    model_func    : функция(значение_параметра) -> {'NPV': ..., 'IRR': ...}
    output_metrics: список метрик для анализа

    Returns
    -------
    DataFrame: строки = вариации, колонки = метрики
    """
    results = []
    for var in variations:
        param_value = base_value * (1 + var)
        metrics = model_func(param_value)
        row = {"Вариация, %": var * 100, "Значение параметра": param_value}
        if output_metrics:
            row.update({m: metrics.get(m, np.nan) for m in output_metrics})
        else:
            row.update(metrics)
        results.append(row)

    df = pd.DataFrame(results)
    df[f"Параметр: {parameter_name}"] = df["Значение параметра"]
    return df


def sensitivity_tornado(
    parameters: dict[str, dict],
    base_metrics: dict,
    model_func: Callable[[dict], dict],
    target_metric: str = "NPV",
    variation: float = 0.10,
) -> pd.DataFrame:
    """
    Tornado chart — ранжирование параметров по влиянию на целевой показатель.

    Parameters
    ----------
    parameters : {
        'Ставка аренды': {'base': 1000, 'min': 800, 'max': 1200},
        'Заполнение': {'base': 0.85, 'min': 0.70, 'max': 0.95},
    }
    """
    base_target = base_metrics.get(target_metric, 0)
    rows = []

    for param_name, param_config in parameters.items():
        base = param_config["base"]
        low = param_config.get("min", base * (1 - variation))
        high = param_config.get("max", base * (1 + variation))

        metrics_low = model_func({param_name: low})
        metrics_high = model_func({param_name: high})

        delta_low = metrics_low.get(target_metric, base_target) - base_target
        delta_high = metrics_high.get(target_metric, base_target) - base_target

        rows.append({
            "Параметр": param_name,
            "Базовое значение": base,
            "Нижний сценарий": low,
            "Верхний сценарий": high,
            f"Δ {target_metric} (нижний)": delta_low,
            f"Δ {target_metric} (верхний)": delta_high,
            "Диапазон влияния": abs(delta_high - delta_low),
        })

    df = pd.DataFrame(rows).sort_values("Диапазон влияния", ascending=False)
    return df


def scenario_analysis(
    scenarios: dict[str, dict],
    model_func: Callable[[dict], dict],
    output_metrics: list[str] = None,
    probabilities: dict[str, float] = None,
) -> pd.DataFrame:
    """
    Сценарный анализ (базовый / оптимистичный / пессимистичный).

    Parameters
    ----------
    scenarios : {
        'Базовый': {'ставка_аренды': 1000, 'заполнение': 0.85, ...},
        'Оптимистичный': {'ставка_аренды': 1200, 'заполнение': 0.95},
        'Пессимистичный': {'ставка_аренды': 800, 'заполнение': 0.70},
    }
    probabilities : {'Базовый': 0.60, 'Оптимистичный': 0.25, 'Пессимистичный': 0.15}
    """
    if probabilities is None:
        n = len(scenarios)
        probabilities = {s: 1 / n for s in scenarios}

    results = []
    for scenario_name, params in scenarios.items():
        metrics = model_func(params)
        row = {
            "Сценарий": scenario_name,
            "Вероятность, %": probabilities.get(scenario_name, 0) * 100,
        }
        if output_metrics:
            row.update({m: metrics.get(m, np.nan) for m in output_metrics})
        else:
            row.update(metrics)
        results.append(row)

    df = pd.DataFrame(results)

    if output_metrics:
        expected_row = {"Сценарий": "Ожидаемое значение (EV)", "Вероятность, %": 100}
        for m in output_metrics:
            ev = sum(
                row[m] * probabilities.get(row["Сценарий"], 0)
                for row in results
                if pd.notna(row.get(m, np.nan))
            )
            expected_row[m] = ev
        df = pd.concat([df, pd.DataFrame([expected_row])], ignore_index=True)

    return df


def sensitivity_2d(
    param1_name: str, param1_values: list[float],
    param2_name: str, param2_values: list[float],
    model_func: Callable[[float, float], float],
    target_metric: str = "NPV",
) -> pd.DataFrame:
    """
    Двумерный анализ чувствительности (таблица данных).

    Возвращает pivot-таблицу: строки = param1, колонки = param2.
    """
    rows = []
    for v1 in param1_values:
        for v2 in param2_values:
            result = model_func(v1, v2)
            rows.append({
                param1_name: v1,
                param2_name: v2,
                target_metric: result,
            })

    df = pd.DataFrame(rows)
    pivot = df.pivot(index=param1_name, columns=param2_name, values=target_metric)
    return pivot


def monte_carlo(
    distributions: dict[str, dict],
    model_func: Callable[[dict], dict],
    n_simulations: int = 1000,
    target_metrics: list[str] = None,
    random_seed: int = 42,
) -> pd.DataFrame:
    """
    Монте-Карло симуляция.

    Parameters
    ----------
    distributions : {
        'ставка_аренды': {'type': 'normal', 'mean': 1000, 'std': 100},
        'заполнение': {'type': 'uniform', 'min': 0.70, 'max': 0.95},
        'инфляция': {'type': 'triangular', 'low': 0.05, 'mid': 0.07, 'high': 0.12},
    }
    """
    np.random.seed(random_seed)
    results = []

    for _ in range(n_simulations):
        params = {}
        for param_name, dist in distributions.items():
            dist_type = dist.get("type", "normal")
            if dist_type == "normal":
                params[param_name] = np.random.normal(dist["mean"], dist["std"])
            elif dist_type == "uniform":
                params[param_name] = np.random.uniform(dist["min"], dist["max"])
            elif dist_type == "triangular":
                params[param_name] = np.random.triangular(dist["low"], dist["mid"], dist["high"])
            elif dist_type == "lognormal":
                params[param_name] = np.random.lognormal(dist["mean"], dist["std"])

        metrics = model_func(params)
        results.append(metrics)

    df = pd.DataFrame(results)

    if target_metrics:
        df = df[target_metrics]

    summary = df.describe(percentiles=[0.05, 0.25, 0.50, 0.75, 0.95])
    summary.loc["P(>0)"] = (df > 0).mean()

    return df, summary
