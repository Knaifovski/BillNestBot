from aiogram.fsm.state import State, StatesGroup


class SetupStates(StatesGroup):
    entering_count = State()
    selecting_meter_type = State()
    entering_readings = State()
    entering_costs = State()


class ReportStates(StatesGroup):
    confirming_prices = State()
    entering_readings = State()


class PriceChangeStates(StatesGroup):
    selecting_type = State()
    entering_cost = State()
