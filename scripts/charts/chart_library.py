"""Библиотека стандартных финансовых графиков для девелоперских проектов."""
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Optional
import json

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

try:
    import plotly.graph_objects as go
    import plotly.express as px
    from plotly.subplots import make_subplots
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

COLORS = {
    "primary": "#1F3864",
    "secondary": "#2E75B6",
    "accent": "#ED7D31",
    "positive": "#70AD47",
    "negative": "#FF0000",
    "neutral": "#7F7F7F",
    "light": "#BDD7EE",
}

CHART_CATALOG = {
    "cashflow_waterfall": "Водопад денежных потоков",
    "revenue_breakdown": "Структура выручки по типам помещений",
    "pnl_dynamics": "Динамика ОПУ (выручка, EBITDA, чистая прибыль)",
    "capex_timeline": "График капитальных вложений",
    "debt_service": "Долговая нагрузка и её обслуживание",
    "dscr_chart": "DSCR по периодам",
    "occupancy_chart": "Динамика заполнения по типам помещений",
    "sensitivity_tornado": "Торнадо-диаграмма чувствительности",
    "scenario_comparison": "Сравнение сценариев (NPV, IRR)",
    "sales_progress": "Темпы продаж и остатки",
    "rent_income": "Доходы от аренды по объектам",
    "balance_structure": "Структура активов и пассивов",
    "irr_npv_profile": "NPV-профиль (зависимость NPV от ставки дисконтирования)",
    "monte_carlo_hist": "Гистограмма Монте-Карло (NPV)",
    "cash_balance": "Остаток денежных средств",
}


def save_chart(fig, path: str | Path, dpi: int = 150) -> Path:
    """Сохранить график matplotlib в файл."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def chart_pnl_dynamics(
    pnl: pd.DataFrame,
    output_path: str | Path,
    title: str = "Финансовые результаты",
    freq_label: str = "Год",
) -> Path:
    """Столбчатый + линейный график ОПУ: выручка, EBITDA, чистая прибыль."""
    if not HAS_MATPLOTLIB:
        raise ImportError("matplotlib не установлен")

    fig, ax1 = plt.subplots(figsize=(14, 6))

    periods = [str(p) for p in pnl.columns]
    x = np.arange(len(periods))
    width = 0.3

    revenue = pnl.loc["Выручка (нетто)"].values / 1e6 if "Выручка (нетто)" in pnl.index else np.zeros(len(periods))
    ebitda = pnl.loc["EBITDA"].values / 1e6 if "EBITDA" in pnl.index else np.zeros(len(periods))
    net = pnl.loc["Чистая прибыль"].values / 1e6 if "Чистая прибыль" in pnl.index else np.zeros(len(periods))

    bars1 = ax1.bar(x - width, revenue, width, label="Выручка", color=COLORS["primary"], alpha=0.85)
    bars2 = ax1.bar(x, ebitda, width, label="EBITDA", color=COLORS["secondary"], alpha=0.85)
    ax1.plot(x + width, net, "o-", color=COLORS["accent"], linewidth=2, label="Чистая прибыль", markersize=6)

    ax1.set_xlabel(freq_label)
    ax1.set_ylabel("млн руб.")
    ax1.set_title(title, fontsize=14, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(periods, rotation=45, ha="right")
    ax1.legend(loc="upper left")
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}"))
    ax1.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    return save_chart(fig, output_path)


def chart_cashflow_waterfall(
    cashflow: pd.DataFrame,
    output_path: str | Path,
    title: str = "Движение денежных средств",
) -> Path:
    """Водопад ОДДС: CFO, CFI, CFF, чистый CF."""
    if not HAS_MATPLOTLIB:
        raise ImportError("matplotlib не установлен")

    rows_map = {
        "CFO": "Чистый CF от операций (CFO)",
        "CFI": "Чистый CF от инвестиций (CFI)",
        "CFF": "Чистый CF от финансирования (CFF)",
    }

    periods = [str(p) for p in cashflow.columns]
    cfo = cashflow.loc[rows_map["CFO"]].values / 1e6 if rows_map["CFO"] in cashflow.index else np.zeros(len(periods))
    cfi = cashflow.loc[rows_map["CFI"]].values / 1e6 if rows_map["CFI"] in cashflow.index else np.zeros(len(periods))
    cff = cashflow.loc[rows_map["CFF"]].values / 1e6 if rows_map["CFF"] in cashflow.index else np.zeros(len(periods))
    net = cfo + cfi + cff

    fig, ax = plt.subplots(figsize=(14, 6))
    x = np.arange(len(periods))
    width = 0.2

    ax.bar(x - 1.5 * width, cfo, width, label="CFO", color=COLORS["positive"], alpha=0.85)
    ax.bar(x - 0.5 * width, cfi, width, label="CFI", color=COLORS["negative"], alpha=0.85)
    ax.bar(x + 0.5 * width, cff, width, label="CFF", color=COLORS["secondary"], alpha=0.85)
    ax.plot(x + 1.5 * width, net, "D-", color=COLORS["primary"], linewidth=2, label="Чистый CF", markersize=7)

    ax.axhline(0, color="black", linewidth=0.8, linestyle="--")
    ax.set_xticks(x)
    ax.set_xticklabels(periods, rotation=45, ha="right")
    ax.set_ylabel("млн руб.")
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    return save_chart(fig, output_path)


def chart_dscr(
    dscr: pd.Series,
    output_path: str | Path,
    threshold: float = 1.20,
    title: str = "DSCR — Коэффициент покрытия долга",
) -> Path:
    """График DSCR с цветовым выделением нарушений."""
    if not HAS_MATPLOTLIB:
        raise ImportError("matplotlib не установлен")

    fig, ax = plt.subplots(figsize=(14, 5))
    periods = [str(p) for p in dscr.index]
    values = dscr.values

    colors = [COLORS["positive"] if v >= threshold else COLORS["negative"] for v in values]
    ax.bar(periods, values, color=colors, alpha=0.85, edgecolor="white")
    ax.axhline(threshold, color=COLORS["accent"], linewidth=2, linestyle="--",
               label=f"Порог {threshold:.2f}x")
    ax.axhline(1.0, color="red", linewidth=1.5, linestyle=":", label="Дефолт 1.00x")

    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.set_ylabel("DSCR, x")
    ax.set_xticks(range(len(periods)))
    ax.set_xticklabels(periods, rotation=45, ha="right")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    return save_chart(fig, output_path)


def chart_occupancy(
    occupancy_by_space: dict[str, pd.Series],
    output_path: str | Path,
    title: str = "Динамика заполнения помещений",
) -> Path:
    """Линейный график заполнения по типам помещений."""
    if not HAS_MATPLOTLIB:
        raise ImportError("matplotlib не установлен")

    fig, ax = plt.subplots(figsize=(14, 5))
    cmap = plt.cm.get_cmap("tab10", len(occupancy_by_space))

    for i, (space_name, occ) in enumerate(occupancy_by_space.items()):
        ax.plot([str(p) for p in occ.index], occ.values * 100,
                label=space_name, color=cmap(i), linewidth=2)

    ax.set_ylabel("Заполнение, %")
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.legend(bbox_to_anchor=(1.01, 1), loc="upper left")
    ax.set_ylim(0, 105)
    ax.grid(alpha=0.3)
    ax.set_xticks(ax.get_xticks()[::max(1, len(ax.get_xticks()) // 12)])
    plt.xticks(rotation=45, ha="right")
    fig.tight_layout()
    return save_chart(fig, output_path)


def chart_sensitivity_tornado(
    tornado_df: pd.DataFrame,
    output_path: str | Path,
    target_metric: str = "NPV",
    title: str = "Анализ чувствительности (Торнадо)",
) -> Path:
    """Горизонтальная торнадо-диаграмма."""
    if not HAS_MATPLOTLIB:
        raise ImportError("matplotlib не установлен")

    df = tornado_df.sort_values("Диапазон влияния", ascending=True).tail(15)

    fig, ax = plt.subplots(figsize=(12, max(6, len(df) * 0.5)))

    low_col = f"Δ {target_metric} (нижний)"
    high_col = f"Δ {target_metric} (верхний)"

    for i, (_, row) in enumerate(df.iterrows()):
        low = row.get(low_col, 0) / 1e6
        high = row.get(high_col, 0) / 1e6
        ax.barh(i, min(low, high), left=min(low, high), color=COLORS["negative"], alpha=0.85, height=0.6)
        ax.barh(i, max(low, high) - min(low, high), left=min(low, high), color=COLORS["positive"], alpha=0.85, height=0.6)

    ax.set_yticks(range(len(df)))
    ax.set_yticklabels(df["Параметр"].tolist())
    ax.axvline(0, color="black", linewidth=1)
    ax.set_xlabel(f"Δ {target_metric}, млн руб.")
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    return save_chart(fig, output_path)


def chart_npv_profile(
    cashflows: pd.Series,
    output_path: str | Path,
    rate_range: tuple = (0.05, 0.40),
    n_points: int = 50,
    freq: str = "M",
    title: str = "NPV-профиль",
) -> Path:
    """График зависимости NPV от ставки дисконтирования."""
    if not HAS_MATPLOTLIB:
        raise ImportError("matplotlib не установлен")

    from scripts.analysis.dcf import calc_npv, calc_irr

    rates = np.linspace(rate_range[0], rate_range[1], n_points)
    npvs = [calc_npv(cashflows, r, freq=freq) / 1e6 for r in rates]
    irr = calc_irr(cashflows, freq=freq)

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(rates * 100, npvs, color=COLORS["primary"], linewidth=2.5)
    ax.axhline(0, color="black", linewidth=1, linestyle="--")
    if 0 < irr < rate_range[1]:
        ax.axvline(irr * 100, color=COLORS["accent"], linewidth=2, linestyle="--",
                   label=f"IRR = {irr*100:.1f}%")
    ax.fill_between(rates * 100, npvs, 0,
                    where=[n > 0 for n in npvs], alpha=0.15, color=COLORS["positive"])
    ax.fill_between(rates * 100, npvs, 0,
                    where=[n < 0 for n in npvs], alpha=0.15, color=COLORS["negative"])
    ax.set_xlabel("Ставка дисконтирования, %")
    ax.set_ylabel("NPV, млн руб.")
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return save_chart(fig, output_path)


def chart_capex_timeline(
    construction_budget: pd.DataFrame,
    output_path: str | Path,
    title: str = "График капитальных вложений",
) -> Path:
    """Стековый столбчатый график CapEx."""
    if not HAS_MATPLOTLIB:
        raise ImportError("matplotlib не установлен")

    rows_to_plot = [r for r in construction_budget.index
                    if r not in ["Итого строительство", "Итого CapEx (с землёй)"]]

    periods = [str(p) for p in construction_budget.columns]
    fig, ax = plt.subplots(figsize=(14, 6))
    colors = [COLORS["primary"], COLORS["secondary"], COLORS["accent"], COLORS["neutral"], COLORS["light"]]
    bottom = np.zeros(len(periods))

    for i, row in enumerate(rows_to_plot[:5]):
        values = construction_budget.loc[row].values / 1e6
        ax.bar(periods, values, bottom=bottom, label=row, color=colors[i % len(colors)], alpha=0.85)
        bottom += values

    ax.set_xlabel("Период")
    ax.set_ylabel("млн руб.")
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.legend(loc="upper right")
    ax.set_xticks(range(len(periods)))
    ax.set_xticklabels(periods, rotation=45, ha="right")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    return save_chart(fig, output_path)


def list_available_charts() -> pd.DataFrame:
    """Вернуть список доступных графиков."""
    return pd.DataFrame(
        [(k, v) for k, v in CHART_CATALOG.items()],
        columns=["Код", "Описание"],
    )
