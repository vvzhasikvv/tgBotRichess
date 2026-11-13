"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_chat_id: int
    admin_ids: frozenset[int]
    database_path: str
    timezone: str
    log_level: str


def load_config() -> Config:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Не задан BOT_TOKEN. Скопируйте .env.example в .env и заполните настройки.")
    try:
        chat_id = int(os.getenv("ADMIN_CHAT_ID", ""))
        admins = {int(value.strip()) for value in os.getenv("ADMIN_IDS", "").split(",") if value.strip()}
    except ValueError as exc:
        raise RuntimeError("ADMIN_CHAT_ID и ADMIN_IDS должны содержать числовые Telegram ID.") from exc
    if not admins:
        admins.add(chat_id)
    return Config(
        bot_token=token,
        admin_chat_id=chat_id,
        admin_ids=frozenset(admins),
        database_path=os.getenv("DATABASE_PATH", "data/richess.db"),
        timezone=os.getenv("TIMEZONE", "Asia/Almaty"),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
