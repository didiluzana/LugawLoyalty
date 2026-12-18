from django.contrib import admin
from .models import Program, Reward, Visit, Claim

@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ("name", "checkins_enabled")
    def has_add_permission(self, request):
        return not Program.objects.exists()
    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(Reward)
class RewardAdmin(admin.ModelAdmin):
    list_display = ("food", "visits_required", "active")
    list_filter = ("active",)
    search_fields = ("food",)

class LedgerAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(Visit)
class VisitAdmin(LedgerAdmin):
    list_display = ("customer", "visit_date", "created_at")
    list_filter = ("visit_date",)
    search_fields = ("customer__username", "customer__first_name")

@admin.register(Claim)
class ClaimAdmin(LedgerAdmin):
    list_display = ("food", "customer", "milestone", "code", "earned_at", "redeemed_at", "redeemed_by")
    list_filter = ("earned_at", "redeemed_at")
    search_fields = ("customer__username", "customer__first_name", "code", "food")

admin.site.site_header = "Restaurant Loyalty Administration"
admin.site.site_title = "Loyalty Admin"
admin.site.index_title = "Manage your loyalty program"
