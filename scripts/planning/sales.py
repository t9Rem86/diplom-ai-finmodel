"""Планирование продаж: строительная стадия, эскроу-счета, готовые площади."""
import pandas as pd
import numpy as np
from typing import Optional


def build_sales_plan(
    spaces: pd.DataFrame,
    price_per_sqm: dict[str, float],
    sales_schedule: dict[str, pd.Series],
    price_growth: dict[str, float] = None,
    start_date: str = "2024-01",
    vat_rate: float = 0.20,
    use_escrow: bool = True,
) -> pd.DataFrame:
    """
    Построить план продаж площадей.

    Parameters
    ----------
    spaces         : DataFrame [name, type, group, area, count]
    price_per_sqm  : {space_name: цена за кв.м. или за единицу}
    sales_schedule : {space_name: Series(период -> доля проданных)}
    price_growth   : {space_name: годовой темп роста цены}
    use_escrow     : учитывать задержку раскрытия эскроу-счетов

    Returns
    -------
    DataFrame: строки = статьи, колонки = периоды
    """
    if price_growth is None:
        price_growth = {}

    all_periods = set()
    for s in sales_schedule.values():
        all_periods.update(s.index.tolist())
    periods = sorted(all_periods)

    rows = {}
    for _, space in spaces.iterrows():
        name = str(space.get("name", space.iloc[0]))
        area = float(space.get("area", 0) or 0)
        count = float(space.get("count", 1) or 1)
        base_price = price_per_sqm.get(name, 0)
        schedule = sales_schedule.get(name, pd.Series(0, index=periods))
        growth = price_growth.get(name, 0)

        monthly_growth = (1 + growth) ** (1 / 12) - 1
        prices = pd.Series(
            [base_price * (1 + monthly_growth) ** i for i in range(len(periods))],
            index=periods,
        )

        units_sold = schedule * count
        revenue_gross = units_sold * prices * area
        revenue_net = revenue_gross / (1 + vat_rate)
        vat_amount = revenue_gross - revenue_net

        rows[f"{name} - Продажи (ед.)"] = units_sold
        rows[f"{name} - Выручка (брутто)"] = revenue_gross
        rows[f"{name} - НДС"] = vat_amount
        rows[f"{name} - Выручка (нетто)"] = revenue_net

    result = pd.DataFrame(rows).T
    result.columns = periods
    return result


def build_escrow_cashflow(
    sales_revenue: pd.Series,
    construction_end_period: int,
    escrow_release_lag: int = 1,
) -> pd.DataFrame:
    """
    Моделирование денежных потоков через эскроу-счета.

    Деньги от покупателей поступают на эскроу и разблокируются
    после ввода объекта в эксплуатацию (+ лаг на раскрытие).

    Parameters
    ----------
    sales_revenue         : Series — плановые поступления от продаж
    construction_end_period: индекс периода ввода в эксплуатацию
    escrow_release_lag    : количество периодов после ввода до раскрытия
    """
    periods = sales_revenue.index
    escrow_balance = pd.Series(0.0, index=periods)
    cash_received = pd.Series(0.0, index=periods)

    release_period = construction_end_period + escrow_release_lag

    for i, period in enumerate(periods):
        if i < release_period:
            escrow_balance.iloc[i] = sales_revenue.iloc[:i + 1].sum()
        else:
            if i == release_period:
                cash_received.iloc[i] = escrow_balance.iloc[i - 1] + sales_revenue.iloc[i]
            else:
                cash_received.iloc[i] = sales_revenue.iloc[i]
            escrow_balance.iloc[i] = 0

    return pd.DataFrame({
        "Поступления на эскроу": sales_revenue,
        "Остаток на эскроу": escrow_balance,
        "Раскрытие эскроу (cash in)": cash_received,
    })


def sales_by_space_type(
    sales_plan: pd.DataFrame,
    space_types: dict[str, str],
) -> pd.DataFrame:
    """Агрегировать продажи по типам помещений."""
    type_groups = {}
    for row in sales_plan.index:
        space_name = row.split(" - ")[0]
        space_type = space_types.get(space_name, "Прочее")
        if space_type not in type_groups:
            type_groups[space_type] = []
        type_groups[space_type].append(row)

    aggregated = {}
    for stype, rows in type_groups.items():
        metric_rows = [r for r in rows if "Выручка (нетто)" in r]
        if metric_rows:
            aggregated[f"{stype} - Выручка"] = sales_plan.loc[metric_rows].sum()

    return pd.DataFrame(aggregated).T if aggregated else pd.DataFrame()
