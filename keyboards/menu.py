from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧹 Услуги и цены", callback_data="menu:services")],
        [InlineKeyboardButton(text="💰 Рассчитать стоимость", callback_data="quote:start")],
        [InlineKeyboardButton(text="📅 Заказать уборку", callback_data="order:start")],
        [InlineKeyboardButton(text="📋 Мои заказы", callback_data="menu:orders")],
        [InlineKeyboardButton(text="❓ Вопросы и ответы", callback_data="menu:faq"),
         InlineKeyboardButton(text="📞 Контакты", callback_data="menu:contacts")],
    ])


def cleaning_keyboard(prefix: str = "clean") -> InlineKeyboardMarkup:
    from services.catalog import CLEANINGS
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=item.title, callback_data=f"{prefix}:{key}")]
        for key, item in CLEANINGS.items()
    ] + [[InlineKeyboardButton(text="↩️ В главное меню", callback_data="menu:home")]])


def addons_keyboard(selected: set[str], prefix: str = "addon") -> InlineKeyboardMarkup:
    from services.catalog import ADDONS
    rows = []
    for key, item in ADDONS.items():
        mark = "✅" if key in selected else "▫️"
        rows.append([InlineKeyboardButton(text=f"{mark} {item.title} · {item.price:,} ₸".replace(",", " "), callback_data=f"{prefix}:toggle:{key}")])
    rows.append([InlineKeyboardButton(text="Готово", callback_data=f"{prefix}:done")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
