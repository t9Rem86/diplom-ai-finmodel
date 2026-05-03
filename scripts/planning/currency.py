"""Планирование валютных курсов и пересчёт показателей."""
import pandas as pd
import numpy as np
import requests
from typing import Optional
from pathlib import Path


def build_fx_schedule(
    start_date: str,
    periods: int,
    base_rates: dict[str, float],
    annual_change: dict[str, float] = None,
    freq: str = "M",
) -> pd.DataFrame:
    """
    Построить прогнозный курс валют.

    Parameters
    ----------
    base_rates   : {'USD': 90.0, 'EUR': 98.0}
    annual_change: {'USD': 0.05, 'EUR': 0.04}  — ежегодное изменение курса
    """
    if annual_change is None:
        annual_change = {k: 0 for k in base_rates}

    idx = pd.period_range(start_date, periods=periods, freq=freq)
    freq_divisor = {"M": 12, "Q": 4, "Y": 1}.get(freq, 12)

    data = {}
    for currency, base_rate in base_rates.items():
        annual = annual_change.get(currency, 0)
        monthly_rate = (1 + annual) ** (1 / freq_divisor) - 1
        rates = [base_rate * (1 + monthly_rate) ** i for i in range(periods)]
        data[f"{currency}/RUB"] = rates

    return pd.DataFrame(data, index=idx)


def convert_to_rub(
    values: pd.Series,
    fx_schedule: pd.DataFrame,
    currency: str,
) -> pd.Series:
    """Конвертировать серию значений из валюты в рубли."""
    col = f"{currency}/RUB"
    if col not in fx_schedule.columns:
        return values
    rates = fx_schedule[col].reindex(values.index, method="ffill", fill_value=1)
    return values * rates


def convert_from_rub(
    rub_values: pd.Series,
    fx_schedule: pd.DataFrame,
    currency: str,
) -> pd.Series:
    """Конвертировать рубли в иностранную валюту."""
    col = f"{currency}/RUB"
    if col not in fx_schedule.columns:
        return rub_values
    rates = fx_schedule[col].reindex(rub_values.index, method="ffill", fill_value=1)
    return rub_values / rates


def fetch_cbr_rates(currencies: list[str] = None) -> dict[str, float]:
    """
    Загрузить актуальные курсы ЦБ РФ через API.
    Возвращает {'USD': 90.5, 'EUR': 98.2, ...}
    """
    if currencies is None:
        currencies = ["USD", "EUR", "CNY"]

    try:
        url = "https://www.cbr-xml-daily.ru/daily_json.js"
        response = requests.get(url, timeout=10)
        data = response.json()
        rates = {}
        for cur in currencies:
            if cur in data.get("Valute", {}):
                v = data["Valute"][cur]
                rates[cur] = v["Value"] / v["Nominal"]
        return rates
    except Exception:
        return {"USD": 90.0, "EUR": 98.0, "CNY": 12.5}


def fx_sensitivity(
    base_rub_values: pd.Series,
    base_rate: float,
    fx_scenarios: dict[str, float],
) -> pd.DataFrame:
    """
    Анализ чувствительности к изменению курса валюты.

    fx_scenarios : {'Базовый': 90.0, 'Укрепление -10%': 81.0, 'Ослабление +20%': 108.0}
    """
    results = {}
    for scenario_name, rate in fx_scenarios.items():
        factor = rate / base_rate
        results[scenario_name] = base_rub_values * factor

    return pd.DataFrame(results)
