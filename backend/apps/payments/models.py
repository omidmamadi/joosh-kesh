import uuid

from django.db import models

from apps.orders.models import Order


class Payment(models.Model):
    """
    A single Zarinpal payment attempt for an Order.

    Why a separate row per attempt (not a OneToOne with Order):
      A customer's card can be declined and they retry — each attempt gets
      its own `authority` token from Zarinpal, so keeping every attempt
      preserves an accurate audit trail. Order.status only advances once
      one attempt actually succeeds.

    Flow:
      1. PaymentRequestView asks Zarinpal for an `authority` token and
         creates this row as PENDING.
      2. The customer is redirected to Zarinpal's gateway to pay (or
         cancel).
      3. Zarinpal redirects the customer's browser back to
         PaymentCallbackView with `Authority` and `Status` query params.
      4. We NEVER trust those query params directly — we call Zarinpal's
         `verify` endpoint server-to-server with the snapshotted `amount`,
         and only mark SUCCESS if Zarinpal itself confirms it.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار پرداخت"
        SUCCESS = "success", "موفق"
        FAILED = "failed", "ناموفق"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")

    # Toman, integer — copied from order.total_amount at request time.
    # Zarinpal requires this exact amount to match again at verify time.
    amount = models.PositiveIntegerField(help_text="Total in Toman, snapshotted at request time.")

    # Token Zarinpal issues when we create the payment request.
    authority = models.CharField(max_length=64, unique=True, db_index=True)
    # Zarinpal's own transaction reference — only set after a successful verify.
    ref_id = models.CharField(max_length=64, blank=True)
    # Masked card number Zarinpal returns on success, e.g. "502229******5995"
    card_pan = models.CharField(max_length=32, blank=True)

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Payment"
        verbose_name_plural = "Payments"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Payment for Order #{self.order.order_number} — {self.get_status_display()}"
