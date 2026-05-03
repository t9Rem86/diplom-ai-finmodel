"""Планирование инфляции: индексация затрат и доходов по периодам."""
import pandas as pd
import numpy as np
from typing import Optional


def apply_inflation(
    base_values: pd.Series,
    annual_rate: float,
    base_period_idx: int = 0,
    freq: str = "M",
) -> pd.Series:
    """
    Индексировать значения на инфляцию.

    Parameters
    ----------
    base_values     : Series с базовыми значениями по периодам
    annual_rate     : годовая ставка инфляции (например, 0.07 = 7%)
    base_period_idx : индекс базового периода (0 = первый)
    freq            : 'M' (месяц), 'Q' (квартал), 'Y' (год)
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)
    period_rate = (1 + annual_rate) ** (1 / freq_divisor) - 1

    multipliers = pd.Series(
        [(1 + period_rate) ** max(0, i - base_period_idx) for i in range(len(base_values))],
        index=base_values.index,
    )
    return base_values * multipliers


def build_inflation_index(
    start_date: str,
    periods: int,
    annual_rates: dict[int, float],
    freq: str = "M",
) -> pd.Series:
    """
    Построить индекс инфляции по годам.

    Parameters
    ----------
    start_date   : 'YYYY-MM'
    periods      : количество периодов
    annual_rates : {год: ставка}, например {2024: 0.07, 2025: 0.065, 2026: 0.05}
    freq         : 'M' / 'Q' / 'Y'
    """
    idx = pd.period_range(start_date, periods=periods, freq=freq)
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)

    rates = []
    for period in idx:
        year = period.year
        closest_year = max((y for y in annual_rates if y <= year), default=min(annual_rates))
        annual = annual_rates[closest_year]
        period_rate = (1 + annual) ** (1 / freq_divisor) - 1
        rates.append(period_rate)

    cumulative = pd.Series(1.0, index=idx)
    for i in range(1, len(cumulative)):
        cumulative.iloc[i] = cumulative.iloc[i - 1] * (1 + rates[i])

    return cumulative


def deflate(values: pd.Series, inflation_index: pd.Series) -> pd.Series:
    """Привести номинальные значения к реальным (дефлировать)."""
    return values / inflation_index.reindex(values.index, fill_value=1.0)


def inflate(real_values: pd.Series, inflation_index: pd.Series) -> pd.Series:
    """Перевести реальные значения в номинальные."""
    return real_values * inflation_index.reindex(real_values.index, fill_value=1.0)


def construction_cost_index(
    base_cost: float,
    start_date: str,
    months: int,
    monthly_disbursement: pd.Series,
    annual_construction_inflation: float,
) -> pd.Series:
    """
    Расчёт стоимости строительства с учётом строительной инфляции.

    Каждый транш затрат индексируется с момента начала строительства.
    """
    idx = pd.period_range(start_date, periods=months, freq="M")
    monthly_rate = (1 + annual_construction_inflation) ** (1 / 12) - 1

    disbursement = monthly_disbursement.reindex(idx, fill_value=0)
    nominal = pd.Series(index=idx, dtype=float)

    for i, period in enumerate(idx):
        base = disbursement.iloc[i] * base_cost
        nominal.iloc[i] = base * (1 + monthly_rate) ** i

    return nominal
