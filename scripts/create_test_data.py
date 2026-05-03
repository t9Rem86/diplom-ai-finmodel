# -*- coding: utf-8 -*-
"""Генератор тестовых данных — жилой комплекс «Речной парк»."""
import pandas as pd
import numpy as np
from pathlib import Path

OUT = Path(__file__).parent.parent / "data" / "uploads" / "test_project.xlsx"
OUT.parent.mkdir(parents=True, exist_ok=True)

with pd.ExcelWriter(OUT, engine="openpyxl") as xl:

    # 1. Параметры
    pd.DataFrame({
        "Параметр": [
            "Название проекта", "Тип", "Начало строительства",
            "Ввод в эксплуатацию", "Горизонт модели (лет)",
            "Общая площадь (кв.м.)", "Площадь участка (кв.м.)",
            "Ставка дисконтирования (%)", "Валюта",
        ],
        "Значение": [
            "Речной парк", "Жилой комплекс", "2024-01",
            "2026-01", 10,
            25000, 8000,
            15, "RUB",
        ],
    }).to_excel(xl, sheet_name="Параметры", index=False)

    # 2. Помещения
    pd.DataFrame({
        "Наименование":    ["1-комн. квартиры", "2-комн. квартиры", "3-комн. квартиры", "Паркинг", "Коммерция 1 эт."],
        "Тип":             ["Квартира", "Квартира", "Квартира", "Паркинг", "Коммерция"],
        "Группа":          ["Жилье", "Жилье", "Жилье", "Паркинг", "Коммерция"],
        "Площадь (кв.м.)": [6500, 9000, 4500, 2500, 2500],
        "Кол-во (ед.)":    [130, 100, 30, 200, 10],
        "Этаж":            ["2-15", "2-15", "10-15", "-1", "1"],
        "Назначение":      ["продажа", "продажа", "продажа", "продажа/аренда", "аренда"],
    }).to_excel(xl, sheet_name="Помещения", index=False)

    # 3. График строительства (помесячно, 24 месяца)
    months = pd.period_range("2024-01", periods=24, freq="M").astype(str).tolist()
    # S-кривая выборки
    t = np.linspace(0, 1, 24)
    s = 1 / (1 + np.exp(-10 * (t - 0.5)))
    profile = np.diff(s, prepend=s[0] * 0.5)
    profile = np.abs(profile) / np.abs(profile).sum()

    total_smr = 1_800_000_000   # 1.8 млрд руб.
    land_cost  =  300_000_000   # 300 млн руб.

    constr_data = {
        "Статья": ["Земельный участок", "СМР", "Накладные (10%)", "Непредвиденные (5%)"],
    }
    land_row  = [land_cost if i == 0 else 0 for i in range(24)]
    smr_row   = (profile * total_smr).tolist()
    over_row  = (profile * total_smr * 0.10).tolist()
    cont_row  = (profile * total_smr * 0.05).tolist()

    for m, l, s2, o, c in zip(months, land_row, smr_row, over_row, cont_row):
        constr_data[m] = [round(l), round(s2), round(o), round(c)]

    pd.DataFrame(constr_data).to_excel(xl, sheet_name="График строительства", index=False)

    # 4. Продажи (24 месяца строительства + 12 после)
    sale_months = pd.period_range("2024-01", periods=36, freq="M").astype(str).tolist()
    # Темп продаж: 60% во время строительства, 40% после ввода
    sale_profile = np.concatenate([
        np.linspace(0.01, 0.04, 12),   # 1-й год строительства
        np.linspace(0.04, 0.02, 12),   # 2-й год строительства
        np.linspace(0.05, 0.01, 12),   # после ввода
    ])
    sale_profile /= sale_profile.sum()  # нормировка: сумма = 1

    # Цены за кв.м.
    price_1k = 180_000   # 1-комн.
    price_2k = 175_000   # 2-комн.
    price_3k = 165_000   # 3-комн.
    price_pk = 900_000   # паркинг за ед.

    sales_data = {"Статья": [
        "1-комн. кв. — ед. продано", "1-комн. кв. — выручка (руб.)",
        "2-комн. кв. — ед. продано", "2-комн. кв. — выручка (руб.)",
        "3-комн. кв. — ед. продано", "3-комн. кв. — выручка (руб.)",
        "Паркинг — ед. продано",     "Паркинг — выручка (руб.)",
    ]}
    for i, m in enumerate(sale_months):
        growth = (1 + 0.01) ** i   # 12% рост цены в год
        units_1k = round(130 * sale_profile[i])
        units_2k = round(100 * sale_profile[i])
        units_3k = round(30  * sale_profile[i])
        units_pk = round(200 * sale_profile[i])
        sales_data[m] = [
            units_1k, round(units_1k * 45 * price_1k * growth),   # площадь 1-комн ≈ 45 кв.м.
            units_2k, round(units_2k * 70 * price_2k * growth),
            units_3k, round(units_3k * 100 * price_3k * growth),
            units_pk, round(units_pk * price_pk * growth),
        ]
    pd.DataFrame(sales_data).to_excel(xl, sheet_name="Продажи", index=False)

    # 5. Аренда (коммерция + паркинг, 10 лет с момента ввода)
    rent_months = pd.period_range("2026-01", periods=120, freq="M").astype(str).tolist()
    ramp = np.concatenate([np.linspace(0.3, 0.95, 12), np.ones(108) * 0.95])  # набор заполнения

    rent_data = {"Статья": [
        "Коммерция — заполнение (%)", "Коммерция — ставка (руб/кв.м./мес.)", "Коммерция — выручка (руб.)",
        "Паркинг аренда — ед.",       "Паркинг аренда — ставка (руб./ед.)",  "Паркинг аренда — выручка (руб.)",
        "КУ коммерция (руб.)",
    ]}
    for i, m in enumerate(rent_months):
        idx = (1 + 0.007) ** i   # ~8.7% индексация в год
        occ_comm = ramp[i]
        rate_comm = 1_500 * idx
        rev_comm = 2_500 * occ_comm * rate_comm

        occ_pk = min(0.5 + i * 0.005, 0.8)
        rate_pk = 5_000 * idx
        rev_pk = 200 * occ_pk * rate_pk

        ku = 2_500 * occ_comm * 300 * idx

        rent_data[m] = [
            round(occ_comm * 100, 1), round(rate_comm), round(rev_comm),
            round(200 * occ_pk),      round(rate_pk),   round(rev_pk),
            round(ku),
        ]
    pd.DataFrame(rent_data).to_excel(xl, sheet_name="Аренда", index=False)

    # 6. Операционные расходы (10 лет с ввода)
    opex_data = {"Статья": [
        "Управляющая компания", "Охрана", "Бухгалтерия и юристы",
        "Маркетинг", "Прочие расходы",
    ]}
    for i, m in enumerate(rent_months):
        g = (1 + 0.007) ** i
        opex_data[m] = [
            round(400_000 * g), round(150_000 * g),
            round(100_000 * g), round(200_000 * g),
            round(80_000  * g),
        ]
    pd.DataFrame(opex_data).to_excel(xl, sheet_name="Операционные расходы", index=False)

    # 7. Персонал
    pd.DataFrame({
        "Должность":     ["Генеральный директор", "Финансовый директор", "Бухгалтер", "Менеджер продаж", "Менеджер продаж"],
        "Кол-во":        [1, 1, 1, 2, 2],
        "Оклад (руб.)":  [300_000, 200_000, 100_000, 80_000, 80_000],
        "С месяца":      [0, 0, 0, 0, 12],
        "По месяц":      [120, 120, 120, 24, 36],
    }).to_excel(xl, sheet_name="Персонал", index=False)

    # 8. Финансирование
    pd.DataFrame({
        "Параметр": [
            "Собственный капитал (руб.)", "Сумма кредита (руб.)", "Процентная ставка (%)",
            "Срок кредита (мес.)", "Льготный период (мес.)", "Тип погашения",
        ],
        "Значение": [
            630_000_000, 1_470_000_000, 14.5,
            96, 24, "аннуитет",
        ],
    }).to_excel(xl, sheet_name="Финансирование", index=False)

    # 9. Макро
    pd.DataFrame({
        "Параметр": [
            "Инфляция ИПЦ (%)", "Строительная инфляция (%)", "USD/RUB",
            "Ключевая ставка (%)", "Налог на прибыль (%)", "НДС (%)",
            "Налог на имущество (%)", "Земельный налог (%)",
        ],
        "Значение": [7.0, 8.0, 90.0, 16.0, 20.0, 20.0, 0.5, 1.5],
    }).to_excel(xl, sheet_name="Макро", index=False)

print(f"Тестовый файл создан: {OUT}")
print(f"Размер: {OUT.stat().st_size / 1024:.1f} КБ")
