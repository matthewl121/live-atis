from django.contrib import admin
from .models import AtisReport

@admin.register(AtisReport)
class AtisReportAdmin(admin.ModelAdmin):
    list_display = ("airport", "information_letter", "fetched_at", "source")
    list_filter = ("airport",)
    search_fields = ("airport", "raw_text")
