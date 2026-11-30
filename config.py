"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_chat_id: int
    admin_ids: frozenset[int]
    database_url: str
    timezone: str
    log_level: str


def load_config() -> Config:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Не задан BOT_TOKEN. Скопируйте .env.example в .env и заполните настройки.")
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("Не задан DATABASE_URL. Укажите URL PostgreSQL из настроек Supabase.")
    if database_url.startswith("postgres://"):
        database_url = "postgresql+asyncpg://" + database_url.removeprefix("postgres://")
    elif database_url.startswith("postgresql://"):
        database_url = "postgresql+asyncpg://" + database_url.removeprefix("postgresql://")
    elif not database_url.startswith("postgresql+asyncpg://"):
        raise RuntimeError(
            "DATABASE_URL должен быть строкой PostgreSQL-подключения из Supabase → Connect "
            "(начинается с postgresql://), а не HTTPS-адресом проекта."
        )
    # asyncpg uses `ssl`, whereas Supabase's standard URI commonly uses `sslmode`.
    parts = urlsplit(database_url)
    query = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key in {"pgbouncer", "channel_binding"}:
            continue
        query.append(("ssl" if key == "sslmode" else key, value))
    if parts.hostname and parts.hostname.endswith((".supabase.co", ".pooler.supabase.com")):
        if not any(key == "ssl" for key, _ in query):
            query.append(("ssl", "require"))
    if parts.hostname and parts.hostname.endswith("pooler.supabase.com"):
        if not any(key == "prepared_statement_cache_size" for key, _ in query):
            query.append(("prepared_statement_cache_size", "0"))
    database_url = urlunsplit(parts._replace(query=urlencode(query)))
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
        database_url=database_url,
        timezone=os.getenv("TIMEZONE", "Asia/Almaty"),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
