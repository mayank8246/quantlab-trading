from __future__ import annotations

from datetime import date

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, Date, Float, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import TimestampMixin

Money = Numeric(18, 6, asdecimal=False)


class Backtest(TimestampMixin, Base):
    __tablename__ = "backtests"
    __table_args__ = (
        CheckConstraint("initial_capital > 0", name="ck_bt_capital"),
        CheckConstraint("commission_bps >= 0 AND slippage_bps >= 0", name="ck_bt_costs"),
        CheckConstraint("execution IN ('next_open','next_close')", name="ck_bt_exec"),
        CheckConstraint("validation_mode IN ('full','out_of_sample','walk_forward')", name="ck_bt_mode"),
        CheckConstraint("status IN ('completed','failed')", name="ck_bt_status"),
        Index("ix_backtests_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    strategy_id: Mapped[int | None] = mapped_column(ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False)
    benchmark_instrument_id: Mapped[int | None] = mapped_column(ForeignKey("instruments.id", ondelete="SET NULL"), nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    initial_capital: Mapped[float] = mapped_column(Money, nullable=False)
    commission_bps: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    slippage_bps: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    execution: Mapped[str] = mapped_column(String(12), nullable=False, default="next_open")
    validation_mode: Mapped[str] = mapped_column(String(14), nullable=False, default="out_of_sample")
    test_fraction: Mapped[float | None] = mapped_column(Float, nullable=True)
    split_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    config_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    data_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    code_version: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="completed")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class BacktestTrade(Base):
    __tablename__ = "backtest_trades"
    __table_args__ = (
        CheckConstraint("side IN ('long','short')", name="ck_trade_side"),
        Index("ix_trades_backtest", "backtest_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    backtest_id: Mapped[int] = mapped_column(ForeignKey("backtests.id", ondelete="CASCADE"), nullable=False)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    exit_date: Mapped[date] = mapped_column(Date, nullable=False)
    side: Mapped[str] = mapped_column(String(5), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    entry_price: Mapped[float] = mapped_column(Money, nullable=False)
    exit_price: Mapped[float] = mapped_column(Money, nullable=False)
    commission: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pnl: Mapped[float] = mapped_column(Float, nullable=False)
    return_pct: Mapped[float] = mapped_column(Float, nullable=False)
    bars_held: Mapped[int] = mapped_column(Integer, nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class BacktestMetric(Base):
    __tablename__ = "backtest_metrics"
    __table_args__ = (
        CheckConstraint(
            "scope IN ('full','in_sample','out_of_sample','benchmark','benchmark_oos','walk_forward')", name="ck_metric_scope"
        ),
        UniqueConstraint("backtest_id", "scope", "name", name="uq_metric"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    backtest_id: Mapped[int] = mapped_column(ForeignKey("backtests.id", ondelete="CASCADE"), nullable=False)
    scope: Mapped[str] = mapped_column(String(14), nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)


class BacktestEquityPoint(Base):
    __tablename__ = "backtest_equity_points"

    backtest_id: Mapped[int] = mapped_column(ForeignKey("backtests.id", ondelete="CASCADE"), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True)
    equity: Mapped[float] = mapped_column(Money, nullable=False)
    benchmark_equity: Mapped[float | None] = mapped_column(Money, nullable=True)
    cash: Mapped[float] = mapped_column(Money, nullable=False)
    position_qty: Mapped[float] = mapped_column(Float, nullable=False)
    drawdown: Mapped[float] = mapped_column(Float, nullable=False)
