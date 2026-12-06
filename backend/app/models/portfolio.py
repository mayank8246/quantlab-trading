from __future__ import annotations

from datetime import date

from sqlalchemy import CheckConstraint, Date, Float, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.user import TimestampMixin

Money = Numeric(18, 6, asdecimal=False)


class Portfolio(TimestampMixin, Base):
    __tablename__ = "portfolios"
    __table_args__ = (
        CheckConstraint("initial_cash > 0", name="ck_pf_initial"),
        CheckConstraint("cash_balance >= 0", name="ck_pf_cash"),
        UniqueConstraint("user_id", "name", name="uq_portfolio_user_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="Paper portfolio")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    initial_cash: Mapped[float] = mapped_column(Money, nullable=False)
    cash_balance: Mapped[float] = mapped_column(Money, nullable=False)

    holdings: Mapped[list["PortfolioHolding"]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")


class PortfolioHolding(Base):
    __tablename__ = "portfolio_holdings"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_hold_qty"),
        CheckConstraint("avg_cost > 0", name="ck_hold_cost"),
        UniqueConstraint("portfolio_id", "instrument_id", name="uq_holding"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    avg_cost: Mapped[float] = mapped_column(Money, nullable=False)
    realised_pnl: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    portfolio: Mapped[Portfolio] = relationship(back_populates="holdings")


class PortfolioTransaction(TimestampMixin, Base):
    __tablename__ = "portfolio_transactions"
    __table_args__ = (
        CheckConstraint("side IN ('buy','sell')", name="ck_tx_side"),
        CheckConstraint("quantity > 0 AND price > 0 AND fees >= 0", name="ck_tx_values"),
        Index("ix_tx_portfolio_date", "portfolio_id", "executed_on"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    side: Mapped[str] = mapped_column(String(4), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    price: Mapped[float] = mapped_column(Money, nullable=False)
    fees: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    executed_on: Mapped[date] = mapped_column(Date, nullable=False)
    realised_pnl: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
