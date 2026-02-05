from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd
from celery import shared_task
from django.conf import settings
from django.db import transaction

from .models import Customer, Loan
from .repositories import update_customer_debt
from .services.eligibility import calculate_approved_limit, add_months
from .services.emi import calculate_emi
from .utils.sequence import reset_postgres_sequences


def _normalize_columns(columns) -> list[str]:
    normalized = []
    for col in columns:
        col = str(col).strip().lower()
        col = col.replace(" ", "_").replace("-", "_")
        normalized.append(col)
    return normalized


def _get_value(row, key: str):
    value = row.get(key)
    if pd.isna(value):
        return None
    return value


def _to_decimal(value, default: Decimal = Decimal("0.00")) -> Decimal:
    if value is None:
        return default
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _to_int(value, default: int = 0) -> int:
    if value is None:
        return default
    return int(value)


def _to_date(value) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()


def _data_path(filename: str) -> Path:
    return Path(settings.BASE_DIR) / "data" / filename


@shared_task
def ingest_customers_from_excel() -> dict:
    file_path = _data_path("customer_data.xlsx")
    if not file_path.exists():
        return {"status": "error", "detail": f"File not found: {file_path}"}

    df = pd.read_excel(file_path)
    df.columns = _normalize_columns(df.columns)

    processed = 0
    with transaction.atomic():
        for _, row in df.iterrows():
            row = row.to_dict()
            customer_id = _get_value(row, "customer_id") or _get_value(row, "id")
            phone_number = _get_value(row, "phone_number")

            if customer_id is None and not phone_number:
                continue

            monthly_salary = _to_decimal(_get_value(row, "monthly_salary"))
            approved_limit = _get_value(row, "approved_limit")
            approved_limit = _to_decimal(approved_limit) if approved_limit is not None else calculate_approved_limit(monthly_salary)

            defaults = {
                "first_name": str(_get_value(row, "first_name") or "").strip(),
                "last_name": str(_get_value(row, "last_name") or "").strip(),
                "age": _to_int(_get_value(row, "age")),
                "phone_number": str(phone_number) if phone_number is not None else f"seed-{customer_id}",
                "monthly_salary": monthly_salary,
                "approved_limit": approved_limit,
                "current_debt": _to_decimal(_get_value(row, "current_debt")),
            }

            if customer_id is not None:
                Customer.objects.update_or_create(id=int(customer_id), defaults=defaults)
            else:
                Customer.objects.update_or_create(phone_number=defaults["phone_number"], defaults=defaults)

            processed += 1

    reset_postgres_sequences(app_labels=["loans"])
    return {"status": "ok", "processed": processed}


@shared_task

def ingest_loans_from_excel() -> dict:
    file_path = _data_path("loan_data.xlsx")
    if not file_path.exists():
        return {"status": "error", "detail": f"File not found: {file_path}"}

    df = pd.read_excel(file_path)
    df.columns = _normalize_columns(df.columns)

    processed = 0
    touched_customers = set()

    with transaction.atomic():
        for _, row in df.iterrows():
            row = row.to_dict()
            loan_id = _get_value(row, "loan_id") or _get_value(row, "id")
            customer_id = _get_value(row, "customer_id")
            if customer_id is None:
                continue

            try:
                customer = Customer.objects.get(id=int(customer_id))
            except Customer.DoesNotExist:
                continue

            loan_amount = _to_decimal(_get_value(row, "loan_amount"))
            tenure = _to_int(_get_value(row, "tenure"), 1)
            interest_rate = _to_decimal(_get_value(row, "interest_rate"), Decimal("0.00"))
            monthly_installment_val = _get_value(row, "monthly_installment") or _get_value(row, "monthly_payment")
            monthly_installment = (
                _to_decimal(monthly_installment_val)
                if monthly_installment_val is not None
                else calculate_emi(loan_amount, interest_rate, tenure)
            )
            emis_paid_on_time = _to_int(_get_value(row, "emis_paid_on_time"), 0)
            start_date = _to_date(_get_value(row, "start_date")) or date.today()
            end_date = _to_date(_get_value(row, "end_date")) or add_months(start_date, tenure)
            is_active_val = _get_value(row, "is_active")
            if is_active_val is None:
                is_active = end_date >= date.today()
            else:
                is_active = bool(is_active_val)

            defaults = {
                "customer": customer,
                "loan_amount": loan_amount,
                "tenure": tenure,
                "interest_rate": interest_rate,
                "monthly_installment": monthly_installment,
                "emis_paid_on_time": emis_paid_on_time,
                "start_date": start_date,
                "end_date": end_date,
                "is_active": is_active,
            }

            if loan_id is not None:
                Loan.objects.update_or_create(id=int(loan_id), defaults=defaults)
            else:
                Loan.objects.create(**defaults)

            touched_customers.add(customer.id)
            processed += 1

    for customer_id in touched_customers:
        customer = Customer.objects.get(id=customer_id)
        update_customer_debt(customer)

    reset_postgres_sequences(app_labels=["loans"])
    return {"status": "ok", "processed": processed}
