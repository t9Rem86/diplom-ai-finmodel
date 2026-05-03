"""Автоподбор и моделирование кредитов для девелоперских проектов."""
import pandas as pd
import numpy as np
from scipy.optimize import brentq
from typing import Optional
from dataclasses import dataclass


@dataclass
class LoanParams:
    """Параметры кредита."""
    name: str
    amount: float
    annual_rate: float
    term_months: int
    grace_months: int = 0
    repayment_type: str = "annuity"   # annuity | differentiated | bullet
    drawdown_schedule: Optional[pd.Series] = None
    start_date: str = "2024-01"


@dataclass
class LoanSummary:
    """Итоги кредита."""
    total_interest: float
    total_repayment: float
    total_paid: float
    effective_rate: float
    max_balance: float


def build_loan_schedule(loan: LoanParams) -> pd.DataFrame:
    """
    Построить график обслуживания кредита.

    Возвращает DataFrame с колонками:
    - Выборка
    - Остаток долга (начало)
    - Проценты начисленные
    - Погашение тела долга
    - Итого выплата
    - Остаток долга (конец)
    """
    idx = pd.period_range(loan.start_date, periods=loan.term_months, freq="M")
    monthly_rate = loan.annual_rate / 12

    df = pd.DataFrame(index=idx, columns=[
        "Выборка", "Долг (начало)", "Проценты", "Погашение", "Итого выплата", "Долг (конец)"
    ], dtype=float).fillna(0.0)

    if loan.drawdown_schedule is not None:
        drawdown = loan.drawdown_schedule.reindex(idx, fill_value=0)
    else:
        drawdown = pd.Series(0.0, index=idx)
        drawdown.iloc[0] = loan.amount

    balance = 0.0

    repayment_start = loan.grace_months
    repayment_periods = loan.term_months - repayment_start

    for i, period in enumerate(idx):
        balance += drawdown.iloc[i]
        df.loc[period, "Выборка"] = drawdown.iloc[i]
        df.loc[period, "Долг (начало)"] = balance

        interest = balance * monthly_rate
        df.loc[period, "Проценты"] = interest

        if i < repayment_start:
            principal = 0.0
        else:
            repayment_idx = i - repayment_start
            if loan.repayment_type == "annuity":
                remaining = repayment_periods - repayment_idx
                if remaining > 0 and monthly_rate > 0:
                    annuity = balance * monthly_rate / (1 - (1 + monthly_rate) ** (-remaining))
                    principal = annuity - interest
                else:
                    principal = balance
            elif loan.repayment_type == "differentiated":
                outstanding = loan.amount - sum(df["Погашение"].iloc[:i])
                principal = outstanding / repayment_periods
            elif loan.repayment_type == "bullet":
                principal = balance if i == loan.term_months - 1 else 0.0
            else:
                principal = 0.0

        principal = min(principal, balance)
        df.loc[period, "Погашение"] = principal
        df.loc[period, "Итого выплата"] = interest + principal
        balance -= principal
        df.loc[period, "Долг (конец)"] = max(balance, 0)

    return df


def auto_select_loan(
    capex_timeline: pd.Series,
    equity_ratio: float = 0.30,
    key_rate: float = 0.16,
    spread_bps: int = 200,
    max_term_years: int = 10,
    grace_years: int = 2,
) -> LoanParams:
    """
    Автоподбор параметров кредита на основе графика CapEx.

    Логика:
    - Кредит = CapEx × (1 - доля собственного капитала)
    - Ставка = ключевая ставка + спред
    - Срок = горизонт CapEx + grace period + амортизация
    """
    total_capex = capex_timeline.sum()
    loan_amount = total_capex * (1 - equity_ratio)
    annual_rate = key_rate + spread_bps / 10000

    construction_months = len(capex_timeline)
    term_months = min(construction_months + grace_years * 12 + max_term_years * 12, max_term_years * 12)

    drawdown = capex_timeline * (1 - equity_ratio)
    if drawdown.sum() > 0:
        drawdown = drawdown / drawdown.sum() * loan_amount

    return LoanParams(
        name="Проектный кредит",
        amount=loan_amount,
        annual_rate=annual_rate,
        term_months=term_months,
        grace_months=construction_months,
        repayment_type="annuity",
        drawdown_schedule=drawdown,
        start_date=str(capex_timeline.index[0]),
    )


def summarize_loan(schedule: pd.DataFrame) -> LoanSummary:
    """Рассчитать итоговые показатели кредита."""
    total_interest = schedule["Проценты"].sum()
    total_repayment = schedule["Погашение"].sum()
    total_paid = schedule["Итого выплата"].sum()
    max_balance = schedule["Долг (начало)"].max()
    amount = schedule["Выборка"].sum()

    if amount > 0:
        irr_cf = [-amount] + schedule["Итого выплата"].tolist()
        try:
            def npv_func(r):
                return sum(cf / (1 + r) ** i for i, cf in enumerate(irr_cf))
            eff_rate_monthly = brentq(npv_func, 0.0001, 0.1)
            effective_rate = (1 + eff_rate_monthly) ** 12 - 1
        except Exception:
            effective_rate = schedule["Проценты"].sum() / amount
    else:
        effective_rate = 0

    return LoanSummary(
        total_interest=total_interest,
        total_repayment=total_repayment,
        total_paid=total_paid,
        effective_rate=effective_rate,
        max_balance=max_balance,
    )


def combine_loans(schedules: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Объединить несколько кредитных графиков в сводный."""
    combined_idx = set()
    for df in schedules.values():
        combined_idx.update(df.index.tolist())
    combined_idx = sorted(combined_idx)

    result = pd.DataFrame(0.0, index=combined_idx, columns=[
        "Выборка", "Долг (начало)", "Проценты", "Погашение", "Итого выплата", "Долг (конец)"
    ])

    for name, df in schedules.items():
        for col in result.columns:
            if col in df.columns:
                result[col] = result[col].add(df[col].reindex(combined_idx, fill_value=0), fill_value=0)

    return result
