from __future__ import annotations

from bot.constants import METER_TYPES, METER_UNITS


def format_meter_label(meter: dict, meters: list[dict]) -> str:
    meter_type = meter["meter_type"]
    same_type = [m for m in meters if m["meter_type"] == meter_type]
    base = METER_TYPES[meter_type]
    if len(same_type) == 1:
        return base
    index = same_type.index(meter) + 1
    return f"{base} #{index}"


def format_price_list(meters: list[dict]) -> str:
    lines = ["Текущие тарифы:"]
    seen: set[str] = set()
    for meter in meters:
        meter_type = meter["meter_type"]
        if meter_type in seen:
            continue
        seen.add(meter_type)
        unit = METER_UNITS[meter_type]
        lines.append(
            f"• {METER_TYPES[meter_type]}: {meter['unit_cost']:.2f} ₽/{unit}"
        )
    return "\n".join(lines)


def format_report(meters: list[dict], readings: dict[int, int]) -> str:
    lines = ["📋 <b>Итоги отчётного периода</b>\n"]
    total_cost = 0.0

    for meter in meters:
        meter_id = meter["id"]
        meter_type = meter["meter_type"]
        previous = meter["last_reading"]
        current = readings[meter_id]
        consumed = current - previous
        cost = consumed * meter["unit_cost"]
        total_cost += cost
        unit = METER_UNITS[meter_type]
        label = format_meter_label(meter, meters)

        lines.extend(
            [
                f"<b>{label}</b>",
                f"  Текущее значение: {current} {unit}",
                f"  Предыдущее значение: {previous} {unit}",
                f"  Потрачено за период: {consumed} {unit}",
                f"  Стоимость: {cost:.2f} ₽",
                "",
            ]
        )

    lines.append(f"<b>Общая стоимость: {total_cost:.2f} ₽</b>")
    return "\n".join(lines)
