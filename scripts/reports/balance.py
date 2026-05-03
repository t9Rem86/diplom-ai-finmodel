"""Баланс (Balance Sheet) — строится нарастающим итогом из ОДДС и ОПУ."""
import pandas as pd
import numpy as np
from typing import Optional


def build_balance(
    pnl: pd.DataFrame,
    cashflow: pd.DataFrame,
    capex_cumulative: pd.Series,
    loan_balance: pd.Series,
    equity_start: float = 0.0,
    da_cumulative: Optional[pd.Series] = None,
    periods: Optional[list] = None,
) -> pd.DataFrame:
    """
    Построить упрощённый баланс.

    Формула: АКТИВЫ = КАПИТАЛ + ОБЯЗАТЕЛЬСТВА

    Активы:
      - Внеоборотные: ОС (CapEx нарастающим итогом - накоп. амортизация)
      - Оборотные: денежные средства + дебиторская задолженность

    Капитал:
      - Уставный капитал + нераспределённая прибыль

    Обязательства:
      - Долгосрочные кредиты
      - Краткосрочная кредиторская задолженность
    """
    if periods is None:
        periods = pnl.columns.tolist()

    bs = pd.DataFrame(index=_balance_rows(), columns=periods, dtype=float).fillna(0.0)

    cash_row = "Остаток на конец периода"
    cash = cashflow.loc[cash_row] if cash_row in cashflow.index else pd.Series(0, index=periods)

    net_income_cum = pnl.loc["Чистая прибыль"].cumsum() if "Чистая прибыль" in pnl.index else pd.Series(0, index=periods)

    if da_cumulative is None:
        da_cum = (-pnl.loc["Амортизация"]).cumsum() if "Амортизация" in pnl.index else pd.Series(0, index=periods)
    else:
        da_cum = da_cumulative.reindex(periods, fill_value=0)

    fixed_assets = (capex_cumulative.reindex(periods, fill_value=0) - da_cum).clip(lower=0)

    receivables = pnl.loc["Выручка (нетто)"] * 0.10 if "Выручка (нетто)" in pnl.index else pd.Series(0, index=periods)

    payables = (-pnl.loc["Себестоимость"]) * 0.08 if "Себестоимость" in pnl.index else pd.Series(0, index=periods)

    total_assets = fixed_assets + cash.reindex(periods, fill_value=0) + receivables

    equity = equity_start + net_income_cum
    debt = loan_balance.reindex(periods, fill_value=0)
    total_liabilities = debt + payables

    bs.loc["АКТИВЫ"] = np.nan
    bs.loc["Внеоборотные активы"] = fixed_assets.values
    bs.loc["  Основные средства (нетто)"] = fixed_assets.values
    bs.loc["Оборотные активы"] = (cash.reindex(periods, fill_value=0) + receivables).values
    bs.loc["  Денежные средства"] = cash.reindex(periods, fill_value=0).values
    bs.loc["  Дебиторская задолженность"] = receivables.values
    bs.loc["ИТОГО АКТИВЫ"] = total_assets.values

    bs.loc["КАПИТАЛ И ОБЯЗАТЕЛЬСТВА"] = np.nan
    bs.loc["Капитал"] = equity.values
    bs.loc["  Уставный капитал"] = equity_start
    bs.loc["  Нераспределённая прибыль"] = net_income_cum.values
    bs.loc["Долгосрочные обязательства"] = debt.values
    bs.loc["  Кредиты банков"] = debt.values
    bs.loc["Краткосрочные обязательства"] = payables.values
    bs.loc["  Кредиторская задолженность"] = payables.values
    bs.loc["ИТОГО ПАССИВЫ"] = (equity + total_liabilities).values

    bs.loc["Проверка (Активы - Пассивы)"] = (total_assets - (equity + total_liabilities)).values

    return bs


def _balance_rows() -> list[str]:
    return [
        "АКТИВЫ",
        "Внеоборотные активы",
        "  Основные средства (нетто)",
        "Оборотные активы",
        "  Денежные средства",
        "  Дебиторская задолженность",
        "ИТОГО АКТИВЫ",
        "КАПИТАЛ И ОБЯЗАТЕЛЬСТВА",
        "Капитал",
        "  Уставный капитал",
        "  Нераспределённая прибыль",
        "Долгосрочные обязательства",
        "  Кредиты банков",
        "Краткосрочные обязательства",
        "  Кредиторская задолженность",
        "ИТОГО ПАССИВЫ",
        "Проверка (Активы - Пассивы)",
    ]


def validate_balance(bs: pd.DataFrame) -> bool:
    """Проверить, что баланс сходится (Активы = Пассивы)."""
    if "Проверка (Активы - Пассивы)" not in bs.index:
        return False
    check = bs.loc["Проверка (Активы - Пассивы)"].abs()
    tolerance = 1.0
    return bool((check < tolerance).all())
