"""DCF-анализ: NPV, IRR, PBP, MOIC, FCFF, FCFE."""
import pandas as pd
import numpy as np
from scipy.optimize import brentq
from typing import Optional
from dataclasses import dataclass


@dataclass
class DCFResult:
    """Результаты DCF-анализа."""
    npv: float
    irr: float
    pbp_months: Optional[int]
    pbp_discounted_months: Optional[int]
    moic: float
    pi: float
    fcff: pd.Series
    fcfe: pd.Series
    pv_cashflows: pd.Series


def calc_npv(cashflows: pd.Series, discount_rate_annual: float, freq: str = "M") -> float:
    """
    Чистая приведённая стоимость (NPV).

    cashflows : отрицательные — инвестиции, положительные — возвраты
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)
    period_rate = (1 + discount_rate_annual) ** (1 / freq_divisor) - 1

    pv = sum(
        cf / (1 + period_rate) ** i
        for i, cf in enumerate(cashflows)
    )
    return pv


def calc_irr(cashflows: pd.Series, freq: str = "M", max_iter: int = 1000) -> float:
    """
    Внутренняя норма доходности (IRR) — годовая.

    Возвращает -1 если IRR не найден.
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)
    cf = cashflows.values

    if not (any(c < 0 for c in cf) and any(c > 0 for c in cf)):
        return -1.0

    def npv_func(r):
        if r <= -1:
            return float("inf")
        return sum(cf[i] / (1 + r) ** i for i in range(len(cf)))

    try:
        irr_period = brentq(npv_func, -0.999, 10.0, maxiter=max_iter)
        irr_annual = (1 + irr_period) ** freq_divisor - 1
        return irr_annual
    except Exception:
        return -1.0


def calc_pbp(cashflows: pd.Series, discounted: bool = False,
             discount_rate_annual: float = 0.0, freq: str = "M") -> Optional[int]:
    """
    Срок окупаемости (PBP) в периодах.

    Возвращает None если проект не окупается.
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)

    if discounted and discount_rate_annual > 0:
        period_rate = (1 + discount_rate_annual) ** (1 / freq_divisor) - 1
        cf = [cf / (1 + period_rate) ** i for i, cf in enumerate(cashflows)]
    else:
        cf = cashflows.tolist()

    cumulative = 0.0
    for i, c in enumerate(cf):
        cumulative += c
        if cumulative >= 0:
            return i
    return None


def calc_moic(total_invested: float, total_returned: float) -> float:
    """MOIC — Multiple on Invested Capital = Возврат / Инвестиции."""
    return total_returned / total_invested if total_invested else 0


def calc_pi(npv: float, initial_investment: float) -> float:
    """PI — Profitability Index = (NPV + I) / I."""
    return (npv + initial_investment) / initial_investment if initial_investment else 0


def build_fcff(
    ebit: pd.Series,
    tax_rate: float,
    depreciation: pd.Series,
    delta_nwc: pd.Series,
    capex: pd.Series,
) -> pd.Series:
    """
    FCFF = EBIT × (1-T) + D&A - ΔNWC - CapEx
    Free Cash Flow to Firm.
    """
    return (
        ebit * (1 - tax_rate)
        + depreciation.reindex(ebit.index, fill_value=0)
        - delta_nwc.reindex(ebit.index, fill_value=0)
        - capex.reindex(ebit.index, fill_value=0)
    )


def build_fcfe(
    fcff: pd.Series,
    interest: pd.Series,
    tax_rate: float,
    net_borrowing: pd.Series,
) -> pd.Series:
    """
    FCFE = FCFF - Interest × (1-T) + Net Borrowing
    Free Cash Flow to Equity.
    """
    return (
        fcff
        - interest.reindex(fcff.index, fill_value=0) * (1 - tax_rate)
        + net_borrowing.reindex(fcff.index, fill_value=0)
    )


def run_dcf_analysis(
    fcff: pd.Series,
    fcfe: pd.Series,
    equity_cashflows: pd.Series,
    wacc: float,
    cost_of_equity: float,
    freq: str = "M",
    terminal_growth: float = 0.03,
    terminal_method: str = "gordon",
) -> DCFResult:
    """
    Полный DCF-анализ проекта.

    Parameters
    ----------
    wacc             : средневзвешенная стоимость капитала
    cost_of_equity   : стоимость собственного капитала
    terminal_method  : 'gordon' | 'exit_multiple' | 'none'
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)
    period_wacc = (1 + wacc) ** (1 / freq_divisor) - 1

    pv_cashflows = pd.Series(
        [cf / (1 + period_wacc) ** i for i, cf in enumerate(fcff)],
        index=fcff.index,
    )

    terminal_value = 0.0
    if terminal_method == "gordon" and len(fcff) > 0:
        last_fcff = fcff.iloc[-1]
        annual_last = last_fcff * freq_divisor
        if wacc > terminal_growth:
            terminal_value = annual_last * (1 + terminal_growth) / (wacc - terminal_growth)
            pv_terminal = terminal_value / (1 + period_wacc) ** len(fcff)
        else:
            pv_terminal = 0
    else:
        pv_terminal = 0

    npv = pv_cashflows.sum() + pv_terminal

    equity_cf = equity_cashflows if equity_cashflows is not None else fcfe
    irr = calc_irr(equity_cf, freq=freq)
    pbp = calc_pbp(equity_cf, discounted=False, freq=freq)
    dpbp = calc_pbp(equity_cf, discounted=True,
                    discount_rate_annual=cost_of_equity, freq=freq)

    invested = abs(equity_cf[equity_cf < 0].sum())
    returned = equity_cf[equity_cf > 0].sum()
    moic = calc_moic(invested, returned)
    pi = calc_pi(npv, invested)

    return DCFResult(
        npv=npv,
        irr=irr,
        pbp_months=pbp,
        pbp_discounted_months=dpbp,
        moic=moic,
        pi=pi,
        fcff=fcff,
        fcfe=fcfe,
        pv_cashflows=pv_cashflows,
    )


def format_dcf_summary(result: DCFResult, freq: str = "M") -> pd.DataFrame:
    """Форматировать результаты DCF в таблицу для отчёта."""
    freq_label = {"M": "мес.", "Q": "кв.", "Y": "лет"}.get(freq, "пер.")

    rows = {
        "NPV (чистая приведённая стоимость), млн руб.": result.npv / 1_000_000,
        "IRR (внутренняя норма доходности), % годовых": result.irr * 100 if result.irr > 0 else "н/д",
        "Срок окупаемости (простой)": f"{result.pbp_months} {freq_label}" if result.pbp_months else "не окупается",
        "Срок окупаемости (дисконтированный)": f"{result.pbp_discounted_months} {freq_label}" if result.pbp_discounted_months else "не окупается",
        "MOIC (кратность возврата инвестиций)": f"{result.moic:.2f}x",
        "PI (индекс прибыльности)": f"{result.pi:.2f}",
        "Суммарный FCFF, млн руб.": result.fcff.sum() / 1_000_000,
        "Суммарный FCFE, млн руб.": result.fcfe.sum() / 1_000_000,
    }
    return pd.DataFrame.from_dict(rows, orient="index", columns=["Значение"])
