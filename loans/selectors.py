from django.db.models import QuerySet
from .models import Customer, Loan


def get_customer_by_id(customer_id: int) -> Customer | None:
    try:
        return Customer.objects.get(id=customer_id)
    except Customer.DoesNotExist:
        return None


def get_customer_by_phone(phone_number: str) -> Customer | None:
    try:
        return Customer.objects.get(phone_number=phone_number)
    except Customer.DoesNotExist:
        return None


def get_loan_by_id(loan_id: int) -> Loan | None:
    try:
        return Loan.objects.get(id=loan_id)
    except Loan.DoesNotExist:
        return None


def get_loans_by_customer(customer: Customer) -> QuerySet[Loan]:
    return Loan.objects.filter(customer=customer).order_by("-start_date")


def get_active_loans_by_customer(customer: Customer) -> QuerySet[Loan]:
    return Loan.objects.filter(customer=customer, is_active=True)
