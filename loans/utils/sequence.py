from django.apps import apps
from django.db import connection


def reset_postgres_sequences(app_labels: list[str] | None = None) -> None:
    models = apps.get_models()
    if app_labels:
        models = [model for model in models if model._meta.app_label in app_labels]

    with connection.cursor() as cursor:
        for model in models:
            if model._meta.managed is False:
                continue
            pk_field = model._meta.pk
            if not pk_field or not pk_field.auto_created:
                continue

            table = model._meta.db_table
            pk_column = pk_field.column
            cursor.execute(
                "SELECT pg_get_serial_sequence(%s, %s)",
                [table, pk_column],
            )
            seq_row = cursor.fetchone()
            if not seq_row or seq_row[0] is None:
                continue
            seq_name = seq_row[0]

            cursor.execute(
                f"SELECT COALESCE(MAX({pk_column}), 0) FROM {table}"
            )
            max_id = cursor.fetchone()[0] or 0

            cursor.execute(
                "SELECT setval(%s, %s, %s)",
                [seq_name, max_id + 1, True],
            )
