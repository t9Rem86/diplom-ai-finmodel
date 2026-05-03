"""Парсинг и валидация входных Excel-файлов с данными проекта."""
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

SHEET_ALIASES = {
    "параметры": "parameters",
    "parameters": "parameters",
    "помещения": "spaces",
    "spaces": "spaces",
    "площади": "spaces",
    "график строительства": "construction",
    "construction": "construction",
    "строительство": "construction",
    "продажи": "sales",
    "sales": "sales",
    "аренда": "rent",
    "rent": "rent",
    "операционные расходы": "opex",
    "opex": "opex",
    "эксплуатация": "opex",
    "персонал": "staff",
    "staff": "staff",
    "финансирование": "finance",
    "finance": "finance",
    "кредиты": "finance",
    "макро": "macro",
    "macro": "macro",
    "макроэкономика": "macro",
}


@dataclass
class ParsedData:
    """Результат парсинга Excel-файла."""
    parameters: Optional[pd.DataFrame] = None
    spaces: Optional[pd.DataFrame] = None
    construction: Optional[pd.DataFrame] = None
    sales: Optional[pd.DataFrame] = None
    rent: Optional[pd.DataFrame] = None
    opex: Optional[pd.DataFrame] = None
    staff: Optional[pd.DataFrame] = None
    finance: Optional[pd.DataFrame] = None
    macro: Optional[pd.DataFrame] = None
    raw_sheets: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    errors: list = field(default_factory=list)


def parse_excel(file_path: str | Path) -> ParsedData:
    """Загрузить и разобрать Excel-файл с данными проекта."""
    path = Path(file_path)
    result = ParsedData()

    if not path.exists():
        result.errors.append(f"Файл не найден: {path}")
        return result

    try:
        xl = pd.ExcelFile(path)
    except Exception as e:
        result.errors.append(f"Ошибка открытия файла: {e}")
        return result

    found_sheets = set()
    for sheet_name in xl.sheet_names:
        key = SHEET_ALIASES.get(sheet_name.lower().strip())
        if key:
            try:
                df = pd.read_excel(xl, sheet_name=sheet_name, header=0)
                df = _clean_dataframe(df)
                setattr(result, key, df)
                result.raw_sheets[sheet_name] = df
                found_sheets.add(key)
            except Exception as e:
                result.warnings.append(f"Ошибка чтения листа '{sheet_name}': {e}")
        else:
            try:
                df = pd.read_excel(xl, sheet_name=sheet_name, header=0)
                result.raw_sheets[sheet_name] = _clean_dataframe(df)
            except Exception:
                pass

    required = {"spaces", "construction", "sales"}
    missing = required - found_sheets
    for m in missing:
        result.warnings.append(f"Отсутствует обязательный лист: {m}")

    return result


def _clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Очистить датафрейм: удалить пустые строки/столбцы, нормализовать заголовки."""
    df = df.dropna(how="all").dropna(axis=1, how="all")
    df.columns = [str(c).strip() for c in df.columns]
    df = df.reset_index(drop=True)
    return df


def extract_parameters(data: ParsedData) -> dict:
    """Извлечь параметры проекта из листа Parameters."""
    params = {}
    if data.parameters is None:
        return params

    df = data.parameters
    if df.shape[1] >= 2:
        for _, row in df.iterrows():
            key = str(row.iloc[0]).strip()
            val = row.iloc[1]
            if key and key != "nan":
                params[key] = val
    return params


def extract_spaces(data: ParsedData) -> pd.DataFrame:
    """Извлечь и нормализовать структуру площадей."""
    if data.spaces is None:
        return pd.DataFrame()

    df = data.spaces.copy()
    col_map = {
        "наименование": "name", "название": "name", "name": "name",
        "тип": "type", "type": "type", "назначение": "type",
        "группа": "group", "group": "group",
        "площадь": "area", "area": "area", "кв.м.": "area", "кв м": "area",
        "кол-во": "count", "количество": "count", "count": "count", "шт": "count",
        "этаж": "floor", "floor": "floor",
        "корпус": "building", "building": "building", "блок": "building",
    }
    df.columns = [col_map.get(c.lower().strip(), c.lower().strip()) for c in df.columns]
    if "area" not in df.columns and "count" not in df.columns:
        pass
    return df


def extract_timeline(data: ParsedData, sheet_attr: str) -> pd.DataFrame:
    """
    Извлечь временной ряд из листа (первый столбец — статьи, остальные — периоды).
    Возвращает DataFrame с индексом = статьи, колонки = даты/периоды.
    """
    df = getattr(data, sheet_attr)
    if df is None or df.empty:
        return pd.DataFrame()

    df = df.set_index(df.columns[0])
    df.index.name = "item"
    df = df.apply(pd.to_numeric, errors="coerce").fillna(0)
    return df


def validate_data(data: ParsedData) -> list[str]:
    """Проверить согласованность данных между листами."""
    issues = []

    if data.spaces is not None and data.sales is not None:
        spaces_df = extract_spaces(data)
        if "area" in spaces_df.columns:
            total_area = spaces_df["area"].sum()
            if total_area <= 0:
                issues.append("Общая площадь помещений равна нулю")

    if data.construction is not None:
        c_df = extract_timeline(data, "construction")
        if c_df.empty:
            issues.append("Лист строительства пуст или не содержит данных")
        elif (c_df < 0).any().any():
            issues.append("Обнаружены отрицательные значения в графике строительства")

    return issues


def summarize(data: ParsedData) -> str:
    """Сформировать текстовую сводку о найденных данных."""
    lines = ["## Результат парсинга Excel\n"]

    found = []
    for attr in ["parameters", "spaces", "construction", "sales", "rent", "opex", "staff", "finance", "macro"]:
        df = getattr(data, attr)
        if df is not None and not df.empty:
            found.append(f"  - {attr}: {len(df)} строк, {len(df.columns)} столбцов")

    if found:
        lines.append("**Найдены листы:**")
        lines.extend(found)
    else:
        lines.append("**Стандартные листы не найдены**")

    if data.raw_sheets:
        other = [s for s in data.raw_sheets if s not in found]
        if other:
            lines.append(f"\n**Нераспознанные листы:** {', '.join(other)}")

    if data.warnings:
        lines.append("\n**Предупреждения:**")
        for w in data.warnings:
            lines.append(f"  - {w}")

    if data.errors:
        lines.append("\n**Ошибки:**")
        for e in data.errors:
            lines.append(f"  - {e}")

    return "\n".join(lines)
