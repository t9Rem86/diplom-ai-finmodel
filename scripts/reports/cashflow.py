"""Отчёт о движении денежных средств (ОДДС / Cash Flow Statement)."""
import pandas as pd
import numpy as np
from typing import Optional


def build_cashflow(
    operating_inflows: pd.DataFrame,
    operating_outflows: pd.DataFrame,
    capex: pd.DataFrame,
    loan_draws: pd.Series,
    loan_repayments: pd.Series,
    interest_paid: pd.Series,
    equity_injections: pd.Series,
    dividends: pd.Series,
    opening_cash: float = 0.0,
    periods: Optional[list] = None,
) -> pd.DataFrame:
    """
    Построить ОДДС косвенным методом.

    Разделы:
    I.  Операционная деятельность
    II. Инвестиционная деятельность (CapEx)
    III.Финансовая деятельность (кредиты, собственный капитал)
    """
    if periods is None:
        periods = operating_inflows.columns.tolist()

    def _to_series(x):
        if isinstance(x, pd.Series):
            return x.reindex(periods, fill_value=0)
        return pd.Series(0.0, index=periods)

    op_in = operating_inflows.sum(axis=0).reindex(periods, fill_value=0)
    op_out = operating_outflows.sum(axis=0).reindex(periods, fill_value=0)
    capex_total = capex.sum(axis=0).reindex(periods, fill_value=0)
    loan_draws_s = _to_series(loan_draws)
    loan_rep_s = _to_series(loan_repayments)
    interest_s = _to_series(interest_paid)
    equity_s = _to_series(equity_injections)
    div_s = _to_series(dividends)

    cfo = op_in - op_out
    cfi = -capex_total
    cff = loan_draws_s - loan_rep_s - interest_s + equity_s - div_s
    net_cf = cfo + cfi + cff

    cash = pd.Series(0.0, index=periods)
    cash.iloc[0] = opening_cash + net_cf.iloc[0]
    for i in range(1, len(periods)):
        cash.iloc[i] = cash.iloc[i - 1] + net_cf.iloc[i]

    rows = {
        "I. ОПЕРАЦИОННАЯ ДЕЯТЕЛЬНОСТЬ": pd.Series(np.nan, index=periods),
        "Поступления от операций": op_in,
        "Выплаты по операциям": -op_out,
        "Чистый CF от операций (CFO)": cfo,
        "": pd.Series(np.nan, index=periods),
        "II. ИНВЕСТИЦИОННАЯ ДЕЯТЕЛЬНОСТЬ": pd.Series(np.nan, index=periods),
        "Капитальные вложения (CapEx)": -capex_total,
        "Чистый CF от инвестиций (CFI)": cfi,
        " ": pd.Series(np.nan, index=periods),
        "III. ФИНАНСОВАЯ ДЕЯТЕЛЬНОСТЬ": pd.Series(np.nan, index=periods),
        "Получение кредитов": loan_draws_s,
        "Погашение кредитов": -loan_rep_s,
        "Выплата процентов": -interest_s,
        "Взносы акционеров": equity_s,
        "Дивиденды": -div_s,
        "Чистый CF от финансирования (CFF)": cff,
        "  ": pd.Series(np.nan, index=periods),
        "Чистое изменение денежных средств": net_cf,
        "Остаток на начало периода": pd.Series([opening_cash] + cash.iloc[:-1].tolist(), index=periods),
        "Остаток на конец периода": cash,
    }

    cf = pd.DataFrame(rows).T
    cf.columns = periods
    return cf


def calc_cfads(cfo: pd.Series, capex_maintenance: pd.Series) -> pd.Series:
    """
    CFADS — Cash Flow Available for Debt Service.
    CFADS = CFO - Capex на поддержание
    """
    return cfo - capex_maintenance.reindex(cfo.index, fill_value=0)


def calc_fcff(ebit: pd.Series, tax_rate: float, da: pd.Series,
              delta_nwc: pd.Series, capex: pd.Series) -> pd.Series:
    """
    FCFF = EBIT × (1 - T) + D&A - ΔNWC - CapEx
    Свободный денежный поток фирмы.
    """
    return ebit * (1 - tax_rate) + da - delta_nwc - capex


def calc_fcfe(fcff: pd.Series, interest: pd.Series, tax_rate: float,
              debt_change: pd.Series) -> pd.Series:
    """
    FCFE = FCFF - Interest × (1-T) + ΔDebt
    Свободный денежный поток на собственный капитал.
    """
    return fcff - interest * (1 - tax_rate) + debt_change


def build_cashflow_from_pnl(
    pnl: pd.DataFrame,
    capex: pd.Series,
    loan_draws: pd.Series,
    loan_repayments: pd.Series,
    equity_injections: pd.Series,
    dividends: pd.Series,
    delta_nwc: Optional[pd.Series] = None,
    opening_cash: float = 0.0,
) -> pd.DataFrame:
    """
    Построить ОДДС косвенным методом из ОПУ.
    Используется когда прямые данные недоступны.
    """
    periods = pnl.columns.tolist()

    net_income = pnl.loc["Чистая прибыль"] if "Чистая прибыль" in pnl.index else pd.Series(0, index=periods)
    da = (-pnl.loc["Амортизация"]) if "Амортизация" in pnl.index else pd.Series(0, index=periods)
    interest = (-pnl.loc["Процентные расходы"]) if "Процентные расходы" in pnl.index else pd.Series(0, index=periods)

    if delta_nwc is None:
        delta_nwc = pd.Series(0.0, index=periods)

    cfo = net_income + da - delta_nwc.reindex(periods, fill_value=0)

    return build_cashflow(
        operating_inflows=pd.DataFrame([cfo + delta_nwc.reindex(periods, fill_value=0)], index=["Поступления"]),
        operating_outflows=pd.DataFrame([delta_nwc.reindex(periods, fill_value=0).clip(lower=0)], index=["Изменение ОК"]),
        capex=pd.DataFrame([capex.reindex(periods, fill_value=0)], index=["CapEx"]),
        loan_draws=loan_draws,
        loan_repayments=loan_repayments,
        interest_paid=interest,
        equity_injections=equity_injections,
        dividends=dividends,
        opening_cash=opening_cash,
        periods=periods,
    )
