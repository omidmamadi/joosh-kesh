from django.urls import path

from .views import PaymentCallbackView, PaymentRequestView

urlpatterns = [
    path("request/<uuid:order_id>/", PaymentRequestView.as_view(), name="payment-request"),
    path("verify/", PaymentCallbackView.as_view(), name="payment-verify"),
]
