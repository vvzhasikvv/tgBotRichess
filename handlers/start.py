from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from keyboards.menu import main_menu

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, db) -> None:
    user = message.from_user
    if user:
        await db.upsert_customer(user.id, user.username, user.full_name)
    await message.answer(
        "Здравствуйте! Вы в боте клининговой компании <b>«Ричесс»</b> в Астане.\n"
        "Поможем выбрать услугу, рассчитать стоимость и оформить заказ.",
        reply_markup=main_menu(),
    )
