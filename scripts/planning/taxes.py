"""Расчёт налогов: НДС, налог на прибыль, налог на имущество, земельный налог."""
import pandas as pd
import numpy as np


def calc_vat(
    revenue_gross: pd.Series,
    input_vat: pd.Series,
    vat_rate: float = 0.20,
) -> pd.DataFrame:
    """
    Расчёт НДС к уплате.

    НДС к уплате = НДС начисленный - НДС к вычету (входящий)
    """
    vat_charged = revenue_gross * vat_rate / (1 + vat_rate)
    vat_deductible = input_vat.reindex(revenue_gross.index, fill_value=0)
    vat_payable = (vat_charged - vat_deductible).clip(lower=0)

    return pd.DataFrame({
        "НДС начисленный": vat_charged,
        "НДС к вычету": vat_deductible,
        "НДС к уплате": vat_payable,
    })


def calc_income_tax(
    ebt: pd.Series,
    tax_rate: float = 0.20,
    loss_carryforward: bool = True,
) -> pd.DataFrame:
    """
    Расчёт налога на прибыль с учётом переноса убытков.

    Убыток текущего периода переносится на следующие (не более 50% базы).
    """
    periods = ebt.index
    tax_base = pd.Series(0.0, index=periods)
    tax_paid = pd.Series(0.0, index=periods)
    accumulated_loss = 0.0

    for period in periods:
        profit = ebt[period]
        if profit > 0:
            if loss_carryforward and accumulated_loss > 0:
                max_offset = profit * 0.50
                offset = min(accumulated_loss, max_offset)
                accumulated_loss -= offset
                taxable = profit - offset
            else:
                taxable = profit
            tax_base[period] = taxable
            tax_paid[period] = taxable * tax_rate
        else:
            accumulated_loss += abs(profit)

    return pd.DataFrame({
        "Налогооблагаемая база": tax_base,
        "Налог на прибыль": tax_paid,
        "Накопленный убыток": pd.Series(
            [ebt[:p].clip(upper=0).abs().sum() for p in periods], index=periods
        ),
    })


def calc_property_tax(
    fixed_assets_value: pd.Series,
    tax_rate: float = 0.022,
    freq: str = "M",
) -> pd.Series:
    """
    Налог на имущество = Среднегодовая стоимость ОС × ставка.
    Начисляется равномерно по периодам.
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)
    return fixed_assets_value * tax_rate / freq_divisor


def calc_land_tax(
    cadastral_value: float,
    tax_rate: float = 0.015,
    periods: int = 12,
    freq: str = "M",
    start_date: str = "2024-01",
) -> pd.Series:
    """
    Земельный налог = Кадастровая стоимость × ставка / периодов в году.
    Начисляется равномерно с даты начала.
    """
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)
    annual_tax = cadastral_value * tax_rate
    period_tax = annual_tax / freq_divisor

    idx = pd.period_range(start_date, periods=periods, freq=freq)
    return pd.Series(period_tax, index=idx)


def calc_usn(
    revenue_net: pd.Series,
    usn_rate: float = 0.06,
) -> pd.Series:
    """
    УСН доходы × 6% (упрощённая система налогообложения).
    """
    return revenue_net * usn_rate


def tax_schedule(
    income_tax: pd.Series,
    vat: pd.Series,
    property_tax: pd.Series,
    land_tax: pd.Series,
    freq: str = "M",
) -> pd.DataFrame:
    """Сводный налоговый календарь по периодам."""
    idx = income_tax.index.union(vat.index).union(property_tax.index).union(land_tax.index)

    df = pd.DataFrame({
        "Налог на прибыль": income_tax.reindex(idx, fill_value=0),
        "НДС": vat.reindex(idx, fill_value=0),
        "Налог на имущество": property_tax.reindex(idx, fill_value=0),
        "Земельный налог": land_tax.reindex(idx, fill_value=0),
    })
    df["ИТОГО налоги"] = df.sum(axis=1)
    return df
