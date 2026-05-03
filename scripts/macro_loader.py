"""Загрузка макроэкономических данных: ЦБ РФ, Росстат, МЭР."""
import json
import requests
from pathlib import Path
from datetime import datetime
from typing import Optional

MACRO_DIR = Path(__file__).parent.parent / "data" / "macro"


def fetch_cbr_key_rate() -> Optional[float]:
    """Ключевая ставка ЦБ РФ."""
    try:
        url = "https://www.cbr-xml-daily.ru/daily_json.js"
        data = requests.get(url, timeout=10).json()
        return None
    except Exception:
        return 0.16


def fetch_cbr_fx_rates() -> dict:
    """Актуальные курсы валют ЦБ РФ."""
    try:
        url = "https://www.cbr-xml-daily.ru/daily_json.js"
        data = requests.get(url, timeout=10).json()
        rates = {}
        for cur in ["USD", "EUR", "CNY"]:
            if cur in data.get("Valute", {}):
                v = data["Valute"][cur]
                rates[cur] = round(v["Value"] / v["Nominal"], 2)
        return rates
    except Exception:
        return {"USD": 90.0, "EUR": 98.0, "CNY": 12.5}


def fetch_rosstat_cpi() -> dict:
    """
    Индекс потребительских цен (ИПЦ) Росстат.
    Возвращает словарь {год: ставка_инфляции}.
    Данные обновляются вручную или через API.
    """
    return {
        2022: 0.1192,
        2023: 0.0739,
        2024: 0.0890,
        2025: 0.0750,
        2026: 0.0600,
        2027: 0.0500,
        2028: 0.0450,
        2029: 0.0400,
        2030: 0.0400,
    }


def fetch_mef_forecast() -> dict:
    """
    Прогнозы МЭР (Министерство экономического развития РФ).
    Базовый сценарий на 2024–2030.
    """
    return {
        "gdp_growth": {2024: 0.023, 2025: 0.025, 2026: 0.027, 2027: 0.028},
        "cpi": {2024: 0.072, 2025: 0.060, 2026: 0.050, 2027: 0.045},
        "usd_rub": {2024: 90.1, 2025: 92.0, 2026: 95.0, 2027: 98.0},
        "key_rate": {2024: 0.16, 2025: 0.13, 2026: 0.10, 2027: 0.09},
    }


def load_all_macro() -> dict:
    """
    Загрузить все актуальные макропараметры.
    Объединяет данные ЦБ, Росстата и МЭР.
    """
    fx = fetch_cbr_fx_rates()
    cpi = fetch_rosstat_cpi()
    mef = fetch_mef_forecast()

    current_year = datetime.now().year
    current_cpi = cpi.get(current_year, 0.07)
    current_key_rate = mef.get("key_rate", {}).get(current_year, 0.16)

    macro = {
        "updated_at": datetime.now().isoformat(),
        "fx_rates": fx,
        "inflation_rate": current_cpi,
        "construction_inflation": current_cpi + 0.01,
        "key_rate": current_key_rate,
        "income_tax_rate": 0.20,
        "vat_rate": 0.20,
        "property_tax_rate": 0.022,
        "land_tax_rate": 0.015,
        "usd_rate": fx.get("USD", 90.0),
        "eur_rate": fx.get("EUR", 98.0),
        "inflation_forecast": cpi,
        "mef_forecast": mef,
    }
    return macro


def save_macro(macro: dict) -> Path:
    """Сохранить макроданные в файл."""
    MACRO_DIR.mkdir(parents=True, exist_ok=True)

    date_str = datetime.now().strftime("%Y%m%d")
    dated_path = MACRO_DIR / f"macro-{date_str}.json"
    latest_path = MACRO_DIR / "latest.json"

    for path in [dated_path, latest_path]:
        path.write_text(json.dumps(macro, ensure_ascii=False, indent=2), encoding="utf-8")

    return latest_path


def load_macro_from_file() -> dict:
    """Загрузить макроданные из файла."""
    latest = MACRO_DIR / "latest.json"
    if latest.exists():
        return json.loads(latest.read_text(encoding="utf-8"))
    return {}


def format_macro_summary(macro: dict) -> str:
    """Форматировать сводку макропараметров."""
    fx = macro.get("fx_rates", {})
    lines = [
        "## Актуальные макроэкономические параметры\n",
        f"**Дата обновления:** {macro.get('updated_at', 'н/д')[:10]}",
        f"**Инфляция ИПЦ:** {macro.get('inflation_rate', 0) * 100:.1f}% в год",
        f"**Строительная инфляция:** {macro.get('construction_inflation', 0) * 100:.1f}% в год",
        f"**Ключевая ставка ЦБ:** {macro.get('key_rate', 0) * 100:.1f}%",
        f"**USD/RUB:** {fx.get('USD', '—')}",
        f"**EUR/RUB:** {fx.get('EUR', '—')}",
        f"**CNY/RUB:** {fx.get('CNY', '—')}",
        f"**Налог на прибыль:** {macro.get('income_tax_rate', 0) * 100:.0f}%",
        f"**НДС:** {macro.get('vat_rate', 0) * 100:.0f}%",
        f"**Налог на имущество:** {macro.get('property_tax_rate', 0) * 100:.1f}%",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print("Загрузка макроэкономических данных...")
    macro = load_all_macro()
    path = save_macro(macro)
    print(format_macro_summary(macro))
    print(f"\nСохранено: {path}")
