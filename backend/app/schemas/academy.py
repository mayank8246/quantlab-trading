from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
Category = Literal["stock_market", "trading_styles", "investing", "technical_analysis", "derivatives", "forex", "crypto", "quant_finance"]
Level = Literal["beginner", "intermediate", "advanced"]
URL_RE = re.compile(r"^https?://[^\s]+$")


def _slug(v: str) -> str:
    if not SLUG.match(v) or len(v) > 80:
        raise ValueError("slug must be lowercase letters, digits and hyphens (max 80 chars)")
    return v


def _url(v: str) -> str:
    if not URL_RE.match(v):
        raise ValueError("url must start with http:// or https://")
    return v


class RefIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    url: str = Field(max_length=500)
    note: str = Field(default="", max_length=300)

    _u = field_validator("url")(_url)


class ExtraIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(max_length=4000)


class LessonContentIn(BaseModel):
    what: str = Field(max_length=4000)
    why: str = Field(max_length=4000)
    how: str = Field(max_length=6000)
    simple: str = Field(max_length=4000)
    simple_hi: str = Field(default="", max_length=4000)
    technical: str = Field(default="", max_length=6000)
    example: str = Field(max_length=4000)
    mistakes: list[str] = Field(default_factory=list, max_length=12)
    risks: list[str] = Field(default_factory=list, max_length=12)
    exercise: str = Field(max_length=3000)
    extra: list[ExtraIn] = Field(default_factory=list, max_length=12)
    disclaimer: str = Field(default="", max_length=500)


class CourseIn(BaseModel):
    slug: str
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=2000)
    category: Category
    level: Level = "beginner"
    position: int = Field(default=0, ge=0, le=10_000)
    is_published: bool = False
    references: list[RefIn] = Field(default_factory=list, max_length=20)

    _s = field_validator("slug")(_slug)


class CoursePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = Field(default=None, max_length=2000)
    category: Category | None = None
    level: Level | None = None
    position: int | None = Field(default=None, ge=0, le=10_000)
    is_published: bool | None = None
    references: list[RefIn] | None = Field(default=None, max_length=20)


class ModuleIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    position: int = Field(default=0, ge=0, le=10_000)


class LessonIn(BaseModel):
    slug: str
    title: str = Field(min_length=1, max_length=200)
    visual: str | None = Field(default=None, max_length=60)
    est_minutes: int = Field(default=8, ge=1, le=240)
    position: int = Field(default=0, ge=0, le=10_000)
    is_published: bool = False
    content: LessonContentIn

    _s = field_validator("slug")(_slug)


class LessonPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    visual: str | None = Field(default=None, max_length=60)
    est_minutes: int | None = Field(default=None, ge=1, le=240)
    position: int | None = Field(default=None, ge=0, le=10_000)
    is_published: bool | None = None
    content: LessonContentIn | None = None


class QuestionIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    options: list[str] = Field(min_length=2, max_length=6)
    correct_index: int = Field(ge=0)
    explanation: str = Field(default="", max_length=1500)

    @field_validator("options")
    @classmethod
    def _opts(cls, v: list[str]) -> list[str]:
        if any(not o.strip() or len(o) > 300 for o in v):
            raise ValueError("options must be non-empty and at most 300 characters")
        return v


class QuizIn(BaseModel):
    title: str = Field(default="Quick check", max_length=200)
    pass_percent: int = Field(default=70, ge=1, le=100)
    questions: list[QuestionIn] = Field(min_length=1, max_length=30)


class ResourceIn(BaseModel):
    kind: Literal["reference", "link", "video"]
    title: str = Field(min_length=1, max_length=200)
    url: str = Field(max_length=500)

    _u = field_validator("url")(_url)


class AttemptIn(BaseModel):
    answers: list[int | None] = Field(max_length=30)


class CompleteIn(BaseModel):
    completed: bool = True


class GoalIn(BaseModel):
    daily_goal_lessons: int = Field(ge=1, le=20)
