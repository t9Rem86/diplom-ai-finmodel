"""Конфигурация агента финансового моделирования."""
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional
import json

ROOT = Path(__file__).parent.parent

PROJECTS_DIR = ROOT / "projects"
DATA_DIR = ROOT / "data"
MACRO_DIR = DATA_DIR / "macro"
UPLOADS_DIR = DATA_DIR / "uploads"
REPORTS_DIR = ROOT / "reports"
CHARTS_DIR = ROOT / "charts"
TEMPLATES_DIR = ROOT / "templates"


@dataclass
class MacroParams:
    """Макроэкономические параметры."""
    inflation_rate: float = 0.07          # Инфляция ИПЦ (7% в год)
    construction_inflation: float = 0.08  # Индекс цен строительства
    usd_rate: float = 90.0                # Курс USD/RUB
    eur_rate: float = 98.0                # Курс EUR/RUB
    key_rate: float = 0.16                # Ключевая ставка ЦБ
    income_tax_rate: float = 0.20         # Налог на прибыль
    vat_rate: float = 0.20                # НДС
    property_tax_rate: float = 0.022      # Налог на имущество
    land_tax_rate: float = 0.015          # Земельный налог


@dataclass
class ProjectParams:
    """Параметры проекта."""
    name: str = ""
    project_type: str = "mixed"           # residential / commercial / mixed
    start_date: str = ""                  # YYYY-MM
    construction_months: int = 24         # Длительность строительства
    model_horizon_years: int = 10         # Горизонт модели
    currency: str = "RUB"                 # Основная валюта
    area_unit: str = "sqm"               # sqm / units
    total_area: float = 0.0               # Общая площадь (кв.м.)
    land_area: float = 0.0                # Площадь участка (кв.м.)
    discount_rate: float = 0.15           # Ставка дисконтирования (WACC)
    macro: MacroParams = field(default_factory=MacroParams)


def load_project(name: str) -> Optional[dict]:
    """Загрузить данные проекта из JSON."""
    path = PROJECTS_DIR / f"{name}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def save_project(name: str, data: dict) -> None:
    """Сохранить данные проекта."""
    PROJECTS_DIR.mkdir(exist_ok=True)
    path = PROJECTS_DIR / f"{name}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_macro() -> MacroParams:
    """Загрузить актуальные макропараметры."""
    latest = MACRO_DIR / "latest.json"
    if latest.exists():
        data = json.loads(latest.read_text(encoding="utf-8"))
        return MacroParams(**{k: v for k, v in data.items() if hasattr(MacroParams, k)})
    return MacroParams()
