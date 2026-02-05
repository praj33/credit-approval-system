from datetime import date
from decimal import Decimal
from django.db.models import QuerySet
from ..models import Customer, Loan


def calculate_credit_score(customer: Customer, loans: QuerySet[Loan]) -> int:
    if not loans.exists():
        return 90

    score = 100

    total_tenure = 0
    late_emis = 0
    total_loan_amount = Decimal("0.00")
    current_year = date.today().year
    has_current_year_loan = False

    for loan in loans:
        total_tenure += loan.tenure
        paid_on_time = max(loan.emis_paid_on_time, 0)
        late_emis += max(loan.tenure - paid_on_time, 0)
        total_loan_amount += loan.loan_amount
        if loan.start_date.year == current_year:
            has_current_year_loan = True

    if total_tenure > 0:
        late_ratio = late_emis / total_tenure
        score -= int(min(30, late_ratio * 30))

    if loans.count() > 5:
        score -= min(20, (loans.count() - 5) * 5)

    if total_loan_amount > customer.approved_limit * Decimal("2"):
        score -= 20
    elif total_loan_amount > customer.approved_limit:
        score -= 10

    if not has_current_year_loan:
        score -= 10

    return max(min(score, 100), 0)
