"""Small numeric helpers shared by services."""

from __future__ import annotations

import math


def clean_float(v):
    """JSON-safe float: NaN/inf -> None."""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return v
    return None if math.isnan(f) or math.isinf(f) else f


def clean_dict(d: dict) -> dict:
    return {k: clean_float(v) for k, v in d.items()}
