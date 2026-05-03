"""Планирование аренды: ставки, заполнение, коммунальные услуги, индексация."""
import pandas as pd
import numpy as np
from typing import Optional


def build_rent_plan(
    spaces: pd.DataFrame,
    rent_rates: dict[str, float],
    occupancy_schedule: dict[str, pd.Series],
    annual_indexation: dict[str, float] = None,
    operating_expenses_per_sqm: dict[str, float] = None,
    start_date: str = "2024-01",
    periods: int = 120,
    freq: str = "M",
    vat_rate: float = 0.20,
    include_utilities: bool = True,
) -> pd.DataFrame:
    """
    Построить план аренды с раздельным учётом арендной платы и КУ.

    Parameters
    ----------
    spaces                    : DataFrame [name, type, group, area]
    rent_rates                : {space_name: ставка руб/кв.м./мес}
    occupancy_schedule        : {space_name: Series(период -> коэф. заполнения 0..1)}
    annual_indexation         : {space_name: годовой % роста ставки}
    operating_expenses_per_sqm: {space_name: коммунальные расходы руб/кв.м./мес}
    """
    if annual_indexation is None:
        annual_indexation = {}
    if operating_expenses_per_sqm is None:
        operating_expenses_per_sqm = {}

    idx = pd.period_range(start_date, periods=periods, freq=freq)
    monthly_growth = {
        k: (1 + v) ** (1 / 12) - 1
        for k, v in annual_indexation.items()
    }

    rows = {}
    for _, space in spaces.iterrows():
        name = str(space.get("name", space.iloc[0]))
        area = float(space.get("area", 0) or 0)
        base_rate = rent_rates.get(name, 0)
        occ = occupancy_schedule.get(name, pd.Series(1.0, index=idx)).reindex(idx, fill_value=0)
        growth = monthly_growth.get(name, 0)
        util_rate = operating_expenses_per_sqm.get(name, 0)

        rates = pd.Series(
            [base_rate * (1 + growth) ** i for i in range(len(idx))],
            index=idx,
        )

        rented_area = area * occ
        rent_revenue = rented_area * rates
        utilities = rented_area * util_rate if include_utilities else pd.Series(0.0, index=idx)
        total_gross = rent_revenue + utilities
        vat = total_gross * vat_rate / (1 + vat_rate)
        total_net = total_gross - vat

        rows[f"{name} - Площадь арендованная, кв.м."] = rented_area
        rows[f"{name} - Коэф. заполнения, %"] = occ * 100
        rows[f"{name} - Ставка аренды, руб/кв.м."] = rates
        rows[f"{name} - Арендная плата"] = rent_revenue
        rows[f"{name} - Коммунальные услуги"] = utilities
        rows[f"{name} - Выручка (брутто)"] = total_gross
        rows[f"{name} - НДС"] = vat
        rows[f"{name} - Выручка (нетто)"] = total_net

    result = pd.DataFrame(rows).T
    result.columns = idx
    return result


def calc_noi(
    rent_revenue_net: pd.Series,
    operating_costs: pd.Series,
) -> pd.Series:
    """
    NOI — Net Operating Income.
    NOI = Выручка от аренды (нетто) - Операционные расходы
    """
    return rent_revenue_net - operating_costs.reindex(rent_revenue_net.index, fill_value=0)


def calc_cap_rate(noi_annual: float, property_value: float) -> float:
    """Ставка капитализации = NOI / Стоимость объекта."""
    return noi_annual / property_value if property_value else 0


def occupancy_ramp_up(
    target_occupancy: float,
    ramp_up_months: int,
    start_date: str,
    total_periods: int,
    freq: str = "M",
    curve: str = "linear",
) -> pd.Series:
    """
    Построить кривую набора заполнения (ramp-up).

    Parameters
    ----------
    target_occupancy : целевое заполнение (0..1)
    ramp_up_months   : количество месяцев выхода на целевое заполнение
    curve            : 'linear' | 'exponential' | 'step'
    """
    idx = pd.period_range(start_date, periods=total_periods, freq=freq)
    occ = pd.Series(0.0, index=idx)

    for i in range(total_periods):
        if i >= ramp_up_months:
            occ.iloc[i] = target_occupancy
        elif curve == "linear":
            occ.iloc[i] = target_occupancy * (i / ramp_up_months)
        elif curve == "exponential":
            occ.iloc[i] = target_occupancy * (1 - np.exp(-3 * i / ramp_up_months))
        elif curve == "step":
            occ.iloc[i] = target_occupancy if i >= ramp_up_months // 2 else 0

    return occ


def discount_rent_incentives(
    base_rent: pd.Series,
    discount_periods: int,
    discount_rate: float = 0.5,
    free_rent_periods: int = 0,
) -> pd.Series:
    """
    Применить арендные стимулы: скидка на первые месяцы и rent-free период.

    Parameters
    ----------
    discount_rate    : скидка (0.5 = 50%)
    free_rent_periods: количество месяцев без арендной платы
    """
    adjusted = base_rent.copy().astype(float)
    for i in range(min(free_rent_periods, len(adjusted))):
        adjusted.iloc[i] = 0.0
    for i in range(free_rent_periods, min(free_rent_periods + discount_periods, len(adjusted))):
        adjusted.iloc[i] *= (1 - discount_rate)
    return adjusted
