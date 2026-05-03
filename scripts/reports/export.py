"""Экспорт финансовых отчётов в Excel, PDF и PowerPoint."""
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import Optional
import json

try:
    import xlsxwriter
    HAS_XLSXWRITER = True
except ImportError:
    HAS_XLSXWRITER = False

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt, Emu
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    HAS_PPTX = True
except ImportError:
    HAS_PPTX = False


PALETTE = {
    "header_bg": "#1F3864",
    "header_fg": "#FFFFFF",
    "subtotal_bg": "#D9E1F2",
    "subtotal_fg": "#000000",
    "positive": "#375623",
    "negative": "#C00000",
    "border": "#BFBFBF",
    "alt_row": "#F2F2F2",
}


def export_to_excel(
    reports: dict[str, pd.DataFrame],
    output_path: str | Path,
    project_name: str = "Проект",
    include_charts: bool = True,
) -> Path:
    """
    Экспортировать набор отчётов в многолистовой Excel-файл.

    Parameters
    ----------
    reports     : {'ОПУ': df, 'ОДДС': df, 'Баланс': df, ...}
    output_path : путь к выходному файлу
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    engine = "xlsxwriter" if HAS_XLSXWRITER else "openpyxl"
    with pd.ExcelWriter(output_path, engine=engine) as writer:
        _write_cover(writer, project_name)
        for sheet_name, df in reports.items():
            _write_report_sheet(writer, df, sheet_name, engine)

    return output_path


def _write_cover(writer, project_name: str) -> None:
    """Создать титульный лист."""
    cover_data = {
        "": [
            "",
            project_name,
            f"Финансовая модель",
            f"Дата: {datetime.now().strftime('%d.%m.%Y')}",
            "",
            "Создано: ИИ-агент финансового моделирования",
        ]
    }
    pd.DataFrame(cover_data).to_excel(writer, sheet_name="Титул", index=False, header=False)


def _write_report_sheet(writer, df: pd.DataFrame, sheet_name: str, engine: str) -> None:
    """Записать DataFrame на лист с базовым форматированием."""
    safe_name = sheet_name[:31]
    df.to_excel(writer, sheet_name=safe_name, na_rep="")

    if engine == "xlsxwriter":
        wb = writer.book
        ws = writer.sheets[safe_name]
        header_fmt = wb.add_format({
            "bold": True,
            "bg_color": PALETTE["header_bg"],
            "font_color": PALETTE["header_fg"],
            "border": 1,
            "num_format": "#,##0",
        })
        num_fmt = wb.add_format({"num_format": "#,##0", "border": 1})
        pct_fmt = wb.add_format({"num_format": "0.0%", "border": 1})

        ws.set_column(0, 0, 40)
        ws.set_column(1, len(df.columns), 14)

        for col_num, col in enumerate(df.columns, start=1):
            ws.write(0, col_num, str(col), header_fmt)


def export_compact_report(
    summary: dict,
    output_path: str | Path,
    project_name: str = "Проект",
) -> Path:
    """
    Экспортировать компактный отчёт для бизнес-плана (1 лист Excel).

    summary : {
        'key_metrics': DataFrame,
        'annual_pnl': DataFrame,
        'dcf': dict,
    }
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        row_offset = 0

        pd.DataFrame(
            {"Показатель": [project_name, f"Дата: {datetime.now().strftime('%d.%m.%Y')}"]}
        ).to_excel(writer, sheet_name="Сводка", startrow=row_offset, index=False, header=False)
        row_offset += 3

        if "key_metrics" in summary:
            summary["key_metrics"].to_excel(
                writer, sheet_name="Сводка", startrow=row_offset
            )
            row_offset += len(summary["key_metrics"]) + 3

        if "annual_pnl" in summary:
            summary["annual_pnl"].to_excel(
                writer, sheet_name="Сводка", startrow=row_offset
            )

    return output_path


def export_to_pptx(
    summary: dict,
    charts_paths: list[str | Path],
    output_path: str | Path,
    project_name: str = "Проект",
    template_path: Optional[str | Path] = None,
) -> Path:
    """
    Создать презентацию PowerPoint с ключевыми показателями и графиками.
    """
    if not HAS_PPTX:
        raise ImportError("python-pptx не установлен. Выполните: pip install python-pptx")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    prs = Presentation(str(template_path)) if template_path else Presentation()
    prs.slide_width = Inches(13.33)
    prs.slide_height = Inches(7.5)

    _add_title_slide(prs, project_name)

    if "key_metrics" in summary:
        _add_metrics_slide(prs, summary["key_metrics"], "Ключевые показатели")

    if "annual_pnl" in summary:
        _add_table_slide(prs, summary["annual_pnl"], "Финансовые результаты")

    for chart_path in charts_paths:
        _add_chart_slide(prs, chart_path)

    prs.save(str(output_path))
    return output_path


def _add_title_slide(prs, title: str) -> None:
    blank_layout = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
    slide = prs.slides.add_slide(blank_layout)
    txBox = slide.shapes.add_textbox(Inches(1), Inches(2.5), Inches(11.33), Inches(2))
    tf = txBox.text_frame
    tf.text = title
    tf.paragraphs[0].font.size = Pt(36)
    tf.paragraphs[0].font.bold = True
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER

    sub = tf.add_paragraph()
    sub.text = f"Финансовая модель | {datetime.now().strftime('%d.%m.%Y')}"
    sub.font.size = Pt(18)
    sub.alignment = PP_ALIGN.CENTER


def _add_metrics_slide(prs, metrics_df: pd.DataFrame, title: str) -> None:
    blank_layout = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
    slide = prs.slides.add_slide(blank_layout)
    txBox = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(12), Inches(0.8))
    txBox.text_frame.text = title
    txBox.text_frame.paragraphs[0].font.size = Pt(24)
    txBox.text_frame.paragraphs[0].font.bold = True


def _add_table_slide(prs, df: pd.DataFrame, title: str) -> None:
    blank_layout = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
    slide = prs.slides.add_slide(blank_layout)
    txBox = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(12), Inches(0.8))
    txBox.text_frame.text = title
    txBox.text_frame.paragraphs[0].font.size = Pt(24)
    txBox.text_frame.paragraphs[0].font.bold = True

    rows_n = min(len(df) + 1, 15)
    cols_n = min(len(df.columns) + 1, 10)
    table = slide.shapes.add_table(rows_n, cols_n, Inches(0.5), Inches(1.2), Inches(12.3), Inches(5.5)).table

    for j, col in enumerate(df.columns[:cols_n - 1], start=1):
        table.cell(0, j).text = str(col)

    for i, (idx, row) in enumerate(df.head(rows_n - 1).iterrows(), start=1):
        table.cell(i, 0).text = str(idx)
        for j, val in enumerate(row[:cols_n - 1], start=1):
            table.cell(i, j).text = _fmt(val)


def _add_chart_slide(prs, chart_path: str | Path) -> None:
    blank_layout = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
    slide = prs.slides.add_slide(blank_layout)
    chart_path = Path(chart_path)
    if chart_path.exists():
        slide.shapes.add_picture(str(chart_path), Inches(0.5), Inches(0.5), Inches(12.3), Inches(6.5))


def _fmt(val) -> str:
    """Форматировать значение для таблицы."""
    if pd.isna(val):
        return ""
    if isinstance(val, float):
        if abs(val) >= 1_000_000:
            return f"{val / 1_000_000:.1f} млн"
        if abs(val) >= 1_000:
            return f"{val:,.0f}"
        return f"{val:.1f}"
    return str(val)
