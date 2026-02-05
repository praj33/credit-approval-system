from decimal import Decimal, ROUND_HALF_UP


def calculate_emi(principal: Decimal, annual_interest_rate: Decimal, tenure_months: int) -> Decimal:
    if tenure_months <= 0:
        raise ValueError("tenure_months must be positive")

    rate = (annual_interest_rate / Decimal("12")) / Decimal("100")
    if rate == 0:
        emi = principal / Decimal(tenure_months)
        return emi.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    one_plus_r = Decimal("1") + rate
    numerator = principal * rate * (one_plus_r ** tenure_months)
    denominator = (one_plus_r ** tenure_months) - Decimal("1")
    emi = numerator / denominator
    return emi.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
