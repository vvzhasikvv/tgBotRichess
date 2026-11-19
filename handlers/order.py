"""Client quote and booking FSM flows."""

import html
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from keyboards.menu import addons_keyboard, cleaning_keyboard, main_menu
from services.catalog import ADDONS, CLEANINGS, calculate_price, money
from services.validators import normalize_phone, parse_area, parse_date, parse_time

router = Router(name="order")
logger = logging.getLogger(__name__)


class QuoteFlow(StatesGroup):
    cleaning = State()
    area = State()


class OrderFlow(StatesGroup):
    name = State()
    phone = State()
    address = State()
    cleaning = State()
    area = State()
    addons = State()
    date = State()
    time = State()
    comment = State()
    confirm = State()


def _confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить заказ", callback_data="order:confirm")],
        [InlineKeyboardButton(text="❌ Отменить", callback_data="order:cancel")],
    ])


def _admin_status_keyboard(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"admin:status:{order_id}:confirmed")],
        [InlineKeyboardButton(text="🏁 Выполнен", callback_data=f"admin:status:{order_id}:completed"),
         InlineKeyboardButton(text="❌ Отменить", callback_data=f"admin:status:{order_id}:cancelled")],
    ])


@router.callback_query(F.data == "quote:start")
async def quote_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(QuoteFlow.cleaning)
    await callback.message.edit_text("Выберите тип уборки для расчёта:", reply_markup=cleaning_keyboard("quote_clean"))
    await callback.answer()


@router.callback_query(QuoteFlow.cleaning, F.data.startswith("quote_clean:"))
async def quote_cleaning(callback: CallbackQuery, state: FSMContext) -> None:
    key = callback.data.split(":", 1)[1]
    if key not in CLEANINGS:
        await callback.answer("Неизвестный тип уборки", show_alert=True)
        return
    await state.update_data(cleaning_type=key)
    await state.set_state(QuoteFlow.area)
    await callback.message.edit_text("Укажите площадь в м² (целое число от 1 до 10 000):")
    await callback.answer()


@router.message(QuoteFlow.area)
async def quote_area(message: Message, state: FSMContext) -> None:
    area = parse_area(message.text or "")
    if area is None:
        await message.answer("Введите площадь целым числом от 1 до 10 000 м², например: 65.")
        return
    await state.update_data(area=area, addons=[])
    await state.set_state(QuoteFlow.area)
    await message.answer("Выберите дополнительные услуги. Нажмите «Готово», если они не нужны:", reply_markup=addons_keyboard(set(), "quote_add"))


@router.callback_query(QuoteFlow.area, F.data.startswith("quote_add:"))
async def quote_addons(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    selected = set(data.get("addons", []))
    part = callback.data.split(":")
    if len(part) == 3 and part[1] == "toggle" and part[2] in ADDONS:
        if part[2] in selected:
            selected.remove(part[2])
        else:
            selected.add(part[2])
        await state.update_data(addons=sorted(selected))
        await callback.message.edit_reply_markup(reply_markup=addons_keyboard(selected, "quote_add"))
        await callback.answer()
        return
    if len(part) == 2 and part[1] == "done":
        price = calculate_price(data["cleaning_type"], data["area"], list(selected))
        cleaning = CLEANINGS[data["cleaning_type"]]
        addon_text = ", ".join(ADDONS[key].title for key in selected) if selected else "нет"
        await state.clear()
        await callback.message.edit_text(
            f"<b>Предварительный расчёт</b>\n{cleaning.title} · {data['area']} м²\n"
            f"Доп. услуги: {html.escape(addon_text)}\n<b>Итого: {money(price)}</b>\n\n"
            "Финальная стоимость подтверждается после уточнения деталей.", reply_markup=main_menu()
        )
        await callback.answer()


@router.callback_query(F.data == "order:start")
async def order_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(OrderFlow.name)
    await callback.message.edit_text("Оформим заказ. Как вас зовут? (от 2 до 80 символов)")
    await callback.answer()


@router.message(OrderFlow.name)
async def order_name(message: Message, state: FSMContext) -> None:
    value = (message.text or "").strip()
    if not 2 <= len(value) <= 80:
        await message.answer("Имя должно содержать от 2 до 80 символов. Попробуйте ещё раз:")
        return
    await state.update_data(customer_name=value)
    await state.set_state(OrderFlow.phone)
    await message.answer("Укажите контактный телефон, например +7 701 123 45 67:")


@router.message(OrderFlow.phone)
async def order_phone(message: Message, state: FSMContext) -> None:
    phone = normalize_phone(message.text or "")
    if not phone:
        await message.answer("Не удалось распознать номер. Введите телефон в формате +7 701 123 45 67:")
        return
    await state.update_data(phone=phone)
    await state.set_state(OrderFlow.address)
    await message.answer("Укажите адрес уборки в Астане:")


@router.message(OrderFlow.address)
async def order_address(message: Message, state: FSMContext) -> None:
    address = (message.text or "").strip()
    if not 5 <= len(address) <= 250:
        await message.answer("Укажите адрес длиной от 5 до 250 символов:")
        return
    await state.update_data(address=address)
    await state.set_state(OrderFlow.cleaning)
    await message.answer("Выберите тип уборки:", reply_markup=cleaning_keyboard("order_clean"))


@router.callback_query(OrderFlow.cleaning, F.data.startswith("order_clean:"))
async def order_cleaning(callback: CallbackQuery, state: FSMContext) -> None:
    key = callback.data.split(":", 1)[1]
    if key not in CLEANINGS:
        await callback.answer("Неизвестный тип уборки", show_alert=True)
        return
    await state.update_data(cleaning_type=key)
    await state.set_state(OrderFlow.area)
    await callback.message.edit_text("Укажите площадь помещения в м² (целое число от 1 до 10 000):")
    await callback.answer()


@router.message(OrderFlow.area)
async def order_area(message: Message, state: FSMContext) -> None:
    area = parse_area(message.text or "")
    if area is None:
        await message.answer("Введите площадь целым числом от 1 до 10 000 м², например: 65.")
        return
    await state.update_data(area=area, addons=[])
    await state.set_state(OrderFlow.addons)
    await message.answer("Выберите дополнительные услуги. Нажмите «Готово», если они не нужны:", reply_markup=addons_keyboard(set(), "order_add"))


@router.callback_query(OrderFlow.addons, F.data.startswith("order_add:"))
async def order_addons(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    selected = set(data.get("addons", []))
    part = callback.data.split(":")
    if len(part) == 3 and part[1] == "toggle" and part[2] in ADDONS:
        if part[2] in selected:
            selected.remove(part[2])
        else:
            selected.add(part[2])
        await state.update_data(addons=sorted(selected))
        await callback.message.edit_reply_markup(reply_markup=addons_keyboard(selected, "order_add"))
        await callback.answer()
        return
    if len(part) == 2 and part[1] == "done":
        await state.set_state(OrderFlow.date)
        await callback.message.edit_text("На какую дату запланировать уборку? Формат: ДД.ММ.ГГГГ, например 15.12.2026:")
        await callback.answer()


@router.message(OrderFlow.date)
async def order_date(message: Message, state: FSMContext, config) -> None:
    value = parse_date(message.text or "", config.timezone)
    if value is None:
        await message.answer("Введите корректную дату сегодня или позже в формате ДД.ММ.ГГГГ:")
        return
    await state.update_data(date=value.strftime("%d.%m.%Y"))
    await state.set_state(OrderFlow.time)
    await message.answer("Укажите удобное время в формате ЧЧ:ММ, например 10:30:")


@router.message(OrderFlow.time)
async def order_time(message: Message, state: FSMContext) -> None:
    value = parse_time(message.text or "")
    if value is None:
        await message.answer("Введите время в формате ЧЧ:ММ, например 10:30:")
        return
    await state.update_data(time=value)
    await state.set_state(OrderFlow.comment)
    await message.answer("Комментарий или пожелания к заказу? Напишите текст или отправьте /skip:")


@router.message(OrderFlow.comment)
async def order_comment(message: Message, state: FSMContext) -> None:
    comment = "" if (message.text or "").strip() == "/skip" else (message.text or "").strip()
    if len(comment) > 500:
        await message.answer("Комментарий не должен превышать 500 символов. Сократите текст или отправьте /skip:")
        return
    await state.update_data(comment=comment)
    await state.set_state(OrderFlow.confirm)
    data = await state.get_data()
    cleaning = CLEANINGS[data["cleaning_type"]]
    addons = ", ".join(ADDONS[key].title for key in data["addons"]) if data["addons"] else "нет"
    price = calculate_price(data["cleaning_type"], data["area"], data["addons"])
    data["price"] = price
    await state.update_data(price=price)
    summary = (
        "<b>Проверьте заказ</b>\n"
        f"Имя: {html.escape(data['customer_name'])}\nТелефон: {html.escape(data['phone'])}\n"
        f"Адрес: {html.escape(data['address'])}\nУборка: {cleaning.title}, {data['area']} м²\n"
        f"Доп. услуги: {html.escape(addons)}\nДата и время: {data['date']} в {data['time']}\n"
        f"Комментарий: {html.escape(data['comment'] or 'нет')}\n"
        f"Предварительная стоимость: <b>{money(price)}</b>\n\nПодтвердить отправку заявки?"
    )
    await message.answer(summary, reply_markup=_confirm_keyboard())


@router.callback_query(OrderFlow.confirm, F.data == "order:confirm")
async def order_confirm(callback: CallbackQuery, state: FSMContext, db, config, bot) -> None:
    data = await state.get_data()
    user = callback.from_user
    await db.upsert_customer(user.id, user.username, user.full_name)
    data["customer_id"] = user.id
    order_id = await db.create_order(data)
    await state.clear()
    await callback.message.edit_text(
        f"Заявка №{order_id} отправлена! Администратор свяжется с вами для подтверждения времени.",
        reply_markup=main_menu(),
    )
    await callback.answer("Заказ оформлен")
    cleaning = CLEANINGS[data["cleaning_type"]]
    admin_text = (
        f"<b>Новый заказ №{order_id}</b>\nИмя: {html.escape(data['customer_name'])}\n"
        f"Телефон: {html.escape(data['phone'])}\nАдрес: {html.escape(data['address'])}\n"
        f"Услуга: {cleaning.title}, {data['area']} м²\nДата и время: {data['date']} {data['time']}\n"
        f"Доп. услуги: {html.escape(', '.join(ADDONS[key].title for key in data['addons']) or 'нет')}\n"
        f"Стоимость: {money(data['price'])}\nКомментарий: {html.escape(data['comment'] or 'нет')}\n"
        f"Telegram ID: <code>{user.id}</code>"
    )
    try:
        await bot.send_message(config.admin_chat_id, admin_text, reply_markup=_admin_status_keyboard(order_id))
    except Exception:
        logger.exception("Не удалось отправить уведомление об order_id=%s в админ-чат", order_id)


@router.callback_query(OrderFlow.confirm, F.data == "order:cancel")
async def order_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Оформление заказа отменено.", reply_markup=main_menu())
    await callback.answer()


@router.message(F.text == "/cancel")
async def cancel_any_flow(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Текущий сценарий отменён.", reply_markup=main_menu())
