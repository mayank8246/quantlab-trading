from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.user import TimestampMixin


class Strategy(TimestampMixin, Base):
    __tablename__ = "strategies"
    __table_args__ = (
        CheckConstraint("type IN ('sma_crossover','ema_crossover','momentum','mean_reversion')", name="ck_strategy_type"),
        CheckConstraint("position_sizing IN ('fixed_fraction','fixed_quantity')", name="ck_strategy_sizing"),
        CheckConstraint("position_size > 0", name="ck_strategy_size"),
        UniqueConstraint("user_id", "name", name="uq_strategy_user_name"),
        Index("ix_strategies_user", "user_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    allow_short: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    position_sizing: Mapped[str] = mapped_column(String(20), default="fixed_fraction", nullable=False)
    position_size: Mapped[float] = mapped_column(Numeric(18, 6, asdecimal=False), default=1.0, nullable=False)

    parameters: Mapped[list["StrategyParameter"]] = relationship(
        back_populates="strategy", cascade="all, delete-orphan", order_by="StrategyParameter.name"
    )


class StrategyParameter(Base):
    __tablename__ = "strategy_parameters"
    __table_args__ = (UniqueConstraint("strategy_id", "name", name="uq_param_strategy_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy_id: Mapped[int] = mapped_column(ForeignKey("strategies.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)

    strategy: Mapped[Strategy] = relationship(back_populates="parameters")
