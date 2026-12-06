from __future__ import annotations

from dataclasses import dataclass, field

DISCLAIMER = "Educational content only. Not investment advice, not a recommendation, and past performance does not guarantee future results."


@dataclass
class Course:
    slug: str
    title: str
    category: str
    level: str
    summary: str
    modules: list[tuple[str, list[dict]]]
    references: list[dict] = field(default_factory=list)


def ref(title: str, url: str, note: str = "") -> dict:
    return {"title": title, "url": url, "note": note}


NSE = ref("NSE India", "https://www.nseindia.com", "Exchange website: market hours, indices, products")
BSE = ref("BSE India", "https://www.bseindia.com", "Exchange website: SENSEX and listings")
SEBI = ref("SEBI (Securities and Exchange Board of India)", "https://www.sebi.gov.in", "Regulator: investor education and rules")
VARSITY = ref("Zerodha Varsity", "https://zerodha.com/varsity", "Free educational modules on markets, TA and F&O")
RBI = ref("Reserve Bank of India", "https://www.rbi.org.in", "Central bank: currency and monetary policy")


def lesson(slug: str, title: str, visual: str | None, what: str, why: str, how: str, simple: str, hi: str, technical: str, example: str,
           mistakes: list[str], risks: list[str], quiz: list[tuple[str, list[str], int, str]], exercise: str, minutes: int = 8,
           extra: list[tuple[str, str]] | None = None) -> dict:
    """One lesson in the fixed 10-part format:
    what · why · how (detailed) · simple (+Hinglish) · example · visual · mistakes · risks · quiz · exercise (+ technical level and optional extras)."""
    return {
        "slug": slug, "title": title, "visual": visual, "minutes": minutes,
        "content": {"what": what, "why": why, "how": how, "simple": simple, "simple_hi": hi, "technical": technical, "example": example,
                    "mistakes": mistakes, "risks": risks, "exercise": exercise, "extra": [{"title": t, "text": x} for t, x in (extra or [])],
                    "disclaimer": DISCLAIMER},
        "quiz": [{"text": q, "options": o, "correct": c, "explanation": e} for q, o, c, e in quiz],
    }
