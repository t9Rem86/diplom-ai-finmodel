# -*- coding: utf-8 -*-
"""
Демонстрационный запуск агента на тестовых данных проекта «Речной парк».
Выполняет полный пайплайн: парсинг → расчёты → отчёты → графики → анализ.
"""
import sys
import warnings
warnings.filterwarnings("ignore")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from scripts.excel_parser import parse_excel, extract_spaces, extract_timeline
from scripts.planning.construction import build_construction_budget, capex_cumulative, calc_depreciation_schedule
from scripts.planning.credit import auto_select_loan, build_loan_schedule, summarize_loan
from scripts.planning.rent import build_rent_plan, occupancy_ramp_up
from scripts.planning.taxes import calc_income_tax, calc_property_tax, calc_land_tax
from scripts.planning.inflation import build_inflation_index
from scripts.reports.pnl import build_pnl
from scripts.reports.cashflow import build_cashflow, calc_fcff, calc_fcfe
from scripts.reports.balance import build_balance, validate_balance
from scripts.analysis.dcf import run_dcf_analysis, format_dcf_summary, build_fcff as dcf_fcff
from scripts.analysis.bank_metrics import calc_cfads, calc_dscr, calc_td_ebitda, check_covenants
from scripts.analysis.sensitivity import scenario_analysis
from scripts.analysis.valuation import cap_rate_valuation, dcf_valuation
from scripts.charts.chart_library import (
    chart_pnl_dynamics, chart_cashflow_waterfall,
    chart_dscr, chart_capex_timeline, chart_npv_profile,
)
from scripts.reports.export import export_to_excel

SEP = "─" * 60


def hdr(title):
    print(f"\n{SEP}\n  {title}\n{SEP}")


# ─────────────────────────────────────────────
# 1. ПАРСИНГ EXCEL
# ─────────────────────────────────────────────
hdr("1. Загрузка Excel-файла")
data = parse_excel(ROOT / "data/uploads/test_project.xlsx")
spaces_df = extract_spaces(data)
print(f"Помещений: {len(spaces_df)} типов")
show_cols = [c for c in ["name","type","area","count"] if c in spaces_df.columns]
if not show_cols:
    show_cols = spaces_df.columns[:4].tolist()
print(spaces_df[show_cols].to_string(index=False))

# ─────────────────────────────────────────────
# 2. ПАРАМЕТРЫ И ГОРИЗОНТ
# ─────────────────────────────────────────────
START_CONSTR = "2024-01"
START_OPS    = "2026-01"
MONTHS_CONSTR = 24
MONTHS_MODEL  = 120    # 10 лет операционной деятельности

constr_idx = pd.period_range(START_CONSTR, periods=MONTHS_CONSTR, freq="M")
ops_idx    = pd.period_range(START_OPS,    periods=MONTHS_MODEL,  freq="M")

# ─────────────────────────────────────────────
# 3. СТРОИТЕЛЬНЫЙ БЮДЖЕТ
# ─────────────────────────────────────────────
hdr("2. Строительный бюджет (CapEx)")
constr_budget = build_construction_budget(
    land_cost=300_000_000,
    land_acquisition_date="2024-01",
    construction_total=1_800_000_000,
    construction_start=START_CONSTR,
    construction_months=MONTHS_CONSTR,
    soft_costs_rate=0.10,
    contingency_rate=0.05,
    annual_inflation=0.08,
)
capex_total = constr_budget.loc["Итого CapEx (с землёй)"].sum()
print(f"Итого CapEx: {capex_total/1e6:.1f} млн руб.")
for row in constr_budget.index:
    val = constr_budget.loc[row].sum()
    if val > 0:
        print(f"  {row}: {val/1e6:.1f} млн руб.")

# ─────────────────────────────────────────────
# 4. АВТОПОДБОР КРЕДИТА
# ─────────────────────────────────────────────
hdr("3. Кредитование (автоподбор)")
capex_series = constr_budget.loc["Итого CapEx (с землёй)"]
loan = auto_select_loan(
    capex_timeline=capex_series,
    equity_ratio=0.30,
    key_rate=0.16,
    spread_bps=200,
    grace_years=2,
    max_term_years=10,
)
print(f"Сумма кредита: {loan.amount/1e6:.1f} млн руб.")
print(f"Ставка: {loan.annual_rate*100:.1f}%")
print(f"Срок: {loan.term_months} мес. (льготный период: {loan.grace_months} мес.)")

schedule = build_loan_schedule(loan)
summary_loan = summarize_loan(schedule)
print(f"Итого проценты: {summary_loan.total_interest/1e6:.1f} млн руб.")
print(f"Эффективная ставка: {summary_loan.effective_rate*100:.1f}%")

interest_ops = schedule["Проценты"].reindex(ops_idx, fill_value=0)
repayment_ops = schedule["Погашение"].reindex(ops_idx, fill_value=0)
debt_balance_ops = schedule["Долг (конец)"].reindex(ops_idx, fill_value=0)

# ─────────────────────────────────────────────
# 5. ПЛАН АРЕНДЫ
# ─────────────────────────────────────────────
hdr("4. План аренды (коммерция + паркинг)")
occ_comm = occupancy_ramp_up(0.95, 12, START_OPS, MONTHS_MODEL, curve="linear")
occ_park = occupancy_ramp_up(0.80, 18, START_OPS, MONTHS_MODEL, curve="linear")

spaces_rent = pd.DataFrame({
    "name":  ["Коммерция 1 эт.", "Паркинг"],
    "type":  ["Коммерция", "Паркинг"],
    "area":  [2500, 200 * 25],   # паркинг: 200 мест × 25 кв.м.
})
rent_plan = build_rent_plan(
    spaces=spaces_rent,
    rent_rates={"Коммерция 1 эт.": 1500, "Паркинг": 200},
    occupancy_schedule={"Коммерция 1 эт.": occ_comm, "Паркинг": occ_park},
    annual_indexation={"Коммерция 1 эт.": 0.087, "Паркинг": 0.07},
    operating_expenses_per_sqm={"Коммерция 1 эт.": 300},
    start_date=START_OPS,
    periods=MONTHS_MODEL,
)
rent_revenue_net = sum(
    rent_plan.loc[r] for r in rent_plan.index if "Выручка (нетто)" in r
)
print(f"Выручка от аренды (нетто), год 1: {rent_revenue_net[:12].sum()/1e6:.1f} млн руб.")
print(f"Выручка от аренды (нетто), год 5: {rent_revenue_net[48:60].sum()/1e6:.1f} млн руб.")

# ─────────────────────────────────────────────
# 6. ПРОДАЖИ (упрощённо)
# ─────────────────────────────────────────────
hdr("5. Продажи квартир")
# Общая выручка от продаж (поступает через эскроу при вводе)
total_sales_revenue = (
    130 * 45  * 180_000 +   # 1-комн.
    100 * 70  * 175_000 +   # 2-комн.
     30 * 100 * 165_000 +   # 3-комн.
    100 *      900_000       # паркинг продажа (100 мест)
)
# Поступления: 60% во время строительства (эскроу), 40% после ввода
sales_constr = pd.Series(0.0, index=ops_idx)
sales_constr.iloc[0] = total_sales_revenue * 0.60   # раскрытие эскроу при вводе
sales_constr.iloc[1:13] = total_sales_revenue * 0.40 / 12  # продажи после ввода
print(f"Итого выручка от продаж: {total_sales_revenue/1e6:.1f} млн руб.")

# ─────────────────────────────────────────────
# 7. ОПЕРАЦИОННЫЕ РАСХОДЫ
# ─────────────────────────────────────────────
opex_monthly = pd.Series(930_000.0, index=ops_idx)  # базовые OpEx
for i in range(len(ops_idx)):
    opex_monthly.iloc[i] *= (1.007) ** i  # индексация ~8.7%/год

# ─────────────────────────────────────────────
# 8. НАЛОГИ
# ─────────────────────────────────────────────
prop_tax = calc_property_tax(
    fixed_assets_value=pd.Series(capex_total * 0.9, index=ops_idx),
    tax_rate=0.005,
)
land_tax = calc_land_tax(
    cadastral_value=150_000_000,
    tax_rate=0.015,
    periods=MONTHS_MODEL,
    freq="M",
    start_date=START_OPS,
)

# ─────────────────────────────────────────────
# 9. ОПУ
# ─────────────────────────────────────────────
hdr("6. Отчёт о прибылях и убытках (ОПУ)")
revenue_df = pd.DataFrame(
    [rent_revenue_net.values + sales_constr.values],
    index=["Выручка"],
    columns=ops_idx,
)
cogs_df = pd.DataFrame(
    [(prop_tax + land_tax).values],
    index=["Налоги на имущество/землю"],
    columns=ops_idx,
)
opex_df = pd.DataFrame(
    [opex_monthly.values],
    index=["Операционные расходы"],
    columns=ops_idx,
)

pnl = build_pnl(
    revenue=revenue_df,
    cogs=cogs_df,
    opex=opex_df,
    interest=interest_ops,
    tax_rate=0.20,
    vat_rate=0.20,
    periods=ops_idx.tolist(),
)

# Годовая агрегация
pnl_annual = pnl.T.resample("Y").sum().T
years = [str(y) for y in pnl_annual.columns]
print(f"{'Показатель':<30} " + "  ".join(f"{y:>10}" for y in years[:5]))
print("─" * 82)
for row in ["Выручка (нетто)", "EBITDA", "Чистая прибыль"]:
    if row in pnl_annual.index:
        vals = pnl_annual.loc[row].values[:5] / 1e6
        print(f"{row:<30} " + "  ".join(f"{v:>9.1f}м" for v in vals))

# ─────────────────────────────────────────────
# 10. ОДДС
# ─────────────────────────────────────────────
hdr("7. Отчёт о движении денежных средств")
cashflow = build_cashflow(
    operating_inflows=revenue_df,
    operating_outflows=pd.DataFrame([opex_monthly.values], index=["OpEx"], columns=ops_idx),
    capex=pd.DataFrame(np.zeros((1, MONTHS_MODEL)), index=["CapEx"], columns=ops_idx),
    loan_draws=pd.Series(0.0, index=ops_idx),
    loan_repayments=repayment_ops,
    interest_paid=interest_ops,
    equity_injections=pd.Series(0.0, index=ops_idx),
    dividends=pd.Series(0.0, index=ops_idx),
    opening_cash=50_000_000,
    periods=ops_idx.tolist(),
)
cf_annual = cashflow.T.resample("Y").sum().T
for row in ["Чистый CF от операций (CFO)", "Остаток на конец периода"]:
    if row in cf_annual.index:
        vals = cf_annual.loc[row].values[:5] / 1e6
        print(f"{row:<38} " + "  ".join(f"{v:>8.1f}м" for v in vals))

# ─────────────────────────────────────────────
# 11. БАЛАНС
# ─────────────────────────────────────────────
hdr("8. Баланс")
capex_cum = capex_cumulative(constr_budget)
capex_cum_ops = pd.Series(capex_total, index=ops_idx)  # CapEx уже полностью потрачен
da = calc_depreciation_schedule(capex_total * 0.9, 30, START_OPS, periods=MONTHS_MODEL)
da_cum = da.cumsum()

balance = build_balance(
    pnl=pnl,
    cashflow=cashflow,
    capex_cumulative=capex_cum_ops,
    loan_balance=debt_balance_ops,
    equity_start=630_000_000,
    da_cumulative=da_cum,
    periods=ops_idx.tolist(),
)
bal_annual = balance.T.resample("Y").last().T
ok = validate_balance(balance)
print(f"Проверка баланса (Активы = Пассивы): {'✓ СХОДИТСЯ' if ok else '✗ НЕ СХОДИТСЯ'}")
for row in ["ИТОГО АКТИВЫ", "Капитал", "  Кредиты банков"]:
    if row in bal_annual.index:
        vals = bal_annual.loc[row].values[:5] / 1e6
        print(f"{row:<30} " + "  ".join(f"{v:>9.1f}м" for v in vals))

# ─────────────────────────────────────────────
# 12. DCF-АНАЛИЗ
# ─────────────────────────────────────────────
hdr("9. DCF-анализ (NPV / IRR / PBP)")
net_income = pnl.loc["Чистая прибыль"] if "Чистая прибыль" in pnl.index else pd.Series(0, index=ops_idx)
da_series = da.reindex(ops_idx, fill_value=0)

fcff = dcf_fcff(
    ebit=pnl.loc["EBIT"] if "EBIT" in pnl.index else net_income,
    tax_rate=0.20,
    depreciation=da_series,
    delta_nwc=pd.Series(0, index=ops_idx),
    capex=pd.Series(0, index=ops_idx),
)
equity_cf = pd.concat([
    pd.Series([-630_000_000], index=[pd.Period("2024-01", "M")]),  # вложение капитала
    net_income + da_series - repayment_ops,
])

dcf = run_dcf_analysis(
    fcff=fcff,
    fcfe=net_income,
    equity_cashflows=equity_cf,
    wacc=0.15,
    cost_of_equity=0.20,
    freq="M",
    terminal_growth=0.03,
)
summary_dcf = format_dcf_summary(dcf, freq="M")
print(summary_dcf.to_string())

# ─────────────────────────────────────────────
# 13. БАНКОВСКИЕ МЕТРИКИ
# ─────────────────────────────────────────────
hdr("10. Банковские метрики")
ebitda_series = pnl.loc["EBITDA"] if "EBITDA" in pnl.index else pd.Series(0, index=ops_idx)
taxes_paid = pnl.loc["Налог на прибыль"].abs() if "Налог на прибыль" in pnl.index else pd.Series(0, index=ops_idx)

cfads = calc_cfads(
    ebitda=ebitda_series,
    taxes_paid=taxes_paid,
    delta_nwc=pd.Series(0, index=ops_idx),
    capex_maintenance=pd.Series(5_000_000 / 12, index=ops_idx),
)
debt_service = interest_ops + repayment_ops
dscr = calc_dscr(cfads, debt_service)
td_ebitda = calc_td_ebitda(debt_balance_ops, ebitda_series, freq="M")

print(f"DSCR средний:   {dscr[dscr > 0].mean():.2f}x")
print(f"DSCR минимум:   {dscr[dscr > 0].min():.2f}x")
print(f"TD/EBITDA макс: {td_ebitda[td_ebitda > 0].max():.2f}x")
print(f"TD/EBITDA (год 3): {td_ebitda.iloc[24]:.2f}x")

# ─────────────────────────────────────────────
# 14. СЦЕНАРНЫЙ АНАЛИЗ
# ─────────────────────────────────────────────
hdr("11. Сценарный анализ")

def simple_model(params):
    rent_mult = params.get("Ставка аренды", 1.0)
    occ_delta = params.get("Заполнение", 0.0)
    cost_mult = params.get("Затраты", 1.0)
    adj_rev = rent_revenue_net * rent_mult * (1 + occ_delta)
    adj_opex = opex_monthly * cost_mult
    adj_ebitda = adj_rev - adj_opex - (prop_tax + land_tax)
    adj_net = adj_ebitda * 0.80 - interest_ops
    adj_cf = adj_net + da_series - repayment_ops
    from scripts.analysis.dcf import calc_npv, calc_irr
    full_cf = pd.concat([pd.Series([-630_000_000]), adj_cf])
    return {
        "NPV, млн руб.": round(calc_npv(full_cf, 0.15, "M") / 1e6, 1),
        "IRR, %": round(calc_irr(full_cf, "M") * 100, 1),
        "EBITDA год 1, млн руб.": round(adj_ebitda[:12].sum() / 1e6, 1),
    }

scenarios_df = scenario_analysis(
    scenarios={
        "Оптимистичный": {"Ставка аренды": 1.15, "Заполнение": 0.05,  "Затраты": 0.95},
        "Базовый":        {"Ставка аренды": 1.00, "Заполнение": 0.00,  "Затраты": 1.00},
        "Пессимистичный": {"Ставка аренды": 0.85, "Заполнение": -0.10, "Затраты": 1.15},
    },
    model_func=simple_model,
    output_metrics=["NPV, млн руб.", "IRR, %", "EBITDA год 1, млн руб."],
    probabilities={"Оптимистичный": 0.25, "Базовый": 0.60, "Пессимистичный": 0.15},
)
print(scenarios_df.to_string(index=False))

# ─────────────────────────────────────────────
# 15. ГРАФИКИ
# ─────────────────────────────────────────────
hdr("12. Генерация графиков")
CHARTS = ROOT / "charts"
CHARTS.mkdir(exist_ok=True)

try:
    p = chart_pnl_dynamics(pnl_annual, CHARTS / "pnl_dynamics.png",
                            title="ЖК «Речной парк» — финансовые результаты", freq_label="Год")
    print(f"  ✓ ОПУ: {p.name}")
except Exception as e:
    print(f"  ✗ ОПУ: {e}")

try:
    p = chart_cashflow_waterfall(cf_annual, CHARTS / "cashflow.png",
                                  title="ЖК «Речной парк» — денежные потоки")
    print(f"  ✓ ОДДС: {p.name}")
except Exception as e:
    print(f"  ✗ ОДДС: {e}")

try:
    p = chart_dscr(dscr.resample("Y").min(), CHARTS / "dscr.png",
                   title="ЖК «Речной парк» — DSCR по годам")
    print(f"  ✓ DSCR: {p.name}")
except Exception as e:
    print(f"  ✗ DSCR: {e}")

try:
    p = chart_capex_timeline(constr_budget, CHARTS / "capex.png",
                              title="ЖК «Речной парк» — CapEx")
    print(f"  ✓ CapEx: {p.name}")
except Exception as e:
    print(f"  ✗ CapEx: {e}")

try:
    p = chart_npv_profile(equity_cf, CHARTS / "npv_profile.png",
                          title="NPV-профиль — ЖК «Речной парк»")
    print(f"  ✓ NPV-профиль: {p.name}")
except Exception as e:
    print(f"  ✗ NPV-профиль: {e}")

# ─────────────────────────────────────────────
# 16. ЭКСПОРТ В EXCEL
# ─────────────────────────────────────────────
hdr("13. Экспорт финансовой модели в Excel")
from datetime import date
out_path = ROOT / "reports" / f"РечнойПарк-{date.today().strftime('%Y%m%d')}.xlsx"
out_path.parent.mkdir(exist_ok=True)

# Годовые отчёты для экспорта
pnl_exp = pnl_annual.copy()
pnl_exp.columns = [str(c) for c in pnl_exp.columns]
cf_exp = cf_annual.copy()
cf_exp.columns = [str(c) for c in cf_exp.columns]
bal_exp = bal_annual.copy()
bal_exp.columns = [str(c) for c in bal_exp.columns]

reports = {
    "ОПУ (годовой)":    pnl_exp,
    "ОДДС (годовой)":   cf_exp,
    "Баланс (годовой)": bal_exp,
    "DCF-анализ":       summary_dcf,
    "Сценарии":         scenarios_df,
}
export_path = export_to_excel(reports, out_path, project_name="ЖК «Речной парк»")
print(f"  ✓ Сохранено: {export_path}")

# ─────────────────────────────────────────────
# ИТОГОВОЕ РЕЗЮМЕ
# ─────────────────────────────────────────────
hdr("ИНВЕСТИЦИОННОЕ ЗАКЛЮЧЕНИЕ")
irr_val = dcf.irr * 100 if dcf.irr > 0 else 0
npv_val = dcf.npv / 1e6
pbp = dcf.pbp_months

print(f"""
  Проект:        ЖК «Речной парк», 25 000 кв.м.
  Инвестиции:    {capex_total/1e6:.0f} млн руб.  (30% собственный капитал)
  Горизонт:      10 лет операционной деятельности

  NPV:           {npv_val:+.1f} млн руб.  {'✓' if npv_val > 0 else '✗'}
  IRR:           {irr_val:.1f}%            {'✓' if irr_val > 15 else '✗'} (порог 15%)
  Окупаемость:   {pbp} мес. ({pbp//12} лет {pbp%12} мес.) {'✓' if pbp and pbp < 84 else '?'}
  DSCR min:      {dscr[dscr>0].min():.2f}x          {'✓' if dscr[dscr>0].min() > 1.2 else '✗'} (порог 1.20x)
  MOIC:          {dcf.moic:.2f}x

  Вывод: {'Проект привлекателен для инвестирования.' if npv_val > 0 and irr_val > 15 else 'Проект требует пересмотра параметров.'}
""")
