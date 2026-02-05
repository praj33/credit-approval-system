from datetime import date
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from drf_spectacular.utils import extend_schema, OpenApiResponse, inline_serializer
from rest_framework import serializers

from .serializers import RegisterSerializer, EligibilitySerializer, CreateLoanSerializer
from .services.eligibility import calculate_approved_limit, evaluate_eligibility, add_months
from .repositories import create_customer, create_loan
from .selectors import get_customer_by_id, get_loan_by_id


RegisterResponseSerializer = inline_serializer(
    name="RegisterResponse",
    fields={
        "customer_id": serializers.IntegerField(),
        "name": serializers.CharField(),
        "age": serializers.IntegerField(),
        "monthly_income": serializers.DecimalField(max_digits=12, decimal_places=2),
        "approved_limit": serializers.DecimalField(max_digits=12, decimal_places=2),
        "phone_number": serializers.CharField(),
    },
)

EligibilityResponseSerializer = inline_serializer(
    name="EligibilityResponse",
    fields={
        "customer_id": serializers.IntegerField(),
        "approval": serializers.BooleanField(),
        "interest_rate": serializers.DecimalField(max_digits=5, decimal_places=2),
        "corrected_interest_rate": serializers.DecimalField(max_digits=5, decimal_places=2),
        "tenure": serializers.IntegerField(),
        "monthly_installment": serializers.DecimalField(max_digits=12, decimal_places=2),
    },
)

CreateLoanApprovedSerializer = inline_serializer(
    name="CreateLoanApprovedResponse",
    fields={
        "loan_id": serializers.IntegerField(),
        "customer_id": serializers.IntegerField(),
        "approval": serializers.BooleanField(),
        "interest_rate": serializers.DecimalField(max_digits=5, decimal_places=2),
        "corrected_interest_rate": serializers.DecimalField(max_digits=5, decimal_places=2),
        "tenure": serializers.IntegerField(),
        "monthly_installment": serializers.DecimalField(max_digits=12, decimal_places=2),
    },
)

CreateLoanRejectedSerializer = inline_serializer(
    name="CreateLoanRejectedResponse",
    fields={
        "loan_id": serializers.IntegerField(allow_null=True),
        "customer_id": serializers.IntegerField(),
        "approval": serializers.BooleanField(),
        "message": serializers.CharField(),
        "interest_rate": serializers.DecimalField(max_digits=5, decimal_places=2),
        "corrected_interest_rate": serializers.DecimalField(max_digits=5, decimal_places=2),
        "tenure": serializers.IntegerField(),
        "monthly_installment": serializers.DecimalField(max_digits=12, decimal_places=2),
    },
)

CustomerInlineSerializer = inline_serializer(
    name="CustomerInline",
    fields={
        "id": serializers.IntegerField(),
        "first_name": serializers.CharField(),
        "last_name": serializers.CharField(),
        "phone_number": serializers.CharField(),
        "age": serializers.IntegerField(),
    },
)

ViewLoanResponseSerializer = inline_serializer(
    name="ViewLoanResponse",
    fields={
        "loan_id": serializers.IntegerField(),
        "customer": CustomerInlineSerializer,
        "loan_amount": serializers.DecimalField(max_digits=12, decimal_places=2),
        "interest_rate": serializers.DecimalField(max_digits=5, decimal_places=2),
        "monthly_installment": serializers.DecimalField(max_digits=12, decimal_places=2),
        "tenure": serializers.IntegerField(),
        "emis_paid_on_time": serializers.IntegerField(),
        "start_date": serializers.DateField(),
        "end_date": serializers.DateField(),
        "is_active": serializers.BooleanField(),
    },
)

LoanListItemSerializer = inline_serializer(
    name="LoanListItem",
    fields={
        "loan_id": serializers.IntegerField(),
        "loan_amount": serializers.DecimalField(max_digits=12, decimal_places=2),
        "interest_rate": serializers.DecimalField(max_digits=5, decimal_places=2),
        "monthly_installment": serializers.DecimalField(max_digits=12, decimal_places=2),
        "tenure": serializers.IntegerField(),
        "emis_paid_on_time": serializers.IntegerField(),
        "start_date": serializers.DateField(),
        "end_date": serializers.DateField(),
        "is_active": serializers.BooleanField(),
    },
)

ViewLoansResponseSerializer = inline_serializer(
    name="ViewLoansResponse",
    fields={
        "customer_id": serializers.IntegerField(),
        "loans": serializers.ListField(child=LoanListItemSerializer),
    },
)


class RegisterView(APIView):
    @extend_schema(
        description="Register a new customer and compute approved credit limit.",
        request=RegisterSerializer,
        responses={
            201: RegisterResponseSerializer,
            400: OpenApiResponse(description="Validation error"),
        },
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        approved_limit = calculate_approved_limit(data["monthly_income"])
        customer = create_customer(
            first_name=data["first_name"],
            last_name=data["last_name"],
            age=data["age"],
            phone_number=data["phone_number"],
            monthly_salary=data["monthly_income"],
            approved_limit=approved_limit,
        )

        response_data = {
            "customer_id": customer.id,
            "name": f"{customer.first_name} {customer.last_name}",
            "age": customer.age,
            "monthly_income": customer.monthly_salary,
            "approved_limit": customer.approved_limit,
            "phone_number": customer.phone_number,
        }
        return Response(response_data, status=status.HTTP_201_CREATED)


class CheckEligibilityView(APIView):
    @extend_schema(
        description="Check if a customer is eligible for a loan.",
        request=EligibilitySerializer,
        responses={
            200: EligibilityResponseSerializer,
            404: OpenApiResponse(description="Customer not found"),
            400: OpenApiResponse(description="Validation error"),
        },
    )
    def post(self, request):
        serializer = EligibilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        customer = get_customer_by_id(data["customer_id"])
        if not customer:
            return Response({"detail": "Customer not found"}, status=status.HTTP_404_NOT_FOUND)

        eligibility = evaluate_eligibility(
            customer=customer,
            loan_amount=data["loan_amount"],
            interest_rate=data["interest_rate"],
            tenure=data["tenure"],
        )

        response_data = {
            "customer_id": customer.id,
            "approval": eligibility["approval"],
            "interest_rate": data["interest_rate"],
            "corrected_interest_rate": eligibility["corrected_interest_rate"],
            "tenure": data["tenure"],
            "monthly_installment": eligibility["monthly_installment"],
        }
        return Response(response_data, status=status.HTTP_200_OK)


class CreateLoanView(APIView):
    @extend_schema(
        description="Create a loan for a customer if eligible.",
        request=CreateLoanSerializer,
        responses={
            201: CreateLoanApprovedSerializer,
            200: CreateLoanRejectedSerializer,
            404: OpenApiResponse(description="Customer not found"),
            400: OpenApiResponse(description="Validation error"),
        },
    )
    def post(self, request):
        serializer = CreateLoanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        customer = get_customer_by_id(data["customer_id"])
        if not customer:
            return Response({"detail": "Customer not found"}, status=status.HTTP_404_NOT_FOUND)

        eligibility = evaluate_eligibility(
            customer=customer,
            loan_amount=data["loan_amount"],
            interest_rate=data["interest_rate"],
            tenure=data["tenure"],
        )

        if not eligibility["approval"]:
            return Response(
                {
                    "loan_id": None,
                    "customer_id": customer.id,
                    "approval": False,
                    "message": "Loan not approved",
                    "interest_rate": data["interest_rate"],
                    "corrected_interest_rate": eligibility["corrected_interest_rate"],
                    "tenure": data["tenure"],
                    "monthly_installment": eligibility["monthly_installment"],
                },
                status=status.HTTP_200_OK,
            )

        with transaction.atomic():
            start_date = date.today()
            end_date = add_months(start_date, data["tenure"])
            loan = create_loan(
                customer=customer,
                loan_amount=data["loan_amount"],
                tenure=data["tenure"],
                interest_rate=eligibility["corrected_interest_rate"],
                monthly_installment=eligibility["monthly_installment"],
                start_date=start_date,
                end_date=end_date,
            )

        response_data = {
            "loan_id": loan.id,
            "customer_id": customer.id,
            "approval": True,
            "interest_rate": data["interest_rate"],
            "corrected_interest_rate": eligibility["corrected_interest_rate"],
            "tenure": data["tenure"],
            "monthly_installment": eligibility["monthly_installment"],
        }

        return Response(response_data, status=status.HTTP_201_CREATED)


class ViewLoanView(APIView):
    @extend_schema(
        description="View a specific loan by ID.",
        responses={
            200: ViewLoanResponseSerializer,
            404: OpenApiResponse(description="Loan not found"),
        },
    )
    def get(self, request, loan_id: int):
        loan = get_loan_by_id(loan_id)
        if not loan:
            return Response({"detail": "Loan not found"}, status=status.HTTP_404_NOT_FOUND)

        response_data = {
            "loan_id": loan.id,
            "customer": {
                "id": loan.customer.id,
                "first_name": loan.customer.first_name,
                "last_name": loan.customer.last_name,
                "phone_number": loan.customer.phone_number,
                "age": loan.customer.age,
            },
            "loan_amount": loan.loan_amount,
            "interest_rate": loan.interest_rate,
            "monthly_installment": loan.monthly_installment,
            "tenure": loan.tenure,
            "emis_paid_on_time": loan.emis_paid_on_time,
            "start_date": loan.start_date,
            "end_date": loan.end_date,
            "is_active": loan.is_active,
        }
        return Response(response_data, status=status.HTTP_200_OK)


class ViewLoansView(APIView):
    @extend_schema(
        description="View all active loans for a customer.",
        responses={
            200: ViewLoansResponseSerializer,
            404: OpenApiResponse(description="Customer not found"),
        },
    )
    def get(self, request, customer_id: int):
        customer = get_customer_by_id(customer_id)
        if not customer:
            return Response({"detail": "Customer not found"}, status=status.HTTP_404_NOT_FOUND)

        loans = customer.loans.filter(is_active=True).order_by("-start_date")
        response_data = {
            "customer_id": customer.id,
            "loans": [
                {
                    "loan_id": loan.id,
                    "loan_amount": loan.loan_amount,
                    "interest_rate": loan.interest_rate,
                    "monthly_installment": loan.monthly_installment,
                    "tenure": loan.tenure,
                    "emis_paid_on_time": loan.emis_paid_on_time,
                    "start_date": loan.start_date,
                    "end_date": loan.end_date,
                    "is_active": loan.is_active,
                }
                for loan in loans
            ],
        }
        return Response(response_data, status=status.HTTP_200_OK)
