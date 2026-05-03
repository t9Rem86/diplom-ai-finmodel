# -*- coding: utf-8 -*-
"""
ИИ-агент финансового моделирования — точка входа CLI.

Использование:
    python scripts/main.py load-excel data/uploads/project.xlsx
    python scripts/main.py generate-reports --project MyProject --output reports/
    python scripts/main.py analyze --project MyProject
    python scripts/main.py load-macro
    python scripts/main.py list-charts
"""
import sys
import json
import argparse
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from scripts.excel_parser import parse_excel, summarize
from scripts.macro_loader import load_all_macro, save_macro, format_macro_summary
from scripts.config import load_project, save_project, PROJECTS_DIR, REPORTS_DIR
from scripts.charts.chart_library import list_available_charts


def cmd_load_excel(args):
    """Загрузить и разобрать Excel-файл."""
    path = Path(args.file)
    if not path.exists():
        print(f"Ошибка: файл не найден — {path}")
        return 1

    print(f"Разбираю файл: {path.name}")
    data = parse_excel(path)
    summary = summarize(data)
    print(summary)

    if args.project:
        project_data = load_project(args.project) or {}
        project_data["excel_file"] = str(path)
        project_data["name"] = args.project
        save_project(args.project, project_data)
        print(f"\nПроект сохранён: {args.project}")
    return 0


def cmd_generate_reports(args):
    """Сгенерировать финансовые отчёты."""
    import pandas as pd
    from scripts.reports.export import export_to_excel

    project_name = args.project
    project = load_project(project_name)
    if not project:
        print(f"Проект '{project_name}' не найден. Создайте его через /new-project")
        return 1

    excel_file = project.get("excel_file")
    if not excel_file:
        print("Excel-файл не загружен. Используйте: python main.py load-excel <файл> --project <имя>")
        return 1

    print(f"Генерирую отчёты для проекта: {project_name}")
    data = parse_excel(excel_file)

    output_dir = Path(args.output or REPORTS_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    from datetime import date
    output_file = output_dir / f"{project_name}-reports-{date.today().strftime('%Y%m%d')}.xlsx"

    reports = {
        "Данные": pd.DataFrame({"Статус": ["Отчёты генерируются на основе загруженных данных"]})
    }

    path = export_to_excel(reports, output_file, project_name)
    print(f"Отчёты сохранены: {path}")
    return 0


def cmd_analyze(args):
    """Запустить финансовый анализ."""
    project_name = args.project
    project = load_project(project_name)
    if not project:
        print(f"Проект '{project_name}' не найден.")
        return 1

    print(f"Анализирую проект: {project_name}")
    print("\nИспользуйте Claude Code для интерактивного анализа:")
    print("  /analyze — полный анализ")
    print("  /sensitivity — анализ чувствительности")
    print("  /generate-reports — генерация отчётов")
    return 0


def cmd_load_macro(args):
    """Загрузить актуальные макроэкономические данные."""
    print("Загружаю макроэкономические данные...")
    macro = load_all_macro()
    path = save_macro(macro)
    print(format_macro_summary(macro))
    print(f"\nСохранено: {path}")
    return 0


def cmd_list_charts(args):
    """Показать список доступных графиков."""
    charts = list_available_charts()
    print("\n## Доступные графики\n")
    print(charts.to_string(index=False))
    return 0


def cmd_new_project(args):
    """Создать новый проект."""
    name = args.name
    project = {
        "name": name,
        "status": "Черновик",
        "created_at": __import__("datetime").date.today().isoformat(),
        "project_type": args.type or "mixed",
        "currency": "RUB",
    }
    save_project(name, project)

    projects_readme = PROJECTS_DIR / "README.md"
    print(f"Проект создан: {name}")
    print(f"Файл: {PROJECTS_DIR / f'{name}.json'}")
    print("\nСледующий шаг: загрузите Excel-файл с данными:")
    print(f"  python scripts/main.py load-excel <файл.xlsx> --project {name}")
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="ИИ-агент финансового моделирования",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", help="Команды")

    p_excel = subparsers.add_parser("load-excel", help="Загрузить Excel-файл")
    p_excel.add_argument("file", help="Путь к Excel-файлу")
    p_excel.add_argument("--project", "-p", help="Имя проекта")

    p_reports = subparsers.add_parser("generate-reports", help="Сгенерировать отчёты")
    p_reports.add_argument("--project", "-p", required=True, help="Имя проекта")
    p_reports.add_argument("--output", "-o", help="Папка для сохранения")

    p_analyze = subparsers.add_parser("analyze", help="Финансовый анализ")
    p_analyze.add_argument("--project", "-p", required=True, help="Имя проекта")

    p_macro = subparsers.add_parser("load-macro", help="Загрузить макроданные")

    p_charts = subparsers.add_parser("list-charts", help="Список графиков")

    p_new = subparsers.add_parser("new-project", help="Создать новый проект")
    p_new.add_argument("name", help="Название проекта")
    p_new.add_argument("--type", choices=["residential", "commercial", "industrial", "mixed"],
                       default="mixed", help="Тип проекта")

    args = parser.parse_args()

    commands = {
        "load-excel": cmd_load_excel,
        "generate-reports": cmd_generate_reports,
        "analyze": cmd_analyze,
        "load-macro": cmd_load_macro,
        "list-charts": cmd_list_charts,
        "new-project": cmd_new_project,
    }

    if args.command in commands:
        sys.exit(commands[args.command](args))
    else:
        parser.print_help()
        sys.exit(0)


if __name__ == "__main__":
    main()
