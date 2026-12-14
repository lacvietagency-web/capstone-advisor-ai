"""Tách vai Quản trị hệ thống: tài khoản `admin` → SYSADMIN; tài khoản Khoa thôi là superuser.

Chạy lại nhiều lần không lỗi (bản chạy thật đã bỏ superuser của tài khoản Khoa từ trước)."""

from django.db import migrations, models

import accounts.models


def tach_vai(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.filter(username="admin").update(role="SYSADMIN", is_superuser=True, is_staff=True)
    User.objects.filter(role="ADMIN").update(is_superuser=False, is_staff=False)


def tra_lai(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.filter(role="SYSADMIN").update(role="ADMIN")


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0004_menuoverride"),
    ]

    operations = [
        migrations.AlterModelManagers(
            name="user",
            managers=[
                ("objects", accounts.models.SystemUserManager()),
            ],
        ),
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("STUDENT", "Sinh viên"),
                    ("LECTURER", "Giảng viên"),
                    ("ADMIN", "Khoa"),
                    ("SYSADMIN", "Quản trị hệ thống"),
                ],
                default="STUDENT",
                max_length=10,
                verbose_name="Vai trò",
            ),
        ),
        migrations.RunPython(tach_vai, tra_lai),
    ]
