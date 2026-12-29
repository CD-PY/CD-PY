"""PayOS payment gateway client (adapted from MedSched PayOsService with strict HMAC verification)."""
import hashlib
import hmac
import logging
import os
import re

import requests

_logger = logging.getLogger(__name__)

PAYOS_BASE_URL = "https://api-merchant.payos.vn"
PAYOS_TIMEOUT_SECONDS = 12


def sanitize_description(desc):
    """PayOS requires ASCII alphanumeric description <= 25 chars."""
    clean = re.sub(r"[^a-zA-Z0-9 ]", "", str(desc or "")).strip()
    clean = re.sub(r"\s+", " ", clean)
    return (clean[:25].strip() or "CDPY TICKET")


def calculate_hmac_sha256(data_str, checksum_key):
    return hmac.new(
        checksum_key.encode("utf-8"),
        data_str.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def get_payos_config(env):
    """Load PayOS credentials from env vars first, falling back to ir.config_parameter."""
    icp = env["ir.config_parameter"].sudo()
    client_id = (os.environ.get("PAYOS_CLIENT_ID") or icp.get_param("cdpy.payos_client_id") or "").strip()
    api_key = (os.environ.get("PAYOS_API_KEY") or icp.get_param("cdpy.payos_api_key") or "").strip()
    checksum_key = (os.environ.get("PAYOS_CHECKSUM_KEY") or icp.get_param("cdpy.payos_checksum_key") or "").strip()
    return {
        "client_id": client_id,
        "api_key": api_key,
        "checksum_key": checksum_key,
        "configured": bool(client_id and api_key and checksum_key),
    }


def create_payment_link(env, order_code, amount, description, return_url, cancel_url):
    """Create a dynamic PayOS Payment Link & VietQR code.

    Returns dict on success, or None if PayOS is unconfigured or request fails.
    """
    cfg = get_payos_config(env)
    if not cfg["configured"]:
        _logger.info("PayOS credentials not configured; skipping real payment link creation.")
        return None

    safe_desc = sanitize_description(description)
    amount_int = int(round(float(amount)))
    order_int = int(order_code)

    data_to_sign = (
        f"amount={amount_int}"
        f"&cancelUrl={cancel_url}"
        f"&description={safe_desc}"
        f"&orderCode={order_int}"
        f"&returnUrl={return_url}"
    )
    signature = calculate_hmac_sha256(data_to_sign, cfg["checksum_key"])

    payload = {
        "orderCode": order_int,
        "amount": amount_int,
        "description": safe_desc,
        "cancelUrl": cancel_url,
        "returnUrl": return_url,
        "signature": signature,
    }
    headers = {
        "x-client-id": cfg["client_id"],
        "x-api-key": cfg["api_key"],
        "Content-Type": "application/json",
    }
    try:
        resp = requests.post(
            f"{PAYOS_BASE_URL}/v2/payment-requests",
            json=payload,
            headers=headers,
            timeout=PAYOS_TIMEOUT_SECONDS,
        )
        body = resp.json()
        if str(body.get("code", "")) == "00" and isinstance(body.get("data"), dict):
            data = body["data"]
            return {
                "order_code": order_int,
                "amount": amount_int,
                "description": safe_desc,
                "account_number": str(data.get("accountNumber") or ""),
                "account_name": str(data.get("accountName") or ""),
                "bin": str(data.get("bin") or ""),
                "checkout_url": str(data.get("checkoutUrl") or ""),
                "qr_code": str(data.get("qrCode") or ""),
                "payment_link_id": str(data.get("paymentLinkId") or ""),
                "status": str(data.get("status") or "PENDING"),
            }
        _logger.warning("PayOS createPaymentLink failed: code=%s desc=%s", body.get("code"), body.get("desc"))
    except Exception as exc:
        _logger.warning("PayOS createPaymentLink exception: %s", exc)
    return None


def get_payment_info(env, order_code):
    """Query PayOS server directly for real-time payment status (never trusts client)."""
    cfg = get_payos_config(env)
    if not cfg["configured"]:
        return None
    headers = {
        "x-client-id": cfg["client_id"],
        "x-api-key": cfg["api_key"],
    }
    try:
        resp = requests.get(
            f"{PAYOS_BASE_URL}/v2/payment-requests/{int(order_code)}",
            headers=headers,
            timeout=PAYOS_TIMEOUT_SECONDS,
        )
        body = resp.json()
        if str(body.get("code", "")) == "00" and isinstance(body.get("data"), dict):
            data = body["data"]
            return {
                "order_code": int(order_code),
                "amount": int(round(float(data.get("amount") or 0))),
                "amount_paid": int(round(float(data.get("amountPaid") or data.get("amount") or 0))),
                "status": str(data.get("status") or "PENDING").upper(),
                "transaction_datetime": str(data.get("transactionDateTime") or ""),
            }
    except Exception as exc:
        _logger.warning("PayOS getPaymentInfo(%s) exception: %s", order_code, exc)
    return None


def verify_webhook_signature(env, data, signature):
    """Strictly verify PayOS webhook HMAC-SHA256 signature using constant-time compare."""
    cfg = get_payos_config(env)
    if not cfg["configured"] or not isinstance(data, dict) or not signature:
        return False
    parts = []
    for key in sorted(data.keys()):
        val = data.get(key)
        if val is None:
            parts.append(f"{key}=")
        else:
            parts.append(f"{key}={val}")
    expected = calculate_hmac_sha256("&".join(parts), cfg["checksum_key"])
    return hmac.compare_digest(expected.lower(), str(signature).strip().lower())
