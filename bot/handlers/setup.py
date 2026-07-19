from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.constants import CB_SETUP_TYPE_PREFIX, MAX_METERS, METER_TYPES, METER_UNITS
from bot.database import ensure_user, finish_setup, reset_user, save_user_meters, user_is_configured
from bot.keyboards import main_menu_keyboard, meter_type_choice_keyboard
from bot.states import SetupStates

router = Router()


async def start_setup(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(SetupStates.entering_count)
    await message.answer(
        "👋 Добро пожаловать! Это бот для подсчёта ЖКХ по квартире.\n\n"
        f"Сколько у вас счётчиков? Введите число от 1 до {MAX_METERS}.",
    )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return

    user_id = message.from_user.id
    await ensure_user(user_id)

    if await user_is_configured(user_id):
        await state.clear()
        await message.answer(
            "Главное меню. Выберите действие:",
            reply_markup=main_menu_keyboard(),
        )
        return

    await start_setup(message, state)


@router.message(SetupStates.entering_count)
async def process_meter_count(message: Message, state: FSMContext) -> None:
    if not message.text:
        return

    count = parse_positive_int(message.text)
    if count is None or count > MAX_METERS:
        await message.answer(
            f"Пожалуйста, введите целое число от 1 до {MAX_METERS}."
        )
        return

    await state.update_data(
        meter_count=count,
        meter_types=[],
        type_index=0,
        reading_index=0,
        readings=[],
        cost_types=[],
        cost_index=0,
        costs={},
    )
    await state.set_state(SetupStates.selecting_meter_type)
    await ask_meter_type(message, state)


async def ask_meter_type(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    index: int = data["type_index"]
    count: int = data["meter_count"]

    await message.answer(
        f"Счётчик {index + 1} из {count}.\n"
        "Выберите тип этого счётчика:",
        reply_markup=meter_type_choice_keyboard(),
    )


@router.callback_query(
    F.data.startswith(CB_SETUP_TYPE_PREFIX),
    SetupStates.selecting_meter_type,
)
async def process_meter_type(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.data or not callback.message:
        return

    meter_type = callback.data.removeprefix(CB_SETUP_TYPE_PREFIX)
    data = await state.get_data()
    meter_types: list[str] = list(data.get("meter_types", []))
    meter_types.append(meter_type)

    next_index = data["type_index"] + 1
    if next_index < data["meter_count"]:
        await state.update_data(meter_types=meter_types, type_index=next_index)
        await callback.message.edit_text(
            f"Счётчик {next_index + 1} из {data['meter_count']}.\n"
            "Выберите тип этого счётчика:",
            reply_markup=meter_type_choice_keyboard(),
        )
        await callback.answer()
        return

    unique_types = list(dict.fromkeys(meter_types))
    await state.update_data(
        meter_types=meter_types,
        type_index=next_index,
        reading_index=0,
        readings=[],
        cost_types=unique_types,
        cost_index=0,
        costs={},
    )
    await state.set_state(SetupStates.entering_readings)
    await callback.message.edit_text(
        f"✅ Типы всех {data['meter_count']} счётчиков сохранены."
    )
    await ask_next_reading(callback.message, state)
    await callback.answer()


async def ask_next_reading(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    meter_types: list[str] = data["meter_types"]
    index: int = data["reading_index"]

    if index >= len(meter_types):
        await state.update_data(cost_index=0)
        await state.set_state(SetupStates.entering_costs)
        await ask_next_cost(message, state)
        return

    meter_type = meter_types[index]
    await message.answer(
        f"Счётчик {index + 1} из {len(meter_types)} — "
        f"«{METER_TYPES[meter_type]}».\n\n"
        f"Введите показания за <b>предыдущий отчётный период</b>.\n"
        f"Значение должно быть положительным целым числом.",
        parse_mode="HTML",
    )


async def ask_next_cost(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    cost_types: list[str] = data["cost_types"]
    index: int = data["cost_index"]
    meter_type = cost_types[index]
    unit = METER_UNITS[meter_type]

    await message.answer(
        f"Введите стоимость за 1 {unit} для «{METER_TYPES[meter_type]}».\n"
        f"Укажите положительное число (можно с копейками, например 5.47).",
    )


@router.message(SetupStates.entering_readings)
async def process_setup_reading(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text:
        return

    value = parse_positive_int(message.text)
    if value is None:
        await message.answer("Пожалуйста, введите положительное целое число.")
        return

    data = await state.get_data()
    index: int = data["reading_index"]
    readings: list[int] = list(data.get("readings", []))
    readings.append(value)

    await state.update_data(readings=readings, reading_index=index + 1)
    await ask_next_reading(message, state)


@router.message(SetupStates.entering_costs)
async def process_setup_cost(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text:
        return

    value = parse_positive_float(message.text)
    if value is None:
        await message.answer("Пожалуйста, введите положительное число.")
        return

    data = await state.get_data()
    cost_types: list[str] = data["cost_types"]
    index: int = data["cost_index"]
    meter_type = cost_types[index]

    costs: dict[str, float] = dict(data.get("costs", {}))
    costs[meter_type] = value

    next_index = index + 1
    if next_index < len(cost_types):
        await state.update_data(costs=costs, cost_index=next_index)
        await ask_next_cost(message, state)
        return

    user_id = message.from_user.id
    await save_user_meters(
        user_id,
        data["meter_types"],
        data["readings"],
        costs,
    )
    await finish_setup(user_id)
    await state.clear()

    await message.answer(
        "✅ Настройка завершена! Теперь вы можете пользоваться основным меню.",
        reply_markup=main_menu_keyboard(),
    )


def parse_positive_int(text: str) -> int | None:
    text = text.strip().replace(" ", "")
    if not text.isdigit():
        return None
    value = int(text)
    return value if value > 0 else None


def parse_positive_float(text: str) -> float | None:
    text = text.strip().replace(",", ".").replace(" ", "")
    try:
        value = float(text)
    except ValueError:
        return None
    return value if value > 0 else None
