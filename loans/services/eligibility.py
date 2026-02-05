import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from django.db.models import QuerySet
from .emi import calculate_emi
from ..models import Customer, Loan

LAKH = Decimal("100000")


def round_to_nearest_lakh(amount: Decimal) -> Decimal:
    return (amount / LAKH).to_integral_value(rounding=ROUND_HALF_UP) * LAKH


def calculate_approved_limit(monthly_income: Decimal) -> Decimal:
    return round_to_nearest_lakh(Decimal("36") * monthly_income)


def add_months(start_date: date, months: int) -> date:
    month_index = start_date.month - 1 + months
    year = start_date.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start_date.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _credit_score(customer: Customer, loans: QuerySet[Loan]) -> int:
    if not loans.exists():
        return 90

    score = 100
    total_tenure = 0
    total_paid_on_time = 0
    total_loan_amount = Decimal("0.00")
    current_year = date.today().year
    has_current_year_loan = False

    for loan in loans:
        total_tenure += loan.tenure
        total_paid_on_time += max(loan.emis_paid_on_time, 0)
        total_loan_amount += loan.loan_amount
        if loan.start_date.year == current_year:
            has_current_year_loan = True

    if total_tenure > 0:
        on_time_ratio = total_paid_on_time / total_tenure
        score -= int((1 - on_time_ratio) * 40)

    if loans.count() > 5:
        score -= min(20, (loans.count() - 5) * 5)

    if total_loan_amount > customer.approved_limit * Decimal("2"):
        score -= 20
    elif total_loan_amount > customer.approved_limit:
        score -= 10

    if not has_current_year_loan:
        score -= 10

    return max(min(score, 100), 0)


def evaluate_eligibility(*, customer: Customer, loan_amount: Decimal, interest_rate: Decimal, tenure: int) -> dict:
    loans = customer.loans.all()
    active_loans = customer.loans.filter(is_active=True)

    total_current_loan_amount = sum((loan.loan_amount for loan in active_loans), Decimal("0.00"))
    if total_current_loan_amount > customer.approved_limit:
        credit_score = 0
    else:
        credit_score = _credit_score(customer, loans)

    min_rate = Decimal("0.00")
    approval = True

    if credit_score > 50:
        min_rate = Decimal("0.00")
    elif 30 < credit_score <= 50:
        min_rate = Decimal("12.00")
    elif 10 < credit_score <= 30:
        min_rate = Decimal("16.00")
    else:
        approval = False

    corrected_interest_rate = interest_rate
    if min_rate > 0 and interest_rate < min_rate:
        corrected_interest_rate = min_rate
        approval = False

    monthly_installment = calculate_emi(loan_amount, corrected_interest_rate, tenure)

    existing_emi_total = sum((loan.monthly_installment for loan in active_loans), Decimal("0.00"))
    if existing_emi_total + monthly_installment > customer.monthly_salary * Decimal("0.50"):
        approval = False

    if credit_score == 0:
        approval = False

    return {
        "approval": approval,
        "credit_score": credit_score,
        "corrected_interest_rate": corrected_interest_rate,
        "monthly_installment": monthly_installment,
    }
