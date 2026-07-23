from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = [
        "order", "amount_display", "status", "ref_id", "card_pan", "created_at",
    ]
    list_filter = ["status", "created_at"]
    search_fields = ["order__order_number", "authority", "ref_id"]
    readonly_fields = [f.name for f in Payment._meta.fields]

    @admin.display(description="Amount (Toman)")
    def amount_display(self, obj):
        return f"{obj.amount:,}"

    def has_add_permission(self, request):
        # Payments are only ever created via the Zarinpal flow, never
        # manually in the admin — a hand-made row would have no real
        # authority/verification behind it.
        return False
