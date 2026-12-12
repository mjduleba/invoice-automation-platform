from decimal import Decimal
from enum import StrEnum

import pytest
from sqlalchemy import DateTime, MetaData, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped

from app.db.base import (
    NAMING_CONVENTION,
    TYPE_ANNOTATION_MAP,
    IdMixin,
    Money,
    Quantity,
    TimestampMixin,
)
from app.db.enums import enum_column


class ScratchStatus(StrEnum):
    OPEN = "open"
    PARTIALLY_PAID = "partially_paid"


class ScratchBase(DeclarativeBase):
    # Same conventions as app Base, but kept out of the app's metadata and migrations
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map = TYPE_ANNOTATION_MAP


class ScratchItem(IdMixin, TimestampMixin, ScratchBase):
    __tablename__ = "scratch_item"
    __table_args__ = ({"prefixes": ["TEMPORARY"]},)

    name: Mapped[str]
    amount: Mapped[Money]
    quantity: Mapped[Quantity]
    status: Mapped[ScratchStatus] = enum_column(ScratchStatus)


# Typed Table handle (ScratchItem.__table__ is typed as a generic FromClause)
SCRATCH_TABLE = ScratchBase.metadata.tables["scratch_item"]


@pytest.fixture
async def scratch_table(db_connection: AsyncConnection) -> None:
    # Temp table lives only inside the test's rolled-back transaction
    await db_connection.run_sync(ScratchBase.metadata.create_all)


def make_item(**overrides: object) -> ScratchItem:
    values: dict[str, object] = {
        "name": "Smith driveway",
        "amount": Decimal("45.00"),
        "quantity": Decimal("1.00"),
        "status": ScratchStatus.OPEN,
    }
    return ScratchItem(**(values | overrides))


def test_column_types_follow_conventions() -> None:
    columns = SCRATCH_TABLE.c
    assert str(columns.amount.type) == "NUMERIC(12, 2)"
    assert str(columns.quantity.type) == "NUMERIC(8, 2)"
    assert str(columns.name.type) == "TEXT"
    assert str(columns.status.type) == "VARCHAR(32)"
    assert isinstance(columns.created_at.type, DateTime)
    assert columns.created_at.type.timezone is True


def test_enum_check_constraint_is_named_by_convention() -> None:
    constraint_names = {constraint.name for constraint in SCRATCH_TABLE.constraints}
    assert "ck_scratch_item_scratch_status" in constraint_names
    assert "pk_scratch_item" in constraint_names


@pytest.mark.usefixtures("scratch_table")
async def test_insert_assigns_id_timestamps_and_stores_enum_value(
    db_session: AsyncSession,
) -> None:
    item = make_item(status=ScratchStatus.PARTIALLY_PAID)
    db_session.add(item)
    await db_session.flush()

    assert item.id > 0
    assert item.created_at.tzinfo is not None
    # The value, not the member name, is what lands in the column
    stored_status = await db_session.scalar(text("SELECT status FROM scratch_item"))
    assert stored_status == "partially_paid"


@pytest.mark.usefixtures("scratch_table")
async def test_update_bumps_updated_at_without_reload(db_session: AsyncSession) -> None:
    item = make_item()
    db_session.add(item)
    await db_session.flush()
    created_updated_at = item.updated_at

    item.name = "Smith driveway and walk"
    await db_session.flush()

    # Readable straight away in async code (set in Python, not expired)
    assert item.updated_at > created_updated_at


@pytest.mark.usefixtures("scratch_table")
async def test_money_rounds_to_cents_in_postgres(db_session: AsyncSession) -> None:
    db_session.add(make_item(amount=Decimal("10.005")))
    await db_session.flush()
    stored_amount = await db_session.scalar(text("SELECT amount FROM scratch_item"))
    assert stored_amount == Decimal("10.01")


@pytest.mark.usefixtures("scratch_table")
async def test_database_rejects_unknown_enum_value(db_session: AsyncSession) -> None:
    # The CHECK constraint guards writes that bypass the ORM
    with pytest.raises(IntegrityError, match="ck_scratch_item_scratch_status"):
        await db_session.execute(
            text(
                "INSERT INTO scratch_item (name, amount, quantity, status) "
                "VALUES ('x', 1, 1, 'bogus')"
            )
        )


@pytest.mark.usefixtures("scratch_table")
async def test_orm_rejects_unknown_enum_value(db_session: AsyncSession) -> None:
    db_session.add(make_item(status="bogus"))
    with pytest.raises(StatementError):
        await db_session.flush()
