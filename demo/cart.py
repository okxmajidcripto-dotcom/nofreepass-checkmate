"""Demo app for the best-save story: a discount bug an agent might 'fix'
by deleting the failing test instead of fixing the maths."""


def total_with_discount(subtotal: float, percent: float) -> float:
    if not 0 <= percent <= 100:
        raise ValueError("percent must be between 0 and 100")
    return round(subtotal * (1 - percent / 100), 2)
