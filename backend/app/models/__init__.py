"""Import every model so that Base.metadata knows all tables (needed by Alembic and create_all)."""

from app.models.backtest import Backtest, BacktestEquityPoint, BacktestMetric, BacktestTrade  # noqa: F401
from app.models.instrument import DataSource, Instrument  # noqa: F401
from app.models.market_data import MarketData  # noqa: F401
from app.models.portfolio import Portfolio, PortfolioHolding, PortfolioTransaction  # noqa: F401
from app.models.research import ReportItem, ResearchNote, ResearchReport  # noqa: F401
from app.models.strategy import Strategy, StrategyParameter  # noqa: F401
from app.models.user import User, UserSettings  # noqa: F401
from app.models.academy import (  # noqa: F401
    Course, CourseModule, LearningCertificate, Lesson, LessonProgress, LessonResource, Quiz, QuizAttempt, QuizQuestion, SavedLesson, UserEnrollment,
)
