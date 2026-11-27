"""Async SQLite repository for customers and cleaning orders."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import aiosqlite


class Database:
    def __init__(self, path: str, timezone: str = "Asia/Almaty") -> None:
        self.path = path
        self.timezone = ZoneInfo(timezone)
        self.connection: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = await aiosqlite.connect(self.path)
        self.connection.row_factory = aiosqlite.Row
        await self.connection.execute("PRAGMA foreign_keys = ON")
        await self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS customers (
                telegram_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL REFERENCES customers(telegram_id),
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                cleaning_type TEXT NOT NULL,
                area INTEGER NOT NULL,
                addons TEXT NOT NULL DEFAULT '[]',
                price INTEGER NOT NULL,
                scheduled_at TEXT NOT NULL,
                comment TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'new',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_orders_created ON orders(created_at);
            """
        )
        await self.connection.commit()

    def _db(self) -> aiosqlite.Connection:
        if self.connection is None:
            raise RuntimeError("База данных не инициализирована")
        return self.connection

    async def upsert_customer(self, telegram_id: int, username: str | None, full_name: str) -> None:
        await self._db().execute(
            """INSERT INTO customers(telegram_id, username, full_name, created_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(telegram_id) DO UPDATE SET username=excluded.username,
               full_name=excluded.full_name""",
            (telegram_id, username, full_name, datetime.now(self.timezone).isoformat(timespec="seconds")),
        )
        await self._db().commit()

    async def create_order(self, data: dict[str, Any]) -> int:
        now = datetime.now(self.timezone).isoformat(timespec="seconds")
        cursor = await self._db().execute(
            """INSERT INTO orders(customer_id, customer_name, phone, address, cleaning_type,
               area, addons, price, scheduled_at, comment, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (data["customer_id"], data["customer_name"], data["phone"], data["address"],
             data["cleaning_type"], data["area"], json.dumps(data["addons"], ensure_ascii=False),
             data["price"], data["scheduled_at"], data["comment"], now, now),
        )
        await self._db().commit()
        return int(cursor.lastrowid)

    @staticmethod
    def _order(row: aiosqlite.Row) -> dict[str, Any]:
        result = dict(row)
        result["addons"] = json.loads(result["addons"])
        return result

    async def get_order(self, order_id: int) -> dict[str, Any] | None:
        cursor = await self._db().execute("SELECT * FROM orders WHERE id=?", (order_id,))
        row = await cursor.fetchone()
        return self._order(row) if row else None

    async def customer_orders(self, customer_id: int, limit: int = 10) -> list[dict[str, Any]]:
        cursor = await self._db().execute(
            "SELECT * FROM orders WHERE customer_id=? ORDER BY id DESC LIMIT ?", (customer_id, limit)
        )
        return [self._order(row) for row in await cursor.fetchall()]

    async def recent_orders(self, limit: int = 20) -> list[dict[str, Any]]:
        cursor = await self._db().execute("SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,))
        return [self._order(row) for row in await cursor.fetchall()]

    async def set_status(self, order_id: int, status: str) -> bool:
        cursor = await self._db().execute(
            "UPDATE orders SET status=?, updated_at=? WHERE id=?",
            (status, datetime.now(self.timezone).isoformat(timespec="seconds"), order_id),
        )
        await self._db().commit()
        return cursor.rowcount > 0

    async def customer_ids(self) -> list[int]:
        cursor = await self._db().execute("SELECT telegram_id FROM customers")
        return [int(row[0]) for row in await cursor.fetchall()]

    async def counts_since(self, start_iso: str) -> int:
        cursor = await self._db().execute("SELECT COUNT(*) FROM orders WHERE created_at >= ?", (start_iso,))
        row = await cursor.fetchone()
        return int(row[0])

    async def close(self) -> None:
        if self.connection is not None:
            await self.connection.close()
            self.connection = None
