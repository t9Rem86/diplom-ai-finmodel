"""Эксплуатационные расходы, персонал, коммерческие расходы."""
import pandas as pd
import numpy as np
from typing import Optional


def build_opex_plan(
    opex_items: dict[str, dict],
    start_date: str,
    periods: int,
    freq: str = "M",
    inflation_rate: float = 0.07,
    operations_start_month: int = 0,
) -> pd.DataFrame:
    """
    Построить план операционных расходов.

    Parameters
    ----------
    opex_items : {
        'Управляющая компания': {'base': 500_000, 'type': 'fixed', 'growth': 0.07},
        'Охрана': {'base': 200_000, 'type': 'fixed'},
        'Коммунальные услуги': {'base': 1_000_000, 'type': 'variable', 'driver': 'area'},
        ...
    }
    operations_start_month : с какого месяца начинаются операционные расходы
    """
    idx = pd.period_range(start_date, periods=periods, freq=freq)
    rows = {}

    for item_name, params in opex_items.items():
        base = float(params.get("base", 0))
        item_type = params.get("type", "fixed")
        growth = float(params.get("growth", inflation_rate))
        monthly_growth = (1 + growth) ** (1 / 12) - 1

        values = pd.Series(0.0, index=idx)
        for i in range(periods):
            if i < operations_start_month:
                values.iloc[i] = 0
            else:
                eff_i = i - operations_start_month
                values.iloc[i] = base * (1 + monthly_growth) ** eff_i

        rows[item_name] = values

    return pd.DataFrame(rows).T


def build_staff_plan(
    positions: list[dict],
    start_date: str,
    periods: int,
    freq: str = "M",
    social_tax_rate: float = 0.302,
    annual_salary_growth: float = 0.10,
) -> pd.DataFrame:
    """
    Построить план затрат на персонал.

    Parameters
    ----------
    positions : [
        {'title': 'Директор', 'count': 1, 'salary': 200_000, 'start_month': 0},
        {'title': 'Бухгалтер', 'count': 1, 'salary': 100_000, 'start_month': 6},
        ...
    ]
    social_tax_rate : ставка страховых взносов (30.2%)
    """
    idx = pd.period_range(start_date, periods=periods, freq=freq)
    monthly_growth = (1 + annual_salary_growth) ** (1 / 12) - 1
    rows = {}

    for pos in positions:
        title = pos.get("title", "Сотрудник")
        count = int(pos.get("count", 1))
        base_salary = float(pos.get("salary", 0))
        start = int(pos.get("start_month", 0))
        end = int(pos.get("end_month", periods))

        salary_series = pd.Series(0.0, index=idx)
        social_series = pd.Series(0.0, index=idx)

        for i in range(periods):
            if start <= i < end:
                monthly_salary = base_salary * (1 + monthly_growth) ** i * count
                salary_series.iloc[i] = monthly_salary
                social_series.iloc[i] = monthly_salary * social_tax_rate

        rows[f"{title} - Зарплата"] = salary_series
        rows[f"{title} - Соц. взносы"] = social_series

    df = pd.DataFrame(rows).T

    df.loc["ИТОГО ФОТ"] = df[[r for r in df.index if "Зарплата" in r]].sum()
    df.loc["ИТОГО Соц. взносы"] = df[[r for r in df.index if "Соц. взносы" in r]].sum()
    df.loc["ИТОГО Расходы на персонал"] = df.loc["ИТОГО ФОТ"] + df.loc["ИТОГО Соц. взносы"]

    return df


def build_commercial_expenses(
    revenue: pd.Series,
    commission_rate: float = 0.03,
    marketing_fixed: float = 100_000,
    marketing_growth: float = 0.07,
    start_date: str = "2024-01",
    periods: int = 120,
    freq: str = "M",
) -> pd.DataFrame:
    """
    Коммерческие расходы: агентские комиссии и маркетинг.
    """
    idx = pd.period_range(start_date, periods=periods, freq=freq)
    monthly_growth = (1 + marketing_growth) ** (1 / 12) - 1

    commission = revenue.reindex(idx, fill_value=0) * commission_rate
    marketing = pd.Series(
        [marketing_fixed * (1 + monthly_growth) ** i for i in range(periods)],
        index=idx,
    )
    total = commission + marketing

    return pd.DataFrame({
        "Агентские комиссии": commission,
        "Маркетинг и реклама": marketing,
        "Итого коммерческие расходы": total,
    }).T
