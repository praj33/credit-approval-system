from pathlib import Path
from django.core.management.base import BaseCommand
from django.conf import settings
from loans.tasks import ingest_customers_from_excel, ingest_loans_from_excel


class Command(BaseCommand):
    help = "Trigger background ingestion of seed Excel files"

    def handle(self, *args, **options):
        base_dir = Path(settings.BASE_DIR)
        customer_path = base_dir / settings.CUSTOMER_EXCEL_PATH
        loan_path = base_dir / settings.LOAN_EXCEL_PATH

        ingest_customers_from_excel.delay(str(customer_path))
        ingest_loans_from_excel.delay(str(loan_path))

        self.stdout.write(self.style.SUCCESS(f"Queued ingestion for {customer_path} and {loan_path}"))
