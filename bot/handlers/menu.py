from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.constants import CB_BACK_MENU, CB_CHANGE_PRICES, CB_NEW_REPORT, CB_RESET
from bot.database import reset_user, user_is_configured
from bot.handlers.setup import start_setup
from bot.keyboards import main_menu_keyboard
from bot.states import PriceChangeStates, ReportStates

router = Router()


async def show_main_menu(target: Message, state: FSMContext, text: str | None = None) -> None:
    await state.clear()
    await target.answer(
        text or "Главное меню. Выберите действие:",
        reply_markup=main_menu_keyboard(),
    )


@router.callback_query(F.data == CB_BACK_MENU)
async def back_to_menu(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message or not callback.from_user:
        return

    configured = await user_is_configured(callback.from_user.id)
    current_state = await state.get_state()

    stage2_states = {
        ReportStates.confirming_prices.state,
        ReportStates.entering_readings.state,
        PriceChangeStates.selecting_type.state,
        PriceChangeStates.entering_cost.state,
    }

    if current_state in stage2_states or configured:
        await callback.answer("Возврат в меню.")
        await show_main_menu(
            callback.message,
            state,
            "Действие отменено. Вы вернулись в главное меню.",
        )
        return

    await callback.answer()
    await show_main_menu(callback.message, state)


@router.callback_query(F.data == CB_RESET)
async def reset_data(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message or not callback.from_user:
        return

    await reset_user(callback.from_user.id)
    await callback.answer("Данные сброшены.")
    await start_setup(callback.message, state)


@router.callback_query(F.data == CB_NEW_REPORT)
async def new_report_entry(callback: CallbackQuery, state: FSMContext) -> None:
    from bot.handlers.report import begin_new_report

    if not callback.message:
        return
    await begin_new_report(callback, state)


@router.callback_query(F.data == CB_CHANGE_PRICES)
async def change_prices_entry(callback: CallbackQuery, state: FSMContext) -> None:
    from bot.handlers.prices import begin_price_change

    if not callback.message:
        return
    await begin_price_change(callback, state)
