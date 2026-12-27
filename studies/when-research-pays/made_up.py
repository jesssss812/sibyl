"""Made-up forecast files for the tests, in the published files' format."""

from collections.abc import Callable

from reading_list import STRONG


def row(model: str, retrieval: str, attempt: int, yes: float, step: int = 0, **changes: object) -> dict:
    """One saved forecast, in the published files' format."""
    return {"modelName": model, "retrieval": retrieval, "rolloutIndex": attempt, "stepIndex": step, "parseOk": True,
            "mode": "independent", "forecast": {"Yes": yes, "No": 1 - yes},
            "usdTotal": 0.1 if retrieval == "none" else 1.0} | changes  # fmt: skip


def rows(plain: Callable[[int, int], float], researched: Callable[[int, int], float]) -> list[dict]:
    """Every strong model, four tries, with and without research. Each chance comes from (model number, try)."""
    return [row(m, arm, t, chance(i, t)) for arm, chance in (("none", plain), ("baseline", researched))
            for i, m in enumerate(STRONG) for t in range(4)]  # fmt: skip


def question(name: str, prices: tuple[dict, ...] = ({"Yes": 1.0, "No": 0.0},)) -> dict:
    return {"event_id": name, "label": "Yes", "metadata": {"crowd_distributions": list(prices), "domain": "x"}}
