from django.contrib import admin

from .models import Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "organization",
        "status",
        "size_bytes",
        "created_at",
    )

    list_filter = (
        "status",
        "organization",
    )

    search_fields = (
        "title",
        "original_filename",
        "sha256",
    )

    readonly_fields = (
        "id",
        "status",
        "sha256",
        "s3_key",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False
