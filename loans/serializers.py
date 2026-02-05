from decimal import Decimal
from rest_framework import serializers
from .models import Customer, Loan


class RegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=50)
    last_name = serializers.CharField(max_length=50)
    age = serializers.IntegerField(min_value=18)
    phone_number = serializers.CharField(max_length=20)
    monthly_income = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))

    def validate_phone_number(self, value: str) -> str:
        if Customer.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError("Phone number already registered")
        return value


class EligibilitySerializer(serializers.Serializer):
    customer_id = serializers.IntegerField()
    loan_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    interest_rate = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal("0.00"))
    tenure = serializers.IntegerField(min_value=1)


class CreateLoanSerializer(EligibilitySerializer):
    pass


class LoanDetailSerializer(serializers.Serializer):
    loan_id = serializers.IntegerField()
    customer = serializers.DictField()
    loan_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    interest_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    monthly_installment = serializers.DecimalField(max_digits=12, decimal_places=2)
    tenure = serializers.IntegerField()
    emis_paid_on_time = serializers.IntegerField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    is_active = serializers.BooleanField()


class LoanListSerializer(serializers.Serializer):
    customer_id = serializers.IntegerField()
    loans = serializers.ListField()
