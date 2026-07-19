from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.constants import (
    CB_BACK_MENU,
    CB_CHANGE_PRICES,
    CB_NEW_REPORT,
    CB_PRICES_NOT_OK,
    CB_PRICES_OK,
    CB_RESET,
    CB_SETUP_TYPE_PREFIX,
    METER_TYPES,
)


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="↩️ Вернуться в меню", callback_data=CB_BACK_MENU)]
        ]
    )


def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📊 Новый отчётный период", callback_data=CB_NEW_REPORT)],
            [
                InlineKeyboardButton(
                    text="💰 Изменить стоимость единиц ЖКХ",
                    callback_data=CB_CHANGE_PRICES,
                )
            ],
            [InlineKeyboardButton(text="🔄 Сброс", callback_data=CB_RESET)],
        ]
    )


def confirm_prices_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да, верны", callback_data=CB_PRICES_OK),
                InlineKeyboardButton(text="❌ Нет, не верны", callback_data=CB_PRICES_NOT_OK),
            ],
            [InlineKeyboardButton(text="↩️ Вернуться в меню", callback_data=CB_BACK_MENU)],
        ]
    )


def meter_type_choice_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=label,
                callback_data=f"{CB_SETUP_TYPE_PREFIX}{key}",
            )
        ]
        for key, label in METER_TYPES.items()
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def meter_types_keyboard(meter_types: list[str]) -> InlineKeyboardMarkup:
    seen: set[str] = set()
    rows: list[list[InlineKeyboardButton]] = []
    for meter_type in meter_types:
        if meter_type in seen:
            continue
        seen.add(meter_type)
        rows.append(
            [
                InlineKeyboardButton(
                    text=METER_TYPES[meter_type],
                    callback_data=f"price_type:{meter_type}",
                )
            ]
        )
    rows.append(
        [InlineKeyboardButton(text="↩️ Вернуться в меню", callback_data=CB_BACK_MENU)]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
