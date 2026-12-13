# Viết tay theo đúng mẫu makemigrations (Django 5.2); tests_danh_gia kiểm makemigrations --check.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SusResponse",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("role", models.CharField(blank=True, max_length=20, verbose_name="Vai lúc điền")),
                ("answers", models.JSONField(verbose_name="10 câu trả lời (1–5)")),
                ("score", models.FloatField(verbose_name="Điểm SUS (0–100)")),
                ("note", models.TextField(blank=True, verbose_name="Góp ý thêm")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "user",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="sus_response",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Phiếu SUS",
                "verbose_name_plural": "Phiếu SUS",
                "ordering": ["-updated_at"],
            },
        ),
    ]
