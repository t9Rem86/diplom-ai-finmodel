"""Оценка бизнеса и объектов недвижимости."""
import pandas as pd
import numpy as np
from typing import Optional


def dcf_valuation(
    fcff: pd.Series,
    wacc: float,
    terminal_growth: float = 0.03,
    net_debt: float = 0.0,
    freq: str = "M",
) -> dict:
    """
    Оценка стоимости бизнеса методом DCF.

    EV = PV(FCFF) + Terminal Value
    Equity Value = EV - Net Debt
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)
    period_rate = (1 + wacc) ** (1 / freq_divisor) - 1

    pv_fcff = sum(cf / (1 + period_rate) ** i for i, cf in enumerate(fcff))

    last_annual_fcff = fcff.iloc[-1] * freq_divisor
    if wacc > terminal_growth:
        terminal_value = last_annual_fcff * (1 + terminal_growth) / (wacc - terminal_growth)
        pv_terminal = terminal_value / (1 + period_rate) ** len(fcff)
    else:
        terminal_value = 0
        pv_terminal = 0

    enterprise_value = pv_fcff + pv_terminal
    equity_value = enterprise_value - net_debt

    return {
        "PV операционных денежных потоков": pv_fcff,
        "Терминальная стоимость (горизонтальная)": terminal_value,
        "PV терминальной стоимости": pv_terminal,
        "Enterprise Value (EV)": enterprise_value,
        "Чистый долг": net_debt,
        "Equity Value (стоимость акционерного капитала)": equity_value,
        "Доля терминальной стоимости в EV, %": pv_terminal / enterprise_value * 100 if enterprise_value else 0,
    }


def cap_rate_valuation(
    noi_annual: float,
    cap_rate: float,
) -> dict:
    """
    Оценка объекта недвижимости методом прямой капитализации.

    Стоимость = NOI / Cap Rate
    """
    value = noi_annual / cap_rate if cap_rate else 0
    return {
        "NOI (годовой)": noi_annual,
        "Ставка капитализации, %": cap_rate * 100,
        "Стоимость объекта": value,
    }


def comparable_valuation(
    metrics: dict,
    comparables: list[dict],
    multiples: list[str] = None,
) -> pd.DataFrame:
    """
    Оценка методом сравнимых компаний/сделок.

    comparables : [
        {'name': 'Объект А', 'EV/EBITDA': 8, 'EV/Revenue': 2, 'Cap Rate': 0.08},
        ...
    ]
    """
    if multiples is None:
        multiples = ["EV/EBITDA", "Cap Rate"]

    comp_df = pd.DataFrame(comparables)
    results = []

    for multiple in multiples:
        if multiple not in comp_df.columns:
            continue
        median_multiple = comp_df[multiple].median()
        mean_multiple = comp_df[multiple].mean()

        base_metric_name = multiple.split("/")[-1]
        base_metric = metrics.get(base_metric_name, 0)

        if "Cap Rate" in multiple:
            implied_value = base_metric / median_multiple if median_multiple else 0
        else:
            implied_value = base_metric * median_multiple

        results.append({
            "Мультипликатор": multiple,
            "Медиана (сравнимые)": median_multiple,
            "Среднее (сравнимые)": mean_multiple,
            "Базовый показатель": base_metric,
            "Implied Value (медиана)": implied_value,
        })

    return pd.DataFrame(results)


def replacement_cost_valuation(
    land_value: float,
    construction_cost: float,
    depreciation_rate: float = 0.02,
    age_years: float = 0,
    obsolescence_rate: float = 0.0,
) -> dict:
    """
    Затратный метод оценки.

    Стоимость = Земля + (Строительство × (1 - Износ × Возраст) × (1 - Устаревание))
    """
    physical_depreciation = min(depreciation_rate * age_years, 0.80)
    building_value = construction_cost * (1 - physical_depreciation) * (1 - obsolescence_rate)
    total_value = land_value + building_value

    return {
        "Стоимость земельного участка": land_value,
        "Сметная стоимость строительства": construction_cost,
        "Физический износ, %": physical_depreciation * 100,
        "Функциональное устаревание, %": obsolescence_rate * 100,
        "Стоимость улучшений (здания)": building_value,
        "Итоговая стоимость объекта": total_value,
    }


def valuation_summary(
    dcf_value: float,
    cap_rate_value: float,
    cost_value: float,
    weights: dict = None,
) -> dict:
    """
    Итоговая взвешенная оценка (reconciliation).
    """
    if weights is None:
        weights = {"DCF": 0.50, "Капитализация": 0.35, "Затратный": 0.15}

    weighted = (
        dcf_value * weights.get("DCF", 0)
        + cap_rate_value * weights.get("Капитализация", 0)
        + cost_value * weights.get("Затратный", 0)
    )

    return {
        "DCF (доходный, ДДП)": dcf_value,
        "Капитализация NOI": cap_rate_value,
        "Затратный метод": cost_value,
        "Итоговая взвешенная оценка": weighted,
        "Диапазон оценки (нижний)": min(dcf_value, cap_rate_value, cost_value),
        "Диапазон оценки (верхний)": max(dcf_value, cap_rate_value, cost_value),
    }
