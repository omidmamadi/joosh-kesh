"""
Thin wrapper around Zarinpal's REST API (v4).

Docs: https://www.zarinpal.com/docs/paymentGateway/

Kept as plain functions (not a class) — there's no state to hold between
calls, and Django settings already act as the single source of config.
"""
import requests
from django.conf import settings

_BASE = "sandbox.zarinpal.com" if settings.ZARINPAL_SANDBOX else "payment.zarinpal.com"
API_URL = f"https://{_BASE}/pg/v4/payment/"
GATEWAY_URL = f"https://{_BASE}/pg/StartPay/"


class ZarinpalError(Exception):
    """Raised when Zarinpal rejects a request or verify call."""

    def __init__(self, code, message):
        self.code = code
        self.message = message
        super().__init__(f"Zarinpal error {code}: {message}")


def _post(endpoint, payload):
    resp = requests.post(f"{API_URL}{endpoint}", json=payload, timeout=10)
    resp.raise_for_status()
    body = resp.json()
    return body.get("data") or {}, body.get("errors") or {}


def request_payment(amount, description, callback_url, mobile=None):
    """
    Step 1: ask Zarinpal for an `authority` token to start a payment.
    Returns the authority string. Raises ZarinpalError on failure.
    """
    payload = {
        "merchant_id": settings.ZARINPAL_MERCHANT_ID,
        "amount": amount,
        "description": description,
        "callback_url": callback_url,
    }
    if mobile:
        payload["metadata"] = {"mobile": mobile}

    data, errors = _post("request.json", payload)

    if not data or data.get("code") != 100:
        code = errors.get("code") if errors else data.get("code")
        message = errors.get("message") if errors else "خطای نامشخص از زرین‌پال"
        raise ZarinpalError(code, message)

    return data["authority"]


def build_gateway_url(authority):
    """The URL to redirect the customer's browser to, to actually pay."""
    return f"{GATEWAY_URL}{authority}"


def verify_payment(amount, authority):
    """
    Step 2: after the customer returns from the gateway, confirm the
    payment server-to-server. Returns (ref_id, card_pan) on success.
    Raises ZarinpalError on failure (declined, expired, mismatched amount…).
    """
    payload = {
        "merchant_id": settings.ZARINPAL_MERCHANT_ID,
        "amount": amount,
        "authority": authority,
    }
    data, errors = _post("verify.json", payload)

    # code 100 = freshly verified, 101 = was already verified before —
    # both count as success (101 guards against double-processing a
    # callback the customer's browser fires twice, e.g. via back/refresh).
    if not data or data.get("code") not in (100, 101):
        code = errors.get("code") if errors else data.get("code")
        message = errors.get("message") if errors else "خطای نامشخص از زرین‌پال"
        raise ZarinpalError(code, message)

    return data["ref_id"], data.get("card_pan", "")
