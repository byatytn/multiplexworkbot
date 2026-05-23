from aiogram.fsm.state import State, StatesGroup


class ApplicationForm(StatesGroup):
    """FSM states for the step-by-step job application flow."""
    full_name = State()
    age = State()
    phone = State()
    comment = State()
