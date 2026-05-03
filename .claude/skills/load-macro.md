# /load-macro

Загрузить актуальные макроэкономические данные и прогнозы.

## Вызов

```
/load-macro [--source cbr|rosstat|mef|all]
```

## Процесс

1. Запустить `python scripts/macro_loader.py`
2. Загрузить данные из открытых API (ЦБ РФ, Росстат)
3. Применить прогнозы МЭР на горизонт модели
4. Сохранить в `data/macro/latest.json`
5. Обновить `MEMORY.md` с датой обновления

## Параметры для обновления

- Инфляция ИПЦ (текущая + прогноз по годам)
- Строительная инфляция
- Курсы USD/RUB, EUR/RUB, CNY/RUB
- Ключевая ставка ЦБ РФ
- Налог на прибыль, НДС, налог на имущество

## Источники (открытые API)

```
ЦБ РФ:    https://www.cbr-xml-daily.ru/daily_json.js
Росстат:  https://rosstat.gov.ru/statistics/price
МЭР:      https://economy.gov.ru/material/directions/makroec/prognozy_socialno_ekonomicheskogo_razvitiya/
```

## После загрузки

Показать форматированную сводку:
```
## Актуальные макропараметры (ДД.ММ.ГГГГ)

Инфляция ИПЦ:           X.X% (прогноз X.X% в ГГГГ)
Строительная инфляция:  X.X%
Ключевая ставка ЦБ:     XX.X%
USD/RUB:                XX.XX
EUR/RUB:                XX.XX

Предложить применить к активному проекту? (да/нет)
```
