from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.constants import CB_PRICES_NOT_OK, CB_PRICES_OK, METER_UNITS
from bot.database import get_user_meters, update_meter_reading
from bot.handlers.setup import parse_positive_int
from bot.keyboards import back_to_menu_keyboard, confirm_prices_keyboard, main_menu_keyboard
from bot.states import ReportStates
from bot.utils import format_meter_label, format_price_list, format_report

router = Router()


async def begin_new_report(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.message:
        return

    meters = await get_user_meters(callback.from_user.id)
    if not meters:
        await callback.answer("Сначала завершите настройку.", show_alert=True)
        return

    await state.set_state(ReportStates.confirming_prices)
    await state.update_data(
        report_meter_ids=[m["id"] for m in meters],
        reading_index=0,
        new_readings={},
    )

    text = (
        "Перед вводом новых показаний проверьте, верны ли текущие тарифы:\n\n"
        f"{format_price_list(meters)}\n\n"
        "Тарифы актуальны?"
    )
    await callback.message.edit_text(text, reply_markup=confirm_prices_keyboard())
    await callback.answer()


@router.callback_query(F.data == CB_PRICES_NOT_OK, ReportStates.confirming_prices)
async def prices_not_ok(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message:
        return

    await state.clear()
    await callback.message.edit_text(
        "Пожалуйста, обновите тарифы через кнопку "
        "«Изменить стоимость единиц ЖКХ» в главном меню, "
        "а затем снова начните новый отчётный период.",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == CB_PRICES_OK, ReportStates.confirming_prices)
async def prices_ok(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message or not callback.from_user or not callback.bot:
        return

    await state.set_state(ReportStates.entering_readings)
    await callback.answer()
    await ask_next_report_reading(
        bot=callback.bot,
        chat_id=callback.message.chat.id,
        user_id=callback.from_user.id,
        state=state,
    )


async def ask_next_report_reading(
    *,
    bot: Bot,
    chat_id: int,
    user_id: int,
    state: FSMContext,
) -> None:
    data = await state.get_data()
    meter_ids: list[int] = data["report_meter_ids"]
    index: int = data["reading_index"]

    if index >= len(meter_ids):
        await finish_report(bot, chat_id, user_id, state)
        return

    meter_id = meter_ids[index]
    meters = await get_user_meters(user_id)
    meter = next(m for m in meters if m["id"] == meter_id)
    label = format_meter_label(meter, meters)
    unit = METER_UNITS[meter["meter_type"]]

    await bot.send_message(
        chat_id,
        f"Счётчик {index + 1} из {len(meter_ids)} — «{label}».\n"
        f"Введите новое показание.\n"
        f"Текущее значение: <b>{meter['last_reading']}</b> {unit}\n"
        f"Новое значение должно быть положительным целым числом "
        f"и не меньше текущего.",
        parse_mode="HTML",
        reply_markup=back_to_menu_keyboard(),
    )


@router.message(ReportStates.entering_readings)
async def process_report_reading(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text or not message.bot:
        return

    value = parse_positive_int(message.text)
    if value is None:
        await message.answer(
            "Пожалуйста, введите положительное целое число.",
            reply_markup=back_to_menu_keyboard(),
        )
        return

    data = await state.get_data()
    meter_ids: list[int] = data["report_meter_ids"]
    index: int = data["reading_index"]
    meter_id = meter_ids[index]

    meters = await get_user_meters(message.from_user.id)
    meter = next(m for m in meters if m["id"] == meter_id)
    previous = meter["last_reading"]

    if value < previous:
        await message.answer(
            f"Новое значение не может быть меньше предыдущего ({previous}). "
            f"Введите корректное показание.",
            reply_markup=back_to_menu_keyboard(),
        )
        return

    new_readings: dict[int, int] = dict(data.get("new_readings", {}))
    new_readings[meter_id] = value

    await state.update_data(new_readings=new_readings, reading_index=index + 1)
    await ask_next_report_reading(
        bot=message.bot,
        chat_id=message.chat.id,
        user_id=message.from_user.id,
        state=state,
    )


async def finish_report(
    bot: Bot,
    chat_id: int,
    user_id: int,
    state: FSMContext,
) -> None:
    data = await state.get_data()
    new_readings: dict[int, int] = data["new_readings"]
    meters = await get_user_meters(user_id)

    report_text = format_report(meters, new_readings)

    for meter_id, reading in new_readings.items():
        await update_meter_reading(meter_id, reading)

    await state.clear()
    await bot.send_message(chat_id, report_text, parse_mode="HTML")
    await bot.send_message(
        chat_id,
        "Главное меню. Выберите действие:",
        reply_markup=main_menu_keyboard(),
    )
