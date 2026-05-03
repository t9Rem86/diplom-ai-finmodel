"""Банковские показатели: DSCR, CFADS, TD/EBITDA, LTV, ICR."""
import pandas as pd
import numpy as np
from typing import Optional


def calc_dscr(
    cfads: pd.Series,
    debt_service: pd.Series,
) -> pd.Series:
    """
    DSCR — Debt Service Coverage Ratio.
    DSCR = CFADS / Debt Service (principal + interest)

    Нормативы:
    - DSCR < 1.0 : дефолт
    - DSCR 1.0–1.2 : зона риска
    - DSCR > 1.2 : приемлемо для банка
    - DSCR > 1.5 : хорошо
    """
    dscr = cfads / debt_service.replace(0, np.nan)
    return dscr.fillna(0)


def calc_cfads(
    ebitda: pd.Series,
    taxes_paid: pd.Series,
    delta_nwc: pd.Series,
    capex_maintenance: pd.Series,
) -> pd.Series:
    """
    CFADS — Cash Flow Available for Debt Service.
    CFADS = EBITDA - Taxes - ΔNWC - Maintenance CapEx
    """
    return (
        ebitda
        - taxes_paid.reindex(ebitda.index, fill_value=0)
        - delta_nwc.reindex(ebitda.index, fill_value=0)
        - capex_maintenance.reindex(ebitda.index, fill_value=0)
    )


def calc_td_ebitda(
    total_debt: pd.Series,
    ebitda: pd.Series,
    annualize: bool = True,
    freq: str = "M",
) -> pd.Series:
    """
    TD/EBITDA — Total Debt to EBITDA.
    Показывает, сколько лет потребуется для погашения долга из EBITDA.

    Нормативы:
    - TD/EBITDA < 3.0 : хорошо
    - TD/EBITDA 3.0–5.0 : приемлемо
    - TD/EBITDA > 5.0 : высокая долговая нагрузка
    """
    if annualize:
        freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)
        ebitda_annual = ebitda * freq_divisor
    else:
        ebitda_annual = ebitda

    return total_debt / ebitda_annual.replace(0, np.nan)


def calc_ltv(
    total_debt: pd.Series,
    property_value: float,
) -> pd.Series:
    """
    LTV — Loan to Value.
    LTV = Долг / Стоимость залога

    Нормативы:
    - LTV < 60% : хорошо
    - LTV 60–80% : приемлемо
    - LTV > 80% : высокий риск
    """
    return total_debt / property_value * 100


def calc_icr(
    ebit: pd.Series,
    interest_expense: pd.Series,
) -> pd.Series:
    """
    ICR — Interest Coverage Ratio.
    ICR = EBIT / Процентные расходы

    Нормативы:
    - ICR < 1.5 : зона риска
    - ICR > 3.0 : хорошо
    """
    return ebit / interest_expense.replace(0, np.nan)


def calc_llcr(
    cfads: pd.Series,
    debt_service: pd.Series,
    discount_rate_annual: float,
    freq: str = "M",
) -> float:
    """
    LLCR — Loan Life Coverage Ratio.
    PV(CFADS) / Outstanding Debt — показывает покрытие долга
    дисконтированным денежным потоком за период жизни кредита.
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)
    period_rate = (1 + discount_rate_annual) ** (1 / freq_divisor) - 1

    pv_cfads = sum(cf / (1 + period_rate) ** i for i, cf in enumerate(cfads))
    total_debt_service = debt_service.sum()

    return pv_cfads / total_debt_service if total_debt_service else 0


def build_bank_report(
    cfads: pd.Series,
    ebitda: pd.Series,
    total_debt: pd.Series,
    debt_service: pd.Series,
    ebit: pd.Series,
    interest: pd.Series,
    property_value: float,
    discount_rate: float = 0.10,
    freq: str = "M",
) -> pd.DataFrame:
    """Сводная таблица банковских показателей."""
    dscr = calc_dscr(cfads, debt_service)
    td_ebitda = calc_td_ebitda(total_debt, ebitda, freq=freq)
    ltv = calc_ltv(total_debt, property_value)
    icr = calc_icr(ebit, interest)
    llcr = calc_llcr(cfads, debt_service, discount_rate, freq=freq)

    summary = pd.DataFrame({
        "CFADS": cfads,
        "DSCR": dscr,
        "TD/EBITDA": td_ebitda,
        "LTV, %": ltv,
        "ICR": icr,
    })
    summary.loc["Среднее"] = summary.mean()
    summary.loc["Минимум"] = summary.min()

    summary.loc["LLCR"] = pd.Series({"DSCR": llcr})

    return summary


def check_covenants(
    metrics: pd.DataFrame,
    covenants: dict = None,
) -> pd.DataFrame:
    """
    Проверить соответствие ковенантам банка.

    Стандартные ковенанты:
    - DSCR >= 1.20
    - TD/EBITDA <= 4.0
    - LTV <= 70%
    - ICR >= 2.0
    """
    if covenants is None:
        covenants = {
            "DSCR": {"min": 1.20, "critical": 1.10},
            "TD/EBITDA": {"max": 4.0, "critical": 5.0},
            "LTV, %": {"max": 70.0, "critical": 80.0},
            "ICR": {"min": 2.0, "critical": 1.5},
        }

    results = []
    for metric, limits in covenants.items():
        if metric not in metrics.columns:
            continue
        values = metrics[metric].dropna()
        if values.empty:
            continue

        min_val = values.min()
        max_val = values.max()
        avg_val = values.mean()

        if "min" in limits:
            threshold = limits["min"]
            violations = (values < threshold).sum()
            critical = (values < limits.get("critical", threshold * 0.9)).sum()
            status = "OK" if violations == 0 else ("КРИТИЧНО" if critical > 0 else "НАРУШЕНИЕ")
        elif "max" in limits:
            threshold = limits["max"]
            violations = (values > threshold).sum()
            critical = (values > limits.get("critical", threshold * 1.1)).sum()
            status = "OK" if violations == 0 else ("КРИТИЧНО" if critical > 0 else "НАРУШЕНИЕ")
        else:
            violations = 0
            status = "OK"

        results.append({
            "Показатель": metric,
            "Пороговое значение": threshold if "min" in limits or "max" in limits else "—",
            "Среднее": round(avg_val, 2),
            "Минимум/Максимум": round(min_val if "min" in limits else max_val, 2),
            "Нарушений периодов": violations,
            "Статус": status,
        })

    return pd.DataFrame(results)
