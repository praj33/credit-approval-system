from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from .models import Customer, Loan


def create_customer(*, first_name: str, last_name: str, age: int, phone_number: str, monthly_salary: Decimal, approved_limit: Decimal) -> Customer:
    return Customer.objects.create(
        first_name=first_name,
        last_name=last_name,
        age=age,
        phone_number=phone_number,
        monthly_salary=monthly_salary,
        approved_limit=approved_limit,
        current_debt=Decimal("0.00"),
    )


def update_customer_debt(customer: Customer) -> None:
    total_debt = (
        Loan.objects.filter(customer=customer, is_active=True)
        .aggregate(total=Sum("loan_amount"))
        .get("total")
        or Decimal("0.00")
    )
    customer.current_debt = total_debt
    customer.save(update_fields=["current_debt"])


def create_loan(
    *,
    customer: Customer,
    loan_amount: Decimal,
    tenure: int,
    interest_rate: Decimal,
    monthly_installment: Decimal,
    start_date,
    end_date,
) -> Loan:
    with transaction.atomic():
        loan = Loan.objects.create(
            customer=customer,
            loan_amount=loan_amount,
            tenure=tenure,
            interest_rate=interest_rate,
            monthly_installment=monthly_installment,
            emis_paid_on_time=0,
            start_date=start_date,
            end_date=end_date,
            is_active=True,
        )
        update_customer_debt(customer)
    return loan
