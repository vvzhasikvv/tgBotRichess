"""Public service catalog and price calculation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Cleaning:
    key: str
    title: str
    description: str
    price_per_m2: int
    minimum: int


@dataclass(frozen=True)
class Addon:
    key: str
    title: str
    description: str
    price: int


CLEANINGS = {
    "maintenance": Cleaning("maintenance", "Поддерживающая", "Регулярная уборка жилых комнат, кухни и санузла.", 700, 12000),
    "general": Cleaning("general", "Генеральная", "Глубокая очистка поверхностей и труднодоступных мест.", 1200, 22000),
    "after_repair": Cleaning("after_repair", "После ремонта", "Удаление строительной пыли и следов ремонта.", 1600, 30000),
}

ADDONS = {
    "windows": Addon("windows", "Мытьё окон", "Стоимость зависит от площади остекления.", 8000),
    "fridge": Addon("fridge", "Уборка внутри холодильника", "Мойка полок и внутренних поверхностей.", 4000),
    "oven": Addon("oven", "Уборка внутри духовки", "Очистка камеры и противней.", 5000),
}


def calculate_price(cleaning_key: str, area: int, addon_keys: list[str]) -> int:
    cleaning = CLEANINGS[cleaning_key]
    return max(cleaning.minimum, cleaning.price_per_m2 * area) + sum(ADDONS[key].price for key in addon_keys)


def money(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " ₸"
