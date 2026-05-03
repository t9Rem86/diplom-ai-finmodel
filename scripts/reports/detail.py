"""Детализация финансовых показателей по помещениям / группам / статьям затрат."""
import pandas as pd
import numpy as np
from typing import Optional


def detail_by_space(
    spaces: pd.DataFrame,
    revenue_by_space: dict[str, pd.Series],
    cost_by_space: dict[str, pd.Series],
    periods: list,
) -> pd.DataFrame:
    """
    Детализация ОПУ по каждому помещению или группе помещений.

    Parameters
    ----------
    spaces            : DataFrame с колонками [name, type, group, area]
    revenue_by_space  : {space_name: Series(periods)}
    cost_by_space     : {space_name: Series(periods)}

    Returns
    -------
    MultiIndex DataFrame: уровень 0 = помещение, уровень 1 = статья
    """
    frames = []
    for _, row in spaces.iterrows():
        name = str(row.get("name", row.iloc[0]))
        area = float(row.get("area", 0) or 0)
        rev = revenue_by_space.get(name, pd.Series(0.0, index=periods))
        cost = cost_by_space.get(name, pd.Series(0.0, index=periods))
        gp = rev - cost
        margin = (gp / rev.replace(0, np.nan) * 100).fillna(0)
        rev_sqm = (rev / area).fillna(0) if area > 0 else pd.Series(0.0, index=periods)

        block = pd.DataFrame(
            {p: [rev[p], cost[p], gp[p], margin[p], rev_sqm[p]] for p in periods},
            index=pd.MultiIndex.from_tuples(
                [(name, m) for m in ["Выручка", "Затраты", "Валовая прибыль", "Маржа, %", "Выручка/кв.м."]],
            ),
        )
        frames.append(block)

    if not frames:
        return pd.DataFrame()
    return pd.concat(frames)


def detail_by_cost_item(
    cost_items: pd.DataFrame,
    periods: list,
    group_col: str = "group",
    amount_cols: Optional[list] = None,
) -> pd.DataFrame:
    """
    Детализация затрат по статьям и группам.

    cost_items : DataFrame — строки = статьи затрат, колонки = периоды + мета
    """
    if amount_cols is None:
        amount_cols = [c for c in cost_items.columns if c in periods]

    if not amount_cols:
        return pd.DataFrame()

    result = cost_items.copy()
    if group_col in result.columns:
        result = result.groupby(group_col)[amount_cols].sum()
        result.loc["ИТОГО"] = result.sum()
    else:
        result = result[amount_cols]
        result.loc["ИТОГО"] = result.sum()

    result["ИТОГО за период"] = result[amount_cols].sum(axis=1)
    return result


def detail_sqm_plan(
    spaces: pd.DataFrame,
    occupancy_by_space: dict[str, pd.Series],
    rent_rate_by_space: dict[str, pd.Series],
    periods: list,
) -> pd.DataFrame:
    """
    Детализация плана аренды в разрезе кв.м.:
    - Арендуемая площадь по периодам
    - Ставка аренды за кв.м.
    - Выручка = площадь × ставка × заполнение
    """
    rows = []
    for _, space in spaces.iterrows():
        name = str(space.get("name", space.iloc[0]))
        area = float(space.get("area", 0) or 0)
        occ = occupancy_by_space.get(name, pd.Series(1.0, index=periods))
        rate = rent_rate_by_space.get(name, pd.Series(0.0, index=periods))
        rented_area = area * occ
        revenue = rented_area * rate
        for p in periods:
            rows.append({
                "Помещение": name,
                "Период": p,
                "Общая площадь, кв.м.": area,
                "Заполнение, %": occ.get(p, 0) * 100,
                "Арендованная площадь, кв.м.": rented_area.get(p, 0),
                "Ставка аренды, руб/кв.м./мес.": rate.get(p, 0),
                "Выручка от аренды, руб.": revenue.get(p, 0),
            })
    return pd.DataFrame(rows)


def pivot_detail(detail_df: pd.DataFrame, value_col: str = "Выручка от аренды, руб.") -> pd.DataFrame:
    """Свернуть детализацию в сводную таблицу: строки = помещения, колонки = периоды."""
    return detail_df.pivot_table(
        index="Помещение",
        columns="Период",
        values=value_col,
        aggfunc="sum",
        fill_value=0,
    )
