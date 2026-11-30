"""Async PostgreSQL repository for customers and cleaning orders."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, select, func, update
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.telegram_id", ondelete="RESTRICT"), nullable=False, index=True)
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    cleaning_type: Mapped[str] = mapped_column(String(64), nullable=False)
    area: Mapped[int] = mapped_column(Integer, nullable=False)
    addons: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="new", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Database:
    def __init__(self, database_url: str, timezone: str = "Asia/Almaty") -> None:
        self.timezone = ZoneInfo(timezone)
        self.engine: AsyncEngine = create_async_engine(
            database_url,
            pool_pre_ping=True,
            connect_args={"statement_cache_size": 0},
        )
        self.sessions = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

    async def initialize(self) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def upsert_customer(self, telegram_id: int, username: str | None, full_name: str) -> None:
        statement = insert(Customer).values(
            telegram_id=telegram_id,
            username=username,
            full_name=full_name,
            created_at=datetime.now(self.timezone),
        )
        statement = statement.on_conflict_do_update(
            index_elements=[Customer.telegram_id],
            set_={"username": statement.excluded.username, "full_name": statement.excluded.full_name},
        )
        async with self.sessions() as session, session.begin():
            await session.execute(statement)

    def _scheduled_datetime(self, value: str | datetime) -> datetime:
        if isinstance(value, str):
            value = datetime.strptime(value, "%d.%m.%Y %H:%M")
        if value.tzinfo is None:
            return value.replace(tzinfo=self.timezone)
        return value.astimezone(self.timezone)

    async def create_order(self, data: dict[str, Any]) -> int:
        now = datetime.now(self.timezone)
        order = Order(
            customer_id=data["customer_id"],
            customer_name=data["customer_name"],
            phone=data["phone"],
            address=data["address"],
            cleaning_type=data["cleaning_type"],
            area=data["area"],
            addons=data["addons"],
            price=data["price"],
            scheduled_at=self._scheduled_datetime(data["scheduled_at"]),
            comment=data["comment"],
            status="new",
            created_at=now,
            updated_at=now,
        )
        async with self.sessions() as session, session.begin():
            session.add(order)
            await session.flush()
            return int(order.id)

    def _order(self, row: Order) -> dict[str, Any]:
        result = {
            "id": row.id,
            "customer_id": row.customer_id,
            "customer_name": row.customer_name,
            "phone": row.phone,
            "address": row.address,
            "cleaning_type": row.cleaning_type,
            "area": row.area,
            "addons": row.addons,
            "price": row.price,
            "scheduled_at": row.scheduled_at.astimezone(self.timezone).strftime("%d.%m.%Y %H:%M"),
            "comment": row.comment,
            "status": row.status,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }
        return result

    async def get_order(self, order_id: int) -> dict[str, Any] | None:
        async with self.sessions() as session:
            row = await session.get(Order, order_id)
            return self._order(row) if row else None

    async def customer_orders(self, customer_id: int, limit: int = 10) -> list[dict[str, Any]]:
        async with self.sessions() as session:
            result = await session.scalars(
                select(Order).where(Order.customer_id == customer_id).order_by(Order.id.desc()).limit(limit)
            )
            return [self._order(row) for row in result]

    async def recent_orders(self, limit: int = 20) -> list[dict[str, Any]]:
        async with self.sessions() as session:
            result = await session.scalars(select(Order).order_by(Order.id.desc()).limit(limit))
            return [self._order(row) for row in result]

    async def set_status(self, order_id: int, status: str) -> bool:
        async with self.sessions() as session, session.begin():
            result = await session.execute(
                update(Order)
                .where(Order.id == order_id)
                .values(status=status, updated_at=datetime.now(self.timezone))
            )
            return result.rowcount > 0

    async def customer_ids(self) -> list[int]:
        async with self.sessions() as session:
            result = await session.scalars(select(Customer.telegram_id))
            return [int(customer_id) for customer_id in result]

    async def counts_since(self, start_iso: str | datetime) -> int:
        if isinstance(start_iso, str):
            start = datetime.fromisoformat(start_iso)
        else:
            start = start_iso
        if start.tzinfo is None:
            start = start.replace(tzinfo=self.timezone)
        async with self.sessions() as session:
            count = await session.scalar(select(func.count(Order.id)).where(Order.created_at >= start))
            return int(count or 0)

    async def close(self) -> None:
        await self.engine.dispose()
