# Generated manually for initial setup
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Customer",
            fields=[
                ("id", models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("first_name", models.CharField(max_length=50)),
                ("last_name", models.CharField(max_length=50)),
                ("age", models.IntegerField()),
                ("phone_number", models.CharField(max_length=20, unique=True)),
                ("monthly_salary", models.DecimalField(decimal_places=2, max_digits=12)),
                ("approved_limit", models.DecimalField(decimal_places=2, max_digits=12)),
                ("current_debt", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
            ],
        ),
        migrations.CreateModel(
            name="Loan",
            fields=[
                ("id", models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("loan_amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("tenure", models.IntegerField()),
                ("interest_rate", models.DecimalField(decimal_places=2, max_digits=5)),
                ("monthly_installment", models.DecimalField(decimal_places=2, max_digits=12)),
                ("emis_paid_on_time", models.IntegerField(default=0)),
                ("start_date", models.DateField()),
                ("end_date", models.DateField()),
                ("is_active", models.BooleanField(default=True)),
                (
                    "customer",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="loans", to="loans.customer"),
                ),
            ],
        ),
    ]
