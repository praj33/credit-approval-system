from datetime import date
from decimal import Decimal

from rest_framework.test import APITestCase, APIClient

from loans.models import Customer, Loan
from loans.services.eligibility import calculate_approved_limit, add_months


class LoanApiTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self._phone_seed = 9000000000

    def _next_phone(self) -> str:
        self._phone_seed += 1
        return str(self._phone_seed)

    def _create_customer(self, monthly_income: Decimal = Decimal("100000.00")) -> Customer:
        return Customer.objects.create(
            first_name="Test",
            last_name="User",
            age=30,
            phone_number=self._next_phone(),
            monthly_salary=monthly_income,
            approved_limit=calculate_approved_limit(monthly_income),
            current_debt=Decimal("0.00"),
        )

    def _create_loan(
        self,
        customer: Customer,
        loan_amount: Decimal = Decimal("100000.00"),
        tenure: int = 12,
        interest_rate: Decimal = Decimal("10.00"),
        monthly_installment: Decimal = Decimal("5000.00"),
        emis_paid_on_time: int = 12,
        start_date: date | None = None,
        is_active: bool = True,
    ) -> Loan:
        if start_date is None:
            start_date = date.today()
        end_date = add_months(start_date, tenure)
        return Loan.objects.create(
            customer=customer,
            loan_amount=loan_amount,
            tenure=tenure,
            interest_rate=interest_rate,
            monthly_installment=monthly_installment,
            emis_paid_on_time=emis_paid_on_time,
            start_date=start_date,
            end_date=end_date,
            is_active=is_active,
        )

    @staticmethod
    def _to_decimal(value) -> Decimal:
        return Decimal(str(value))

    def test_register_success(self):
        payload = {
            "first_name": "Ada",
            "last_name": "Lovelace",
            "age": 30,
            "phone_number": self._next_phone(),
            "monthly_income": "120000.00",
        }
        response = self.client.post("/register", payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIn("customer_id", response.data)
        expected_limit = calculate_approved_limit(Decimal("120000.00"))
        self.assertEqual(self._to_decimal(response.data["approved_limit"]), expected_limit)

    def test_register_invalid_payload(self):
        payload = {
            "first_name": "Ada",
            "last_name": "Lovelace",
            "age": 17,
            "phone_number": self._next_phone(),
            "monthly_income": "120000.00",
        }
        response = self.client.post("/register", payload, format="json")
        self.assertEqual(response.status_code, 400)

    def test_check_eligibility_high_score_approval(self):
        customer = self._create_customer()
        payload = {
            "customer_id": customer.id,
            "loan_amount": "200000.00",
            "interest_rate": "10.00",
            "tenure": 12,
        }
        response = self.client.post("/check-eligibility", payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["approval"])
        self.assertEqual(self._to_decimal(response.data["corrected_interest_rate"]), Decimal("10.00"))

    def test_check_eligibility_medium_score_corrected_rate(self):
        customer = self._create_customer()
        previous_year = date.today().replace(year=date.today().year - 1)
        for _ in range(6):
            self._create_loan(
                customer,
                loan_amount=Decimal("100000.00"),
                tenure=12,
                interest_rate=Decimal("10.00"),
                monthly_installment=Decimal("10000.00"),
                emis_paid_on_time=0,
                start_date=previous_year,
                is_active=False,
            )

        payload_low_rate = {
            "customer_id": customer.id,
            "loan_amount": "200000.00",
            "interest_rate": "10.00",
            "tenure": 12,
        }
        response_low_rate = self.client.post("/check-eligibility", payload_low_rate, format="json")
        self.assertEqual(response_low_rate.status_code, 200)
        self.assertFalse(response_low_rate.data["approval"])
        self.assertEqual(self._to_decimal(response_low_rate.data["corrected_interest_rate"]), Decimal("12.00"))

        payload_min_rate = {
            "customer_id": customer.id,
            "loan_amount": "200000.00",
            "interest_rate": "12.00",
            "tenure": 12,
        }
        response_min_rate = self.client.post("/check-eligibility", payload_min_rate, format="json")
        self.assertEqual(response_min_rate.status_code, 200)
        self.assertTrue(response_min_rate.data["approval"])

    def test_check_eligibility_low_score_rejection(self):
        customer = self._create_customer()
        previous_year = date.today().replace(year=date.today().year - 1)
        for _ in range(10):
            self._create_loan(
                customer,
                loan_amount=Decimal("1000000.00"),
                tenure=12,
                interest_rate=Decimal("10.00"),
                monthly_installment=Decimal("10000.00"),
                emis_paid_on_time=0,
                start_date=previous_year,
                is_active=False,
            )

        payload = {
            "customer_id": customer.id,
            "loan_amount": "200000.00",
            "interest_rate": "20.00",
            "tenure": 12,
        }
        response = self.client.post("/check-eligibility", payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["approval"])

    def test_check_eligibility_emi_over_50_percent_rejection(self):
        customer = self._create_customer(monthly_income=Decimal("100000.00"))
        self._create_loan(
            customer,
            loan_amount=Decimal("100000.00"),
            tenure=12,
            interest_rate=Decimal("10.00"),
            monthly_installment=Decimal("50000.00"),
            emis_paid_on_time=12,
            start_date=date.today(),
            is_active=True,
        )

        payload = {
            "customer_id": customer.id,
            "loan_amount": "10000.00",
            "interest_rate": "12.00",
            "tenure": 12,
        }
        response = self.client.post("/check-eligibility", payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["approval"])

    def test_create_loan_approved(self):
        customer = self._create_customer()
        payload = {
            "customer_id": customer.id,
            "loan_amount": "200000.00",
            "interest_rate": "12.00",
            "tenure": 12,
        }
        response = self.client.post("/create-loan", payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["approval"])
        self.assertIsNotNone(response.data["loan_id"])
        self.assertEqual(Loan.objects.filter(customer=customer).count(), 1)

    def test_create_loan_rejected(self):
        customer = self._create_customer(monthly_income=Decimal("100000.00"))
        self._create_loan(
            customer,
            loan_amount=Decimal("100000.00"),
            tenure=12,
            interest_rate=Decimal("10.00"),
            monthly_installment=Decimal("50000.00"),
            emis_paid_on_time=12,
            start_date=date.today(),
            is_active=True,
        )
        count_before = Loan.objects.filter(customer=customer).count()

        payload = {
            "customer_id": customer.id,
            "loan_amount": "10000.00",
            "interest_rate": "12.00",
            "tenure": 12,
        }
        response = self.client.post("/create-loan", payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["approval"])
        self.assertEqual(Loan.objects.filter(customer=customer).count(), count_before)

    def test_view_loan_success(self):
        customer = self._create_customer()
        loan = self._create_loan(customer)
        response = self.client.get(f"/view-loan/{loan.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["loan_id"], loan.id)
        self.assertEqual(response.data["customer"]["id"], customer.id)

    def test_view_loan_not_found(self):
        response = self.client.get("/view-loan/999999")
        self.assertEqual(response.status_code, 404)

    def test_view_loans_returns_all(self):
        customer = self._create_customer()
        self._create_loan(customer, loan_amount=Decimal("150000.00"), is_active=True)
        self._create_loan(customer, loan_amount=Decimal("250000.00"), is_active=True)

        response = self.client.get(f"/view-loans/{customer.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["loans"]), 2)
