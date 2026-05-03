"""Отчёт о прибылях и убытках (ОПУ / P&L)."""
import pandas as pd
import numpy as np
from typing import Optional


def build_pnl(
    revenue: pd.DataFrame,
    cogs: pd.DataFrame,
    opex: pd.DataFrame,
    interest: pd.Series,
    tax_rate: float = 0.20,
    vat_rate: float = 0.20,
    periods: Optional[list] = None,
) -> pd.DataFrame:
    """
    Построить ОПУ.

    Parameters
    ----------
    revenue : DataFrame  — строки доходов (колонки = периоды)
    cogs    : DataFrame  — себестоимость (прямые затраты)
    opex    : DataFrame  — операционные расходы (косвенные)
    interest: Series     — процентные расходы по периодам
    tax_rate: float      — ставка налога на прибыль
    vat_rate: float      — ставка НДС (для gross/net расчёта)
    periods : list       — метки периодов (опционально)

    Returns
    -------
    DataFrame с полным ОПУ, где каждая строка — статья, колонки — периоды.
    """
    if periods is None:
        periods = revenue.columns.tolist()

    pnl = pd.DataFrame(index=_pnl_rows(), columns=periods, dtype=float).fillna(0.0)

    rev_total = revenue.sum(axis=0)
    rev_gross = rev_total
    rev_net = rev_gross / (1 + vat_rate)
    vat_output = rev_gross - rev_net

    cogs_total = cogs.sum(axis=0)
    opex_total = opex.sum(axis=0)

    gross_profit = rev_net - cogs_total
    ebitda = gross_profit - opex_total
    depreciation = _calc_depreciation(cogs, opex, periods)
    ebit = ebitda - depreciation
    ebt = ebit - interest.reindex(periods, fill_value=0)
    tax = ebt.clip(lower=0) * tax_rate
    net_income = ebt - tax

    pnl.loc["Выручка (брутто, с НДС)"] = rev_gross.values
    pnl.loc["НДС с продаж"] = vat_output.values
    pnl.loc["Выручка (нетто)"] = rev_net.values
    pnl.loc["Себестоимость"] = (-cogs_total).values
    pnl.loc["Валовая прибыль"] = gross_profit.values
    pnl.loc["Операционные расходы"] = (-opex_total).values
    pnl.loc["EBITDA"] = ebitda.values
    pnl.loc["Амортизация"] = (-depreciation).values
    pnl.loc["EBIT"] = ebit.values
    pnl.loc["Процентные расходы"] = (-interest.reindex(periods, fill_value=0)).values
    pnl.loc["EBT (прибыль до налога)"] = ebt.values
    pnl.loc["Налог на прибыль"] = (-tax).values
    pnl.loc["Чистая прибыль"] = net_income.values

    pnl.loc["Рентабельность по выручке, %"] = (net_income / rev_net.replace(0, np.nan) * 100).fillna(0).values
    pnl.loc["EBITDA margin, %"] = (ebitda / rev_net.replace(0, np.nan) * 100).fillna(0).values

    return pnl


def _pnl_rows() -> list[str]:
    return [
        "Выручка (брутто, с НДС)",
        "НДС с продаж",
        "Выручка (нетто)",
        "Себестоимость",
        "Валовая прибыль",
        "Операционные расходы",
        "EBITDA",
        "Амортизация",
        "EBIT",
        "Процентные расходы",
        "EBT (прибыль до налога)",
        "Налог на прибыль",
        "Чистая прибыль",
        "Рентабельность по выручке, %",
        "EBITDA margin, %",
    ]


def _calc_depreciation(cogs: pd.DataFrame, opex: pd.DataFrame, periods: list) -> pd.Series:
    """Приблизительная амортизация — выделяется из себестоимости если есть строка."""
    depr = pd.Series(0.0, index=periods)
    for df in [cogs, opex]:
        amort_rows = [r for r in df.index if "аморт" in str(r).lower() or "deprec" in str(r).lower()]
        for row in amort_rows:
            depr = depr.add(df.loc[row].reindex(periods, fill_value=0), fill_value=0)
    return depr


def aggregate_pnl(pnl_monthly: pd.DataFrame, freq: str = "Q") -> pd.DataFrame:
    """Агрегировать помесячный ОПУ по кварталам ('Q') или годам ('Y')."""
    pnl_t = pnl_monthly.T.copy()
    pnl_t.index = pd.PeriodIndex(pnl_t.index, freq="M")
    if freq == "Q":
        grouped = pnl_t.resample("Q").sum()
    else:
        grouped = pnl_t.resample("Y").sum()
    pnl_pct_rows = [r for r in pnl_monthly.index if "%" in str(r)]
    result = grouped.T
    for row in pnl_pct_rows:
        if row in result.index:
            pass
    return result


def detail_by_space(
    revenue_by_space: pd.DataFrame,
    cost_by_space: pd.DataFrame,
    periods: list,
) -> pd.DataFrame:
    """
    Детализация ОПУ по помещениям / группам помещений.

    revenue_by_space : MultiIndex (space, metric) x periods
    cost_by_space    : MultiIndex (space, metric) x periods
    """
    spaces = revenue_by_space.index.get_level_values(0).unique()
    frames = []
    for space in spaces:
        rev = revenue_by_space.loc[space].sum(axis=0) if space in revenue_by_space.index else pd.Series(0, index=periods)
        cost = cost_by_space.loc[space].sum(axis=0) if space in cost_by_space.index else pd.Series(0, index=periods)
        gp = rev - cost
        margin = (gp / rev.replace(0, np.nan) * 100).fillna(0)
        frame = pd.DataFrame({
            "Выручка": rev,
            "Затраты": cost,
            "Валовая прибыль": gp,
            "Маржа, %": margin,
        }).T
        frame.index = pd.MultiIndex.from_tuples([(space, i) for i in frame.index])
        frames.append(frame)
    return pd.concat(frames) if frames else pd.DataFrame()
