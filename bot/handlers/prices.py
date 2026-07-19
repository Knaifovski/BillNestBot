from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.constants import METER_TYPES, METER_UNITS
from bot.database import get_user_meters, update_unit_cost
from bot.handlers.setup import parse_positive_float
from bot.keyboards import back_to_menu_keyboard, main_menu_keyboard, meter_types_keyboard
from bot.states import PriceChangeStates

router = Router()


async def begin_price_change(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.message:
        return

    meters = await get_user_meters(callback.from_user.id)
    if not meters:
        await callback.answer("Сначала завершите настройку.", show_alert=True)
        return

    meter_types = list(dict.fromkeys(m["meter_type"] for m in meters))
    await state.set_state(PriceChangeStates.selecting_type)

    lines = ["Выберите, стоимость какой единицы вы хотите изменить:\n"]
    seen: set[str] = set()
    for meter in meters:
        meter_type = meter["meter_type"]
        if meter_type in seen:
            continue
        seen.add(meter_type)
        unit = METER_UNITS[meter_type]
        lines.append(
            f"• {METER_TYPES[meter_type]}: "
            f"{meter['unit_cost']:.2f} ₽/{unit}"
        )

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=meter_types_keyboard(meter_types),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("price_type:"), PriceChangeStates.selecting_type)
async def select_price_type(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.data or not callback.message:
        return

    meter_type = callback.data.removeprefix("price_type:")
    await state.update_data(price_meter_type=meter_type)
    await state.set_state(PriceChangeStates.entering_cost)

    unit = METER_UNITS[meter_type]
    await callback.message.edit_text(
        f"Введите новую стоимость за 1 {unit} "
        f"для «{METER_TYPES[meter_type]}».\n"
        f"Укажите положительное число (можно с копейками).",
        reply_markup=back_to_menu_keyboard(),
    )
    await callback.answer()


@router.message(PriceChangeStates.entering_cost)
async def process_new_price(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text:
        return

    value = parse_positive_float(message.text)
    if value is None:
        await message.answer(
            "Пожалуйста, введите положительное число.",
            reply_markup=back_to_menu_keyboard(),
        )
        return

    data = await state.get_data()
    meter_type: str = data["price_meter_type"]
    unit = METER_UNITS[meter_type]

    await update_unit_cost(message.from_user.id, meter_type, value)
    await state.clear()

    await message.answer(
        f"✅ Стоимость для «{METER_TYPES[meter_type]}» "
        f"обновлена: {value:.2f} ₽/{unit}.",
        reply_markup=main_menu_keyboard(),
    )
