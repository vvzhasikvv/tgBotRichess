import html

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery

from keyboards.menu import main_menu
from services.catalog import ADDONS, CLEANINGS, money

router = Router(name="client")


async def _edit_menu(callback: CallbackQuery, text: str) -> None:
    try:
        await callback.message.edit_text(text, reply_markup=main_menu())
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            raise
    await callback.answer()


@router.callback_query(F.data == "menu:home")
async def home(callback: CallbackQuery) -> None:
    await _edit_menu(callback, "Главное меню. Чем можем помочь?")


@router.callback_query(F.data == "menu:services")
async def services(callback: CallbackQuery) -> None:
    lines = ["<b>Услуги и цены</b>"]
    for item in CLEANINGS.values():
        lines.append(f"\n<b>{item.title}</b> — от {money(item.minimum)} (ориентир {money(item.price_per_m2)}/м²)\n{item.description}")
    lines.append("\n<b>Дополнительные услуги</b>")
    lines.extend(f"• {item.title} — {money(item.price)}" for item in ADDONS.values())
    lines.append("\nТочная стоимость зависит от площади и состава работ.")
    await _edit_menu(callback, "\n".join(lines))


@router.callback_query(F.data == "menu:faq")
async def faq(callback: CallbackQuery) -> None:
    await _edit_menu(callback,
        "<b>Вопросы и ответы</b>\n\n"
        "• Сколько длится уборка? Обычно от 2 до 6 часов, в зависимости от площади и типа уборки.\n"
        "• Что нужно подготовить? Достаточно обеспечить доступ в помещение. Инвентарь и средства привезём.\n"
        "• Можно ли добавить услуги? Да, укажите их при расчёте или оформлении заказа.\n"
        "• Когда заказ подтверждён? Администратор свяжется с вами и подтвердит удобное время.",
    )


@router.callback_query(F.data == "menu:contacts")
async def contacts(callback: CallbackQuery) -> None:
    await _edit_menu(callback,
        "<b>Клининговая компания «Ричесс»</b>\nАстана, Казахстан\n"
        "Оставьте заявку в боте, и менеджер свяжется с вами для согласования.\n"
        "Работаем ежедневно, по предварительной записи.",
    )


@router.callback_query(F.data == "menu:orders")
async def my_orders(callback: CallbackQuery, db) -> None:
    rows = await db.customer_orders(callback.from_user.id)
    if not rows:
        text = "У вас пока нет заказов."
    else:
        states = {"new": "Новый", "confirmed": "Подтверждён", "completed": "Выполнен", "cancelled": "Отменён"}
        entries = []
        for order in rows:
            cleaning = CLEANINGS.get(order["cleaning_type"])
            title = cleaning.title if cleaning else order["cleaning_type"]
            entries.append(
                f"<b>Заказ №{order['id']}</b> · {states.get(order['status'], order['status'])}\n"
                f"{html.escape(title)}, {order['area']} м² · {money(order['price'])}\n"
                f"{html.escape(order['scheduled_at'])}"
            )
        text = "<b>Ваши последние заказы</b>\n\n" + "\n\n".join(entries)
    await _edit_menu(callback, text)
