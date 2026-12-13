# Viết tay theo đúng mẫu makemigrations (Django 5.2); tests_danh_gia kiểm makemigrations --check.

import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0013_registrationperiod_advisor_first_advisorrequest"),
        ("recommend", "0004_weightset_matrix_help_4x4"),
    ]

    operations = [
        migrations.CreateModel(
            name="RecommendationRating",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "stars",
                    models.PositiveSmallIntegerField(
                        validators=[
                            django.core.validators.MinValueValidator(1),
                            django.core.validators.MaxValueValidator(5),
                        ],
                        verbose_name="Số sao",
                    ),
                ),
                ("rank_shown", models.PositiveSmallIntegerField(blank=True, null=True, verbose_name="Thứ hạng lúc chấm")),
                ("score_shown", models.FloatField(blank=True, null=True, verbose_name="Điểm phù hợp lúc chấm")),
                ("model_version", models.CharField(blank=True, max_length=80, verbose_name="Phiên bản mô hình")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "student",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="recommendation_ratings",
                        to="catalog.student",
                    ),
                ),
                ("topic", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="catalog.topic")),
            ],
            options={
                "verbose_name": "Đánh giá gợi ý (nhãn thật)",
                "verbose_name_plural": "Đánh giá gợi ý (nhãn thật)",
                "ordering": ["student", "rank_shown"],
                "unique_together": {("student", "topic")},
            },
        ),
    ]
