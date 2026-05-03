"""Планирование затрат на земельный участок и строительство здания."""
import pandas as pd
import numpy as np
from typing import Optional


def build_construction_budget(
    land_cost: float,
    land_acquisition_date: str,
    construction_total: float,
    construction_start: str,
    construction_months: int,
    disbursement_profile: Optional[pd.Series] = None,
    soft_costs_rate: float = 0.10,
    contingency_rate: float = 0.05,
    annual_inflation: float = 0.08,
    freq: str = "M",
) -> pd.DataFrame:
    """
    Построить бюджет строительства.

    Parameters
    ----------
    land_cost             : стоимость земельного участка
    construction_total    : сметная стоимость СМР (в ценах начала строительства)
    disbursement_profile  : профиль выборки (Series, сумма = 1.0)
    soft_costs_rate       : накладные расходы (проектирование, надзор, %) от СМР
    contingency_rate      : резерв непредвиденных расходов (%)
    annual_inflation      : строительная инфляция (% в год)
    """
    idx = pd.period_range(construction_start, periods=construction_months, freq=freq)

    if disbursement_profile is None:
        disbursement_profile = _default_s_curve(construction_months, idx)
    else:
        disbursement_profile = disbursement_profile.reindex(idx, fill_value=0)
        if disbursement_profile.sum() > 0:
            disbursement_profile = disbursement_profile / disbursement_profile.sum()

    monthly_inflation = (1 + annual_inflation) ** (1 / 12) - 1

    smr = pd.Series(0.0, index=idx)
    for i in range(construction_months):
        smr.iloc[i] = construction_total * disbursement_profile.iloc[i] * (1 + monthly_inflation) ** i

    soft = smr * soft_costs_rate
    contingency = (smr + soft) * contingency_rate

    total_construction = smr + soft + contingency

    land_series = pd.Series(0.0, index=idx)
    land_date = pd.Period(land_acquisition_date, freq=freq)
    if land_date in idx:
        land_series[land_date] = land_cost

    df = pd.DataFrame({
        "Земельный участок": land_series,
        "СМР (строительно-монтажные работы)": smr,
        "Накладные расходы (проектирование, надзор)": soft,
        "Резерв непредвиденных расходов": contingency,
        "Итого строительство": total_construction,
        "Итого CapEx (с землёй)": total_construction + land_series,
    })

    df.index.name = "Период"
    return df.T


def _default_s_curve(months: int, idx) -> pd.Series:
    """S-образная кривая выборки кредита (типовой профиль строительства)."""
    t = np.linspace(0, 1, months)
    s = 1 / (1 + np.exp(-10 * (t - 0.5)))
    profile = np.diff(s, prepend=s[0] * 0.5)
    profile = np.abs(profile)
    profile = profile / profile.sum()
    return pd.Series(profile, index=idx)


def capex_cumulative(construction_budget: pd.DataFrame) -> pd.Series:
    """Накопленный CapEx нарастающим итогом."""
    total_row = "Итого CapEx (с землёй)"
    if total_row in construction_budget.index:
        return construction_budget.loc[total_row].cumsum()
    return construction_budget.sum(axis=0).cumsum()


def calc_depreciation_schedule(
    initial_value: float,
    useful_life_years: int,
    start_date: str,
    method: str = "straight_line",
    periods: int = 120,
    freq: str = "M",
) -> pd.Series:
    """
    График амортизации.

    Parameters
    ----------
    method : 'straight_line' (линейный) | 'accelerated' (ускоренный 2x)
    """
    idx = pd.period_range(start_date, periods=periods, freq=freq)
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)
    total_periods = useful_life_years * freq_divisor

    da = pd.Series(0.0, index=idx)

    if method == "straight_line":
        period_da = initial_value / total_periods
        for i in range(min(total_periods, periods)):
            da.iloc[i] = period_da

    elif method == "accelerated":
        book_value = initial_value
        rate = 2 / total_periods
        for i in range(min(total_periods, periods)):
            da.iloc[i] = book_value * rate
            book_value -= da.iloc[i]
            if book_value < 0:
                break

    return da
