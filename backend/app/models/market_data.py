from __future__ import annotations

from datetime import date

from sqlalchemy import BigInteger, CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

Price = Numeric(18, 6, asdecimal=False)


class MarketData(Base):
    __tablename__ = "market_data"
    __table_args__ = (
        UniqueConstraint("instrument_id", "trade_date", name="uq_market_instrument_date"),
        Index("ix_market_instrument_date", "instrument_id", "trade_date"),
        CheckConstraint("open > 0 AND high > 0 AND low > 0 AND close > 0", name="ck_md_positive"),
        CheckConstraint("high >= low", name="ck_md_high_low"),
        CheckConstraint("high >= open AND high >= close", name="ck_md_high"),
        CheckConstraint("low <= open AND low <= close", name="ck_md_low"),
        CheckConstraint("volume >= 0", name="ck_md_volume"),
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False)
    data_source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    open: Mapped[float] = mapped_column(Price, nullable=False)
    high: Mapped[float] = mapped_column(Price, nullable=False)
    low: Mapped[float] = mapped_column(Price, nullable=False)
    close: Mapped[float] = mapped_column(Price, nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
