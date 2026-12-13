from django.contrib import admin

from .models import GopY, SusResponse


@admin.register(GopY)
class GopYAdmin(admin.ModelAdmin):
    list_display = ("pk", "ten", "created_at")
    readonly_fields = ("ten", "noi_dung", "created_at")


@admin.register(SusResponse)
class SusResponseAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "score", "updated_at")
    list_filter = ("role",)
    readonly_fields = ("user", "role", "answers", "score", "note", "created_at")
