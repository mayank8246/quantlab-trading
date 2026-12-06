"""Seed content for QUANTLAB Academy.

Honesty rules for this content:
* Examples use FICTIONAL numbers unless a dated, well-known fact is stated (and those are phrased cautiously).
* References are real, checkable organisations/books/documentation pages. No videos are claimed; admins may add their own.
* Nothing here is investment advice or a recommendation to trade any instrument.
"""

from __future__ import annotations

from app.academy_content import derivatives, investing, markets, quant, styles, technical, world_markets
from app.academy_content.helpers import Course

ALL_COURSES: list[Course] = [
    *markets.COURSES, *styles.COURSES, *investing.COURSES, *technical.COURSES, *derivatives.COURSES, *world_markets.COURSES, *quant.COURSES,
]
