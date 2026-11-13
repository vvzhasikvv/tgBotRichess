"""Entry point for the Richess cleaning service Telegram bot."""

import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import load_config
from database.db import Database
from handlers import admin, client, order, start


async def main() -> None:
    config = load_config()
    logging.basicConfig(
        level=getattr(logging, config.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    Path(config.database_path).parent.mkdir(parents=True, exist_ok=True)
    db = Database(config.database_path)
    await db.initialize()
    bot = Bot(config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp["db"] = db
    dp["config"] = config
    dp.include_routers(admin.router, order.router, client.router, start.router)
    logging.getLogger(__name__).info("Бот Ричесс запущен")
    try:
        await dp.start_polling(bot)
    finally:
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.getLogger(__name__).info("Работа бота остановлена")
