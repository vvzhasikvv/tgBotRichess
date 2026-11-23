"""Admin-only order management, broadcasts, and statistics."""

import html
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from services.catalog import CLEANINGS, money

router = Router(name="admin")
logger = logging.getLogger(__name__)

STATUS_LABELS = {"new": "Новый", "confirmed": "Подтверждён", "completed": "Выполнен", "cancelled": "Отменён"}
ALLOWED_TRANSITIONS = {"new": {"confirmed", "cancelled"}, "confirmed": {"completed", "cancelled"}}


class BroadcastFlow(StatesGroup):
    message = State()


def _is_admin(user_id: int, config) -> bool:
    return user_id in config.admin_ids


def _status_keyboard(order_id: int, status: str) -> InlineKeyboardMarkup | None:
    available = ALLOWED_TRANSITIONS.get(status, set())
    if not available:
        return None
    labels = {"confirmed": "✅ Подтвердить", "completed": "🏁 Выполнен", "cancelled": "❌ Отменить"}
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=labels[target], callback_data=f"admin:status:{order_id}:{target}")]
        for target in ("confirmed", "completed", "cancelled") if target in available
    ])


@router.message(Command("orders"))
async def orders_command(message: Message, db, config) -> None:
    if not _is_admin(message.from_user.id, config):
        await message.answer("Команда доступна только администратору.")
        return
    rows = await db.recent_orders(20)
    if not rows:
        await message.answer("Заказов пока нет.")
        return
    for order in rows:
        cleaning = CLEANINGS.get(order["cleaning_type"])
        title = cleaning.title if cleaning else order["cleaning_type"]
        text = (
            f"<b>Заказ №{order['id']} · {STATUS_LABELS.get(order['status'], order['status'])}</b>\n"
            f"{html.escape(order['customer_name'])} · {html.escape(order['phone'])}\n"
            f"{html.escape(title)}, {order['area']} м² · {money(order['price'])}\n"
            f"{html.escape(order['scheduled_at'])}\n{html.escape(order['address'])}"
        )
        await message.answer(text, reply_markup=_status_keyboard(order["id"], order["status"]))


@router.callback_query(F.data.startswith("admin:status:"))
async def change_status(callback: CallbackQuery, db, config, bot) -> None:
    if not _is_admin(callback.from_user.id, config):
        await callback.answer("Действие доступно только администратору", show_alert=True)
        return
    try:
        _, _, order_id_text, new_status = callback.data.split(":")
        order_id = int(order_id_text)
    except (ValueError, AttributeError):
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    order = await db.get_order(order_id)
    if order is None:
        await callback.answer("Заказ не найден", show_alert=True)
        return
    if new_status not in ALLOWED_TRANSITIONS.get(order["status"], set()):
        await callback.answer("Такой переход статуса недоступен", show_alert=True)
        return
    await db.set_status(order_id, new_status)
    label = STATUS_LABELS[new_status]
    try:
        await bot.send_message(
            order["customer_id"],
            f"Статус вашего заказа №{order_id} изменён: <b>{label}</b>.",
        )
    except Exception:
        logger.exception("Не удалось отправить клиенту уведомление по order_id=%s", order_id)
    await callback.message.edit_reply_markup(reply_markup=_status_keyboard(order_id, new_status))
    await callback.answer(f"Заказ №{order_id}: {label}")


@router.message(Command("broadcast"))
async def broadcast_start(message: Message, state: FSMContext, config) -> None:
    if not _is_admin(message.from_user.id, config):
        await message.answer("Команда доступна только администратору.")
        return
    await state.set_state(BroadcastFlow.message)
    await message.answer("Отправьте текст рассылки одним сообщением. Для отмены — /cancel.")


@router.message(BroadcastFlow.message, Command("cancel"))
async def broadcast_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Рассылка отменена.")


@router.message(BroadcastFlow.message)
async def broadcast_send(message: Message, state: FSMContext, db, config, bot) -> None:
    if not _is_admin(message.from_user.id, config):
        await state.clear()
        return
    text = (message.text or "").strip()
    if not text:
        await message.answer("Нужен текст сообщения. Отправьте текст или /cancel:")
        return
    if len(text) > 4000:
        await message.answer("Сообщение слишком длинное. Максимум 4 000 символов:")
        return
    await state.clear()
    sent = failed = 0
    for customer_id in await db.customer_ids():
        try:
            await bot.send_message(customer_id, html.escape(text))
            sent += 1
        except Exception:
            failed += 1
            logger.exception("Не удалось отправить рассылку telegram_id=%s", customer_id)
    await message.answer(f"Рассылка завершена. Доставлено: {sent}, ошибок: {failed}.")


@router.message(Command("stats"))
async def stats_command(message: Message, db, config) -> None:
    if not _is_admin(message.from_user.id, config):
        await message.answer("Команда доступна только администратору.")
        return
    now = datetime.now(ZoneInfo(config.timezone))
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = (midnight - timedelta(days=midnight.weekday()))
    today_count = await db.counts_since(midnight.isoformat(timespec="seconds"))
    week_count = await db.counts_since(week_start.isoformat(timespec="seconds"))
    await message.answer(
        f"<b>Статистика заказов</b>\nСегодня ({now:%d.%m.%Y}): {today_count}\n"
        f"С начала недели: {week_count}"
    )
