from django.conf import settings
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.orders.models import Order

from . import services
from .models import Payment
from .services import ZarinpalError


class PaymentRequestView(APIView):
    """
    POST /api/v1/payments/request/<order_id>/

    Starts a Zarinpal payment for an existing PENDING order and returns
    the gateway URL the frontend should redirect the browser to.
    """

    # AllowAny to match checkout — guests can pay for their own guest orders.
    permission_classes = [AllowAny]

    def post(self, request, order_id):
        order = get_object_or_404(Order, id=order_id)

        if order.status != Order.Status.PENDING:
            return Response(
                {"detail": "این سفارش در وضعیتی نیست که بشه پرداختش کرد."},
                status=400,
            )

        callback_url = request.build_absolute_uri("/api/v1/payments/verify/")

        try:
            authority = services.request_payment(
                amount=order.total_amount,
                description=f"سفارش #{order.order_number}",
                callback_url=callback_url,
                mobile=order.customer_phone or None,
            )
        except ZarinpalError as exc:
            return Response({"detail": str(exc)}, status=502)

        Payment.objects.create(
            order=order,
            amount=order.total_amount,
            authority=authority,
            status=Payment.Status.PENDING,
        )

        return Response({"payment_url": services.build_gateway_url(authority)})


class PaymentCallbackView(APIView):
    """
    GET /api/v1/payments/verify/?Authority=...&Status=OK|NOK

    Zarinpal redirects the *customer's browser* here after the gateway
    (this is NOT a server-to-server webhook — it's a plain browser
    redirect, so no CSRF/signature handling is needed here). We never
    trust the `Status` query param alone to mark something as paid — we
    always call Zarinpal's verify endpoint server-to-server first.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        authority = request.query_params.get("Authority")
        gateway_status = request.query_params.get("Status")

        payment = get_object_or_404(Payment, authority=authority)
        order = payment.order
        frontend_base = settings.FRONTEND_URL.rstrip("/")
        result_url = f"{frontend_base}/order-confirmation/{order.order_number}"

        # Customer cancelled / closed the gateway before paying.
        if gateway_status != "OK":
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status"])
            return redirect(f"{result_url}?payment=failed")

        # Already verified earlier (e.g. customer hit refresh on this URL) —
        # don't call verify twice or re-run the order transition.
        if payment.status == Payment.Status.SUCCESS:
            return redirect(f"{result_url}?payment=success")

        try:
            ref_id, card_pan = services.verify_payment(
                amount=payment.amount,
                authority=authority,
            )
        except ZarinpalError:
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status"])
            return redirect(f"{result_url}?payment=failed")

        payment.status = Payment.Status.SUCCESS
        payment.ref_id = ref_id
        payment.card_pan = card_pan
        payment.verified_at = timezone.now()
        payment.save(update_fields=["status", "ref_id", "card_pan", "verified_at"])

        if order.can_transition_to(Order.Status.PREPARING):
            order.status = Order.Status.PREPARING
            order.save(update_fields=["status"])

        return redirect(f"{result_url}?payment=success")
