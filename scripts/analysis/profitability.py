"""Показатели рентабельности бизнеса и эффективности проекта."""
import pandas as pd
import numpy as np


def calc_profitability_ratios(
    pnl: pd.DataFrame,
    assets: pd.Series,
    equity: pd.Series,
    freq: str = "M",
) -> pd.DataFrame:
    """
    Рассчитать показатели рентабельности.

    Включает: ROA, ROE, ROI, EBITDA margin, Net margin, Gross margin.
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)

    revenue = pnl.loc["Выручка (нетто)"] if "Выручка (нетто)" in pnl.index else pd.Series(0, index=pnl.columns)
    gross = pnl.loc["Валовая прибыль"] if "Валовая прибыль" in pnl.index else pd.Series(0, index=pnl.columns)
    ebitda = pnl.loc["EBITDA"] if "EBITDA" in pnl.index else pd.Series(0, index=pnl.columns)
    net = pnl.loc["Чистая прибыль"] if "Чистая прибыль" in pnl.index else pd.Series(0, index=pnl.columns)

    gross_margin = (gross / revenue.replace(0, np.nan) * 100).fillna(0)
    ebitda_margin = (ebitda / revenue.replace(0, np.nan) * 100).fillna(0)
    net_margin = (net / revenue.replace(0, np.nan) * 100).fillna(0)

    net_annual = net * freq_divisor
    roa = (net_annual / assets.reindex(pnl.columns, fill_value=np.nan) * 100).fillna(0)
    roe = (net_annual / equity.reindex(pnl.columns, fill_value=np.nan) * 100).fillna(0)

    result = pd.DataFrame({
        "Валовая маржа, %": gross_margin,
        "EBITDA margin, %": ebitda_margin,
        "Чистая маржа, %": net_margin,
        "ROA (доходность активов), %": roa,
        "ROE (доходность капитала), %": roe,
    }).T

    return result


def calc_real_estate_metrics(
    noi: pd.Series,
    total_investment: float,
    property_value: float,
    gross_rent: pd.Series,
    freq: str = "M",
) -> dict:
    """
    Специфические показатели для недвижимости:
    - Cap Rate (ставка капитализации)
    - Cash-on-Cash Return
    - Gross Rent Multiplier (GRM)
    - NOI Yield
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)

    noi_annual = noi.mean() * freq_divisor
    rent_annual = gross_rent.mean() * freq_divisor

    cap_rate = noi_annual / property_value * 100 if property_value else 0
    grm = property_value / rent_annual if rent_annual else 0
    noi_yield = noi_annual / total_investment * 100 if total_investment else 0

    return {
        "Cap Rate (ставка капитализации), %": cap_rate,
        "GRM (мультипликатор валовой аренды)": grm,
        "NOI Yield (доходность на инвестиции), %": noi_yield,
        "NOI (годовой), руб.": noi_annual,
        "Стоимость объекта, руб.": property_value,
        "Общие инвестиции, руб.": total_investment,
    }


def benchmarks_check(
    metrics: dict,
    project_type: str = "commercial",
) -> pd.DataFrame:
    """
    Сравнение показателей с отраслевыми бенчмарками.

    project_type : 'residential' | 'commercial' | 'industrial'
    """
    benchmarks = {
        "residential": {
            "IRR": {"target": 0.20, "min": 0.15, "unit": "%"},
            "NPV": {"target": "> 0", "min": "> 0", "unit": "руб."},
            "EBITDA margin, %": {"target": 25, "min": 15, "unit": "%"},
            "DSCR": {"target": 1.3, "min": 1.15, "unit": "x"},
        },
        "commercial": {
            "IRR": {"target": 0.15, "min": 0.12, "unit": "%"},
            "Cap Rate (ставка капитализации), %": {"target": 8, "min": 6, "unit": "%"},
            "EBITDA margin, %": {"target": 50, "min": 35, "unit": "%"},
            "DSCR": {"target": 1.4, "min": 1.20, "unit": "x"},
            "LTV, %": {"target": 60, "min": None, "unit": "%", "max": 70},
        },
        "industrial": {
            "IRR": {"target": 0.18, "min": 0.14, "unit": "%"},
            "Cap Rate (ставка капитализации), %": {"target": 10, "min": 8, "unit": "%"},
            "DSCR": {"target": 1.3, "min": 1.15, "unit": "x"},
        },
    }

    bench = benchmarks.get(project_type, benchmarks["commercial"])
    rows = []
    for metric, limits in bench.items():
        actual = metrics.get(metric, "н/д")
        rows.append({
            "Показатель": metric,
            "Фактическое": actual,
            "Целевой ориентир": limits.get("target"),
            "Минимальный": limits.get("min"),
            "Единица": limits.get("unit", ""),
        })

    return pd.DataFrame(rows)
